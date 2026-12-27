from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "public_hygiene_check.py"

sys.path.insert(0, str(ROOT / "tools"))
import public_hygiene_check as hygiene  # noqa: E402


class PublicHygieneCheckTests(unittest.TestCase):
    def run_scan(self, directory: Path, *arguments: str) -> tuple[int, dict]:
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "scan", str(directory), "--format", "json", *arguments],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            self.fail(f"scanner did not emit JSON: {completed.stdout!r}; stderr={completed.stderr!r}; {exc}")
        return completed.returncode, payload

    def make_repo(self) -> tempfile.TemporaryDirectory[str]:
        directory = tempfile.TemporaryDirectory()
        root = Path(directory.name)
        (root / "README.md").write_text("# Synthetic public repository\n", encoding="utf-8")
        return directory

    def run_raw_scan(self, directory: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "scan", str(directory), "--format", "json", *arguments],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def assert_rule(self, root: Path, rule_id: str, *arguments: str) -> None:
        code, payload = self.run_scan(root, *arguments)
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "fail")
        self.assertTrue(any(finding["rule_id"] == rule_id for finding in payload["findings"]))

    def test_clean_synthetic_public_files_pass(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            (root / "content.json").write_text('{"title": "Public example"}\n', encoding="utf-8")
            (root / "diagram.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"><title>Example</title></svg>\n',
                encoding="utf-8",
            )
            (root / "page.html").write_text("<!doctype html><title>Example</title>\n", encoding="utf-8")
            (root / "example.py").write_text("print('synthetic example')\n", encoding="utf-8")
            (root / ".env.example").write_text("PUBLIC_VALUE=example\n", encoding="utf-8")
            code, payload = self.run_scan(root)
            self.assertEqual(code, 0)
            self.assertEqual(payload["status"], "pass")
            self.assertEqual(payload["summary"]["errors"], 0)
            self.assertEqual(payload["summary"]["warnings"], 0)

    def test_proprietary_design_extensions_are_blocked(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            (root / "mockup.psd").write_bytes(b"synthetic")
            (root / "logo.ai").write_bytes(b"synthetic")
            self.assert_rule(root, "FORBIDDEN_SOURCE_EXTENSION")

    def test_oversized_file_is_blocked(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            (root / "large.bin").write_bytes(b"x" * 2048)
            self.assert_rule(root, "OVERSIZED_FILE", "--max-file-mb", "0.001")

    def test_secret_token_and_pem_header_are_blocked(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            github_token = "gh" + "p_" + "A" * 20
            pem_header = "-----BEGIN " + "PRIVATE KEY-----"
            (root / "secrets.txt").write_text(
                f"token={github_token}\n{pem_header}\n", encoding="utf-8"
            )
            self.assert_rule(root, "SECRET_OR_CREDENTIAL")

    def test_secret_families_are_detected_without_task_prefix_false_positive(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            api_project = "sk" + "-proj-" + "A" * 20
            api_anthropic = "sk" + "-ant-api03-" + "B" * 20
            github_oauth = "gh" + "o_" + "C" * 20
            github_pat = "github" + "_pat_" + "D" * 20
            aws_asia = "AS" + "IA" + "E" * 16
            pgp_header = "-----BEGIN " + "PGP PRIVATE KEY BLOCK-----"
            lark_webhook = (
                "https://open." + "larksuite.com/open-apis/bot/v2/hook/synthetic"
            )
            task_identifier = "task-" + "F" * 30
            (root / "credentials.txt").write_text(
                "\n".join(
                    [
                        api_project,
                        api_anthropic,
                        github_oauth,
                        github_pat,
                        aws_asia,
                        pgp_header,
                        lark_webhook,
                        task_identifier,
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            code, payload = self.run_scan(root)
            self.assertEqual(code, 1)
            findings = payload["findings"]
            self.assertGreaterEqual(
                sum(finding["rule_id"] == "SECRET_OR_CREDENTIAL" for finding in findings), 7
            )
            self.assertFalse(any(finding["line"] == 8 for finding in findings))

    def test_sensitive_env_filename_is_blocked(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            (root / ".env.production").write_text("VALUE=synthetic\n", encoding="utf-8")
            self.assert_rule(root, "SECRET_OR_CREDENTIAL")

    def test_personal_absolute_path_is_warning_and_strict_error(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            personal_path = "/" + "Users/someone/secret"
            (root / "notes.md").write_text(f"local path: {personal_path}\n", encoding="utf-8")
            code, payload = self.run_scan(root)
            self.assertEqual(code, 0)
            self.assertEqual(payload["status"], "warn")
            self.assertEqual(payload["findings"][0]["rule_id"], "LOCAL_MACHINE_PATH_LEAK")
            self.assertEqual(payload["findings"][0]["severity"], "warning")
            self.assert_rule(root, "LOCAL_MACHINE_PATH_LEAK", "--strict")

    def test_private_lan_address_is_detected(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            private_address = "192" + ".168.1.20"
            (root / "network.txt").write_text(
                f"service at {private_address}\n", encoding="utf-8"
            )
            code, payload = self.run_scan(root)
            self.assertEqual(code, 0)
            self.assertEqual(payload["summary"]["warnings"], 1)
            self.assertEqual(payload["findings"][0]["rule_id"], "LOCAL_MACHINE_PATH_LEAK")

    def test_private_vpn_address_is_detected(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            private_address = "10" + ".20.30.40"
            (root / "vpn.txt").write_text(f"service at {private_address}\n", encoding="utf-8")
            code, payload = self.run_scan(root)
            self.assertEqual(code, 0)
            self.assertEqual(payload["summary"]["warnings"], 1)
            self.assertEqual(payload["findings"][0]["rule_id"], "LOCAL_MACHINE_PATH_LEAK")

    def test_private_rfc1918_ranges_validate_octets(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            valid_address = "172" + ".16.20.30"
            invalid_addresses = [
                "192" + ".168.1.999",
                "10" + ".999.1.1",
                "172" + ".32.1.1",
            ]
            (root / "network.txt").write_text(
                "valid " + valid_address + "\n" + "\n".join(invalid_addresses) + "\n",
                encoding="utf-8",
            )
            code, payload = self.run_scan(root)
            self.assertEqual(code, 0)
            self.assertEqual(payload["summary"]["warnings"], 1)
            self.assertEqual(payload["findings"][0]["line"], 1)

    def test_url_paths_are_not_reported_as_local_paths(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            home_url = "https://example.com/" + "home/page"
            users_url = "https://example.com/" + "Users/guide"
            (root / "links.md").write_text(f"{home_url}\n{users_url}\n", encoding="utf-8")
            code, payload = self.run_scan(root)
            self.assertEqual(code, 0)
            self.assertEqual(payload["status"], "pass")

    def test_external_blocklist_literal_reports_rule_index_and_location(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            blocklist = root / ".hygiene-blocklist.local"
            blocklist.write_text("# synthetic local rule\nFictionalClientAlpha\n", encoding="utf-8")
            (root / "brief.md").write_text(
                "This mentions FictionalClientAlpha in a synthetic fixture.\n", encoding="utf-8"
            )
            code, payload = self.run_scan(root, "--blocklist-file", str(blocklist), "--redact")
            self.assertEqual(code, 1)
            self.assertEqual(payload["summary"]["blocklist_rules_loaded"], 1)
            matches = [
                finding
                for finding in payload["findings"]
                if finding["rule_id"] == "EXTERNAL_BLOCKLIST_MATCH"
            ]
            self.assertTrue(matches)
            self.assertTrue(any(finding["path"] == "brief.md" and finding["line"] == 1 for finding in matches))
            self.assertTrue(all("FictionalClientAlpha" not in finding["message"] for finding in matches))

    def test_redact_hides_blocklist_term_from_finding_path_and_message(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            term = "FictionalClientAlpha"
            blocklist = root / ".hygiene-blocklist.local"
            blocklist.write_text(term + "\n", encoding="utf-8")
            (root / f"{term}-notes.md").write_text(f"Mention {term}.\n", encoding="utf-8")
            completed = self.run_raw_scan(root, "--blocklist-file", str(blocklist), "--redact")
            self.assertEqual(completed.returncode, 1)
            payload = json.loads(completed.stdout)
            self.assertTrue(payload["findings"])
            serialized_findings = json.dumps(payload["findings"], ensure_ascii=False)
            self.assertNotIn(term, serialized_findings)
            self.assertIn("[redacted]", serialized_findings)

    def test_regex_blocklist_matches_filenames(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            blocklist = root / "rules.txt"
            blocklist.write_text("regex:^private-\\d+$\n", encoding="utf-8")
            (root / "private-42").write_text("safe fixture\n", encoding="utf-8")
            self.assert_rule(root, "EXTERNAL_BLOCKLIST_MATCH", "--blocklist-file", str(blocklist))

    def test_empty_regex_blocklist_is_invalid_cli(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            blocklist = root / "rules.txt"
            blocklist.write_text("regex:\n", encoding="utf-8")
            completed = self.run_raw_scan(root, "--blocklist-file", str(blocklist))
            self.assertEqual(completed.returncode, 2)
            self.assertIn("empty blocklist regex", completed.stderr)

    def test_oversized_file_does_not_read_content(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.bin"
            path.write_bytes(b"x" * 2048)
            with mock.patch.object(hygiene, "_read_text", side_effect=AssertionError("read")):
                findings = hygiene._check_file(path, "large.bin", 1024, False, (), False)
            self.assertTrue(any(finding.rule_id == "OVERSIZED_FILE" for finding in findings))

    def test_read_error_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unreadable.txt"
            path.write_text("synthetic\n", encoding="utf-8")
            with mock.patch.object(hygiene, "_read_text", side_effect=OSError("synthetic read error")):
                findings = hygiene._check_file(path, "unreadable.txt", 1024 * 1024, False, (), False)
            self.assertTrue(any(finding.rule_id == "FILE_READ_ERROR" for finding in findings))

    def test_sketch_package_directory_is_blocked_in_default_walk(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            package = root / "Mockup.SKETCH"
            package.mkdir()
            (package / "document.json").write_text("{}\n", encoding="utf-8")
            code, payload = self.run_scan(root)
            self.assertEqual(code, 1)
            matches = [
                finding
                for finding in payload["findings"]
                if finding["rule_id"] == "FORBIDDEN_SOURCE_EXTENSION"
            ]
            self.assertEqual([finding["path"] for finding in matches], ["Mockup.SKETCH"])

    def test_sketch_package_directory_is_blocked_in_tracked_only_mode(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "Mockup.sketch"
            package.mkdir()
            (package / "document.json").write_text("{}\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            code, payload = self.run_scan(root, "--tracked-only")
            self.assertEqual(code, 1)
            matches = [
                finding
                for finding in payload["findings"]
                if finding["rule_id"] == "FORBIDDEN_SOURCE_EXTENSION"
            ]
            self.assertEqual([finding["path"] for finding in matches], ["Mockup.sketch"])

    def test_tracked_only_requires_git_repository(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            completed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "scan",
                    directory,
                    "--format",
                    "json",
                    "--tracked-only",
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertIn("requires root_dir to be inside a Git repository", completed.stderr)

    def test_default_excluded_directories_are_not_scanned(self) -> None:
        with self.make_repo() as directory:
            root = Path(directory)
            hidden = root / "node_modules" / "dependency"
            hidden.mkdir(parents=True)
            (hidden / "bad.psd").write_bytes(b"synthetic")
            code, payload = self.run_scan(root)
            self.assertEqual(code, 0)
            self.assertEqual(payload["status"], "pass")


if __name__ == "__main__":
    unittest.main()
