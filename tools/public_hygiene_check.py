#!/usr/bin/env python3
"""Deterministic public-repository sanitization and binary-asset scanner.

The scanner deliberately uses only Python's standard library so it can run in
a fresh checkout before any project dependencies are installed.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Sequence


TOOL_VERSION = "1.0.0"

# These extensions identify source/design formats that belong in private
# storage.  Archive formats such as .zip and disk images are handled by the
# size check instead of being rejected solely by their extension.
FORBIDDEN_SOURCE_EXTENSIONS = frozenset(
    {
        ".psd",
        ".psb",
        ".ai",
        ".indd",
        ".xd",
        ".sketch",
        ".fig",
        ".c4d",
        ".max",
        ".ma",
        ".mb",
        ".hip",
        ".aep",
        ".prproj",
        ".key",
        ".pem",
        ".p12",
        ".pfx",
    }
)

ALWAYS_SKIPPED_DIRS = frozenset(
    {".git", ".venv", "__pycache__", ".pytest_cache", "node_modules"}
)

# Build examples from pieces so this scanner does not create path/token
# findings in its own source when it is run over this repository.
_USERS = "/" + "Users/"
_HOME = "/" + "home/"
_WINDOWS_USERS = "C:" + chr(92) + "Users" + chr(92)
_API_PREFIX = "s" + "k-"
_WEBHOOK_PREFIXES = (
    "https://open." + "feishu.cn/open-apis/bot/v2/hook/",
    "https://open." + "larksuite.com/open-apis/bot/v2/hook/",
)
_SLACK_PREFIX = "https://hooks." + "slack.com/services/"


def _bounded_path_pattern(path_prefix: str) -> re.Pattern[str]:
    """Match a local path without matching URL host/subpath segments."""

    local_prefix = re.escape(path_prefix)
    path_without_leading_slash = re.escape(path_prefix.lstrip("/"))
    return re.compile(
        r"(?<![A-Za-z0-9_./-])" + local_prefix
        + r"[^/\\\s\"'`)]+(?:[/\\][^\s\"'`)]*)?"
        + r"|file:///?" + path_without_leading_slash
        + r"[^/\\\s\"'`)]+(?:[/\\][^\s\"'`)]*)?",
    )


PERSONAL_PATH_PATTERNS = (
    _bounded_path_pattern(_USERS),
    _bounded_path_pattern(_HOME),
    re.compile(
        r"(?<![A-Za-z0-9_.-])" + re.escape(_WINDOWS_USERS)
        + r"[^\\\s\"'`)]+(?:\\[^\s\"'`)]*)?",
        re.I,
    ),
)

_OCTET = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
PRIVATE_IP_PATTERN = re.compile(
    rf"\b(?:192\.168\.{_OCTET}\.{_OCTET}|"
    rf"10\.{_OCTET}\.{_OCTET}\.{_OCTET}|"
    rf"172\.(?:1[6-9]|2\d|3[01])\.{_OCTET}\.{_OCTET}|"
    rf"100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.{_OCTET}\.{_OCTET})\b"
)

SECRET_PATTERNS = (
    (
        "GitHub token",
        re.compile(
            r"(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"
        ),
    ),
    ("AWS access key", re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}")),
    (
        "API key",
        re.compile(r"(?<![A-Za-z0-9])" + re.escape(_API_PREFIX) + r"[A-Za-z0-9_-]{20,}"),
    ),
    (
        "private key header",
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY[A-Z ]*-----"),
    ),
    (
        "Feishu or Lark webhook URL",
        re.compile(
            r"(?:" + "|".join(re.escape(prefix) for prefix in _WEBHOOK_PREFIXES)
            + r")[^\s\"'<>]+",
            re.I,
        ),
    ),
    ("Slack webhook URL", re.compile(re.escape(_SLACK_PREFIX) + r"[^\s\"'<>]+", re.I)),
)


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    path: str
    line: int
    message: str

    def as_dict(self) -> dict[str, object]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "path": self.path,
            "line": self.line,
            "message": self.message,
        }


@dataclass(frozen=True)
class BlocklistRule:
    index: int
    pattern: re.Pattern[str]


def _is_excluded(relative_path: str, patterns: Sequence[str]) -> bool:
    """Match a user exclusion against both the whole path and path components."""

    if not patterns:
        return False
    path = PurePosixPath(relative_path)
    for pattern in patterns:
        normalized = pattern.replace(os.sep, "/")
        if fnmatch.fnmatchcase(relative_path, normalized) or path.match(normalized):
            return True
        if any(fnmatch.fnmatchcase(part, normalized) for part in path.parts):
            return True
    return False


def _relative_path(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _forbidden_extension(name: str) -> str | None:
    lowered = name.lower()
    for extension in sorted(FORBIDDEN_SOURCE_EXTENSIONS):
        if lowered.endswith(extension):
            return extension
    return None


def _forbidden_component(relative: str) -> tuple[str, str] | None:
    components: list[str] = []
    for component in PurePosixPath(relative).parts:
        components.append(component)
        extension = _forbidden_extension(component)
        if extension:
            return PurePosixPath(*components).as_posix(), extension
    return None


def _iter_files(root: Path, excludes: Sequence[str]) -> list[tuple[Path, str]]:
    files: list[tuple[Path, str]] = []
    for current, directories, names in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        traversable: list[str] = []
        for directory in sorted(directories):
            if directory in ALWAYS_SKIPPED_DIRS:
                continue
            directory_path = current_path / directory
            relative = _relative_path(directory_path, root)
            if _is_excluded(relative, excludes):
                continue
            if _forbidden_extension(directory):
                files.append((directory_path, relative))
            else:
                traversable.append(directory)
        directories[:] = traversable
        for name in sorted(names):
            if name in ALWAYS_SKIPPED_DIRS:
                continue
            path = current_path / name
            relative = _relative_path(path, root)
            if _is_excluded(relative, excludes):
                continue
            files.append((path, relative))
    return files


def _git_tracked_files(root: Path, excludes: Sequence[str]) -> list[tuple[Path, str]]:
    try:
        top_level_result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        raise ValueError(f"unable to execute git for --tracked-only: {exc}") from exc
    if top_level_result.returncode != 0:
        raise ValueError("--tracked-only requires root_dir to be inside a Git repository")

    git_root = Path(top_level_result.stdout.strip()).resolve()
    root = root.resolve()
    try:
        root_prefix = root.relative_to(git_root)
    except ValueError as exc:
        raise ValueError("root_dir is not inside the detected Git repository") from exc

    try:
        result = subprocess.run(
            ["git", "-C", str(git_root), "ls-files", "-z"],
            check=False,
            capture_output=True,
        )
    except OSError as exc:
        raise ValueError(f"unable to execute git for --tracked-only: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"git ls-files failed{': ' + detail if detail else ''}")

    tracked: dict[str, tuple[Path, str]] = {}
    package_paths: set[str] = set()
    prefix_parts = root_prefix.parts
    for raw_path in result.stdout.split(b"\0"):
        if not raw_path:
            continue
        repository_relative = raw_path.decode("utf-8", errors="surrogateescape")
        repository_parts = PurePosixPath(repository_relative).parts
        if prefix_parts and repository_parts[: len(prefix_parts)] != prefix_parts:
            continue
        relative = PurePosixPath(*repository_parts[len(prefix_parts) :]).as_posix()
        if not relative or _is_excluded(relative, excludes):
            continue
        path = root / Path(*PurePosixPath(relative).parts)
        if path.is_file() or path.is_symlink():
            tracked[relative] = (path, relative)
        package = _forbidden_component(relative)
        if package and package[0] != relative and not _is_excluded(package[0], excludes):
            package_path = root / Path(*PurePosixPath(package[0]).parts)
            if package_path.is_dir() or package_path.is_symlink():
                tracked[package[0]] = (package_path, package[0])
                package_paths.add(package[0])
    for package in package_paths:
        prefix = package + "/"
        tracked = {
            relative: item
            for relative, item in tracked.items()
            if not relative.startswith(prefix)
        }
    return sorted(tracked.values(), key=lambda item: item[1])


def _read_text(path: Path) -> str | None:
    data = path.read_bytes()
    if b"\x00" in data:
        return None
    return data.decode("utf-8", errors="replace")


def _load_blocklist(path: Path) -> list[BlocklistRule]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ValueError(f"unable to read blocklist file {path}: {exc}") from exc

    rules: list[BlocklistRule] = []
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        index = len(rules) + 1
        if line.startswith("regex:"):
            expression = line[len("regex:") :]
            if not expression:
                raise ValueError(f"empty blocklist regex on rule {index}")
            try:
                compiled = re.compile(expression, re.IGNORECASE)
            except re.error as exc:
                raise ValueError(f"invalid blocklist regex on rule {index}: {exc}") from exc
            rules.append(BlocklistRule(index, compiled))
        else:
            rules.append(BlocklistRule(index, re.compile(re.escape(line), re.IGNORECASE)))
    return rules


def _safe_snippet(line: str, match: re.Match[str], redact: bool) -> str:
    if redact:
        return "[redacted]"
    start = max(0, match.start() - 24)
    end = min(len(line), match.end() + 24)
    snippet = line[start:end].strip()
    return snippet if snippet else "matched content"


def _redact_path(relative: str, blocklist: Sequence[BlocklistRule], redact: bool) -> str:
    if not redact or not blocklist:
        return relative
    components = relative.split("/")
    for component_index, component in enumerate(components):
        for rule in blocklist:
            component = rule.pattern.sub("[redacted]", component)
        components[component_index] = component
    return "/".join(components)


def _check_file(
    path: Path,
    relative: str,
    size_limit: int,
    strict: bool,
    blocklist: Sequence[BlocklistRule],
    redact: bool,
) -> list[Finding]:
    findings: list[Finding] = []
    display_path = _redact_path(relative, blocklist, redact)
    suffix = _forbidden_extension(path.name)
    try:
        size = path.stat().st_size
    except OSError as exc:
        return [Finding("FILE_READ_ERROR", "error", display_path, 0, f"unable to inspect file: {exc}")]

    if suffix:
        findings.append(
            Finding(
                "FORBIDDEN_SOURCE_EXTENSION",
                "error",
                display_path,
                0,
                f"private design or credential source extension {suffix!r} is not allowed in a public repository",
            )
        )
    if size > size_limit:
        findings.append(
            Finding(
                "OVERSIZED_FILE",
                "error",
                display_path,
                0,
                f"file size {size} bytes exceeds the configured limit of {size_limit} bytes",
            )
        )

    basename = path.name
    basename_lower = basename.lower()
    sensitive_name = (
        basename_lower == ".env"
        or (basename_lower.startswith(".env.") and basename_lower != ".env.example")
        or basename_lower in {"id_rsa", "id_ed25519"}
    )
    if sensitive_name:
        findings.append(
            Finding(
                "SECRET_OR_CREDENTIAL",
                "error",
                display_path,
                0,
                "sensitive credential filename is not allowed in a public repository",
            )
        )

    for rule in blocklist:
        match = rule.pattern.search(basename)
        if match:
            findings.append(
                Finding(
                    "EXTERNAL_BLOCKLIST_MATCH",
                    "error",
                    display_path,
                    0,
                    f"external blocklist rule {rule.index} matched in filename",
                )
            )

    if size > size_limit or path.is_dir():
        return findings

    try:
        text = _read_text(path)
    except OSError as exc:
        findings.append(
            Finding("FILE_READ_ERROR", "error", display_path, 0, f"unable to read file: {exc}")
        )
        return findings
    if text is None:
        return findings

    lines = text.splitlines()
    for line_number, line in enumerate(lines, start=1):
        for label, pattern in SECRET_PATTERNS:
            match = pattern.search(line)
            if match:
                findings.append(
                    Finding(
                        "SECRET_OR_CREDENTIAL",
                        "error",
                        display_path,
                        line_number,
                        f"{label} detected: {_safe_snippet(line, match, redact)}",
                    )
                )
        path_match = next(
            (pattern.search(line) for pattern in PERSONAL_PATH_PATTERNS if pattern.search(line)),
            None,
        )
        ip_match = PRIVATE_IP_PATTERN.search(line)
        if path_match or ip_match:
            severity = "error" if strict else "warning"
            indicator = "personal absolute path" if path_match else "private network address"
            findings.append(
                Finding(
                    "LOCAL_MACHINE_PATH_LEAK",
                    severity,
                    display_path,
                    line_number,
                    f"{indicator} detected",
                )
            )
        for rule in blocklist:
            match = rule.pattern.search(line)
            if match:
                findings.append(
                    Finding(
                        "EXTERNAL_BLOCKLIST_MATCH",
                        "error",
                        display_path,
                        line_number,
                        f"external blocklist rule {rule.index} matched: {_safe_snippet(line, match, redact)}",
                    )
                )

    return findings


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scan a repository for private design binaries, secrets, path leaks, and blocklist matches."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    scan = subparsers.add_parser("scan", help="scan a repository")
    scan.add_argument("root_dir", nargs="?", default=".")
    scan.add_argument("--format", choices=("text", "json"), default="text")
    scan.add_argument("--max-file-mb", type=float, default=5.0)
    scan.add_argument("--blocklist-file", type=Path)
    scan.add_argument("--exclude", action="append", default=[])
    scan.add_argument("--tracked-only", action="store_true")
    scan.add_argument("--strict", action="store_true")
    scan.add_argument("--redact", action="store_true")
    return parser


def _result_payload(
    root: Path, findings: Sequence[Finding], files_scanned: int, blocklist_rules_loaded: int
) -> dict[str, object]:
    errors = sum(finding.severity == "error" for finding in findings)
    warnings = sum(finding.severity == "warning" for finding in findings)
    status = "fail" if errors else "warn" if warnings else "pass"
    return {
        "tool_version": TOOL_VERSION,
        "root": str(root),
        "status": status,
        "summary": {
            "files_scanned": files_scanned,
            "errors": errors,
            "warnings": warnings,
            "blocklist_rules_loaded": blocklist_rules_loaded,
        },
        "findings": [finding.as_dict() for finding in findings],
    }


def _print_text(payload: dict[str, object]) -> None:
    summary = payload["summary"]
    assert isinstance(summary, dict)
    print(
        f"status={payload['status']} files_scanned={summary['files_scanned']} "
        f"errors={summary['errors']} warnings={summary['warnings']} "
        f"blocklist_rules_loaded={summary['blocklist_rules_loaded']}"
    )
    findings = payload["findings"]
    assert isinstance(findings, list)
    for finding in findings:
        assert isinstance(finding, dict)
        print(
            f"{finding['severity']} {finding['rule_id']} "
            f"{finding['path']}:{finding['line']} {finding['message']}"
        )


def run_scan(args: argparse.Namespace) -> int:
    try:
        if not math.isfinite(args.max_file_mb) or args.max_file_mb <= 0:
            raise ValueError("--max-file-mb must be a finite number greater than zero")
        root = Path(args.root_dir).expanduser().resolve()
        if not root.is_dir():
            raise ValueError(f"root_dir is not a directory: {args.root_dir}")
        blocklist = _load_blocklist(args.blocklist_file) if args.blocklist_file else []
        files = (
            _git_tracked_files(root, args.exclude)
            if args.tracked_only
            else _iter_files(root, args.exclude)
        )
    except ValueError as exc:
        print(f"public_hygiene_check: {exc}", file=sys.stderr)
        return 2

    size_limit = int(args.max_file_mb * 1024 * 1024)
    findings: list[Finding] = []
    for path, relative in files:
        findings.extend(
            _check_file(
                path,
                relative,
                size_limit,
                args.strict,
                blocklist,
                args.redact,
            )
        )
    findings.sort(key=lambda finding: (finding.path, finding.line, finding.rule_id, finding.message))
    payload = _result_payload(root, findings, len(files), len(blocklist))
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        _print_text(payload)

    summary = payload["summary"]
    assert isinstance(summary, dict)
    return 1 if summary["errors"] else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)
    if args.command == "scan":
        return run_scan(args)
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
