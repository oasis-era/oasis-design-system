"""Deterministic, editable 2D figure export helpers for Oasis handoff."""
from __future__ import annotations

import json
import inspect
import re
from pathlib import Path
from typing import Any, Callable, Iterable

from .token_loader import get_palette, load_tokens

try:  # Optional. Importing this module must work without Matplotlib installed.
    from cycler import cycler as _cycler
except ImportError:  # pragma: no cover - depends on environment
    _cycler = None

_SAFE_SVG_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")
_MM_PER_INCH = 25.4


def _token_value(tokens: dict[str, Any], path: str, default: Any = None) -> Any:
    node: Any = tokens
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    if isinstance(node, dict) and "$value" in node:
        return node["$value"]
    return default


def oasis_matplotlib_rcparams(tokens: dict[str, Any] | None = None, override_path: str | Path | None = None) -> dict[str, Any]:
    """Return the enforced Matplotlib rcParams used for editable journal figures."""
    tokens = load_tokens(override_path=override_path) if tokens is None else tokens
    line_colors = oasis_color_cycle(tokens)
    sans = _token_value(tokens, "font.family.sans", ["Inter", "IBM Plex Sans", "Source Han Sans SC", "Noto Sans SC"])
    params = {
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.bbox": "standard",
        "svg.hashsalt": "oasis-v1",
        "svg.image_inline": True,
        "savefig.dpi": 300,
        "figure.constrained_layout.use": True,
        "font.family": "sans-serif",
        "font.sans-serif": list(sans),
        "font.size": _token_value(tokens, "journalPrint.bodyFontPt", 7),
        "font.serif": list(_token_value(tokens, "font.family.serif", [])),
        "font.monospace": list(_token_value(tokens, "font.family.mono", [])),
        "axes.linewidth": 0.75,
        "lines.linewidth": 1.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": get_color_hex_safe(tokens, "color.neutral.200", "#e2e8f0"),
        "grid.linewidth": 0.5,
        "axes.labelsize": _token_value(tokens, "journalPrint.bodyFontPt", 7),
        "xtick.labelsize": 6.5,
        "ytick.labelsize": 6.5,
        "xtick.major.width": 0.75,
        "ytick.major.width": 0.75,
        "xtick.major.size": 3.0,
        "ytick.major.size": 3.0,
        "legend.fontsize": 6.5,
        "axes.unicode_minus": True,
    }
    if _cycler is not None:
        params["axes.prop_cycle"] = _cycler(color=line_colors)
    return params


def oasis_color_cycle(tokens: dict[str, Any] | None = None, override_path: str | Path | None = None) -> list[str]:
    """Return the deterministic Okabe-Ito thin-line colors for manual use."""
    tokens = load_tokens(override_path=override_path) if tokens is None else tokens
    return get_palette(tokens, "okabeIto", line_safe=True)


def get_color_hex_safe(tokens: dict[str, Any], path: str, default: str) -> str:
    # Keep this tiny fallback local so rcParams remains useful with a hand-built
    # token dictionary in downstream tests and notebooks.
    try:
        from .token_loader import get_color_hex

        return get_color_hex(tokens, path)
    except (KeyError, TypeError, ValueError):
        return default


def _call_qa_runner(qa_runner: Callable[..., Any], path: Path, profile: str) -> Any:
    try:
        signature = inspect.signature(qa_runner)
    except (TypeError, ValueError):
        return qa_runner(path)
    parameters = list(signature.parameters.values())
    if "profile" in signature.parameters or any(parameter.kind == inspect.Parameter.VAR_KEYWORD for parameter in parameters):
        return qa_runner(path, profile=profile)
    positional = [
        parameter
        for parameter in parameters
        if parameter.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    if len(positional) >= 2 or any(parameter.kind == inspect.Parameter.VAR_POSITIONAL for parameter in parameters):
        return qa_runner(path, profile)
    return qa_runner(path)


def export_editable_2d(
    fig: Any,
    out_dir: str | Path,
    stem: str,
    *,
    formats: Iterable[str] = ("png", "svg", "pdf"),
    dpi: int = 600,
    run_qa: bool = True,
    profile: str = "journal",
    qa_runner: Callable[..., Any] | None = None,
    allow_single: bool = False,
) -> dict[str, Any]:
    """Export raster and editable vector artifacts plus a JSON handoff manifest."""
    if isinstance(formats, (str, bytes)):
        raise TypeError("formats must be a non-string sequence of format names")
    requested = tuple(dict.fromkeys(str(fmt).lower().lstrip(".") for fmt in formats))
    if not requested:
        raise ValueError("formats must contain at least one format")
    supported = {"png", "svg", "pdf"}
    unknown = set(requested) - supported
    if unknown:
        raise ValueError(f"unsupported export format(s): {', '.join(sorted(unknown))}")
    if not stem or Path(stem).name != stem:
        raise ValueError("stem must be a plain filename stem without directory separators")
    if not allow_single and ("png" not in requested or not ({"svg", "pdf"} & set(requested))):
        raise ValueError("dual-artifact export requires png and at least one of svg or pdf")
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    generated: dict[str, str] = {}
    for fmt in requested:
        target = out_path / f"{stem}.{fmt}"
        # Deliberately omit bbox_inches='tight'. The rcParams contract keeps the
        # physical canvas stable for Illustrator/Figma handoff.
        fig.savefig(str(target), dpi=dpi)
        generated[fmt] = str(target.resolve())

    size_inches: list[float] | None = None
    size_mm: list[float] | None = None
    get_size = getattr(fig, "get_size_inches", None)
    if callable(get_size):
        try:
            values = list(get_size())
            if len(values) >= 2:
                size_inches = [float(values[0]), float(values[1])]
                size_mm = [value * _MM_PER_INCH for value in size_inches]
        except (TypeError, ValueError):
            size_inches = None
            size_mm = None

    qa_results: dict[str, Any] = {}
    if run_qa:
        runner = qa_runner
        if runner is None:
            try:
                from .visual_qa import run_check as runner
            except ImportError as exc:  # pragma: no cover - package always has it
                qa_results["error"] = f"visual QA unavailable: {exc}"
        if runner is not None:
            for fmt, filename in generated.items():
                if fmt in {"png", "svg"}:
                    qa_results[fmt] = _call_qa_runner(runner, Path(filename), profile)

    manifest_path = out_path / f"{stem}.handoff.json"
    files = []
    for fmt, filename in generated.items():
        file_path = Path(filename)
        files.append({"format": fmt, "path": filename, "sizeBytes": file_path.stat().st_size if file_path.exists() else 0})
    manifest: dict[str, Any] = {
        "stem": stem,
        "profile": profile,
        "dpi": dpi,
        "files": files,
        "physicalInches": size_inches,
        "physicalMm": size_mm,
        "qa": qa_results,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "files": generated,
        "manifest": str(manifest_path.resolve()),
        "qa": qa_results,
        "physical_inches": size_inches,
        "physical_mm": size_mm,
    }


def tag_artist_groups(mapping: dict[str, Any]) -> list[str]:
    """Assign safe semantic SVG gids to artists and return gids in input order."""
    if not isinstance(mapping, dict):
        raise TypeError("mapping must be a dict of gid -> artist")
    seen: set[str] = set()
    tagged: list[str] = []
    for gid, artist in mapping.items():
        if not isinstance(gid, str) or not _SAFE_SVG_ID.fullmatch(gid):
            raise ValueError(f"invalid SVG group id: {gid!r}")
        if gid in seen:
            raise ValueError(f"duplicate SVG group id: {gid!r}")
        setter = getattr(artist, "set_gid", None)
        if not callable(setter):
            raise TypeError(f"artist for {gid!r} does not provide set_gid()")
        setter(gid)
        seen.add(gid)
        tagged.append(gid)
    return tagged
