from __future__ import annotations

import json
import math
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.export_helpers import export_editable_2d, oasis_color_cycle, oasis_matplotlib_rcparams, tag_artist_groups
from tools.token_loader import (
    generate_css,
    get_color_hex,
    get_journal_figsize_inches,
    get_palette,
    load_tokens,
)

ROOT = Path(__file__).resolve().parents[1]
TOKEN_PATH = ROOT / "tokens" / "design_tokens.json"
OVERRIDE_PATH = ROOT / "templates" / "tokens_brand_override.example.json"
CSS_PATH = ROOT / "tokens" / "oasis_tokens.css"


class TokenLoaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokens = load_tokens(TOKEN_PATH)

    def test_loads_all_values_and_resolves_aliases(self):
        def values(node):
            if isinstance(node, dict):
                if "$value" in node:
                    yield node["$value"]
                for key, value in node.items():
                    if not key.startswith("$"):
                        yield from values(value)

        flat = list(values(self.tokens))
        self.assertEqual(len(flat), 152)
        self.assertEqual(get_color_hex(self.tokens, "color.semantic.surface.darkCanvas"), "#0b1120")
        self.assertEqual(self.tokens["color"]["brand"]["primary"]["$value"]["rgba"], [0.0431, 0.3647, 0.4196, 1.0])

    def test_brand_override_merges_without_clobbering_siblings(self):
        merged = load_tokens(TOKEN_PATH, OVERRIDE_PATH)
        self.assertEqual(get_color_hex(merged, "color.brand.primary"), "#0b5d6b")
        self.assertEqual(get_color_hex(merged, "color.brand.secondary"), "#1f7a8c")
        self.assertEqual(get_color_hex(merged, "color.neutral.950"), "#0b1120")

    def test_custom_brand_override_and_validation(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "brand.json"
            path.write_text(json.dumps({"color": {"brand": {"primary": {"$value": {
                "colorSpace": "srgb", "components": [0.1, 0.2, 0.3], "alpha": 1, "hex": "#123456"
            }}}}}), encoding="utf-8")
            self.assertEqual(get_color_hex(load_tokens(TOKEN_PATH, path), "color.brand.primary"), "#123456")

            unknown = Path(td) / "unknown.json"
            unknown.write_text(json.dumps({"color": {"brand": {"doesNotExist": {"$value": "#fff"}}}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not exist"):
                load_tokens(TOKEN_PATH, unknown)

            wrong_type = Path(td) / "wrong-type.json"
            wrong_type.write_text(json.dumps({"font": {"family": {"brandDisplay": {
                "$type": "color", "$value": ["Inter"]
            }}}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "type mismatch"):
                load_tokens(TOKEN_PATH, wrong_type)

            scalar = Path(td) / "scalar.json"
            scalar.write_text(json.dumps({"color": {"brand": {"primary": "#ffffff"}}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must be an object"):
                load_tokens(TOKEN_PATH, scalar)

            atomic = Path(td) / "atomic.json"
            atomic.write_text(json.dumps({"color": {"brand": {"primary": {"$value": {
                "colorSpace": "srgb", "components": [0.1, 0.2, 0.3], "alpha": 0.5, "hex": "#123456"
            }}}}}), encoding="utf-8")
            value = load_tokens(TOKEN_PATH, atomic)["color"]["brand"]["primary"]["$value"]
            self.assertEqual(value["components"], [0.1, 0.2, 0.3])
            self.assertEqual(value["alpha"], 0.5)
            self.assertEqual(value["hex"], "#123456")

    def test_locked_brand_override_updates_lock_summary(self):
        with tempfile.TemporaryDirectory() as td:
            data = json.loads(OVERRIDE_PATH.read_text(encoding="utf-8"))
            for name in ("primary", "primaryHover", "primarySoft", "secondary", "accent"):
                data["color"]["brand"][name]["$extensions"]["org.oasis"]["lockStatus"] = "locked_by_design_team"
            data["font"] = {"family": {"brandDisplay": {
                "$value": ["Inter"],
                "$extensions": {"org.oasis": {"lockStatus": "locked_by_design_team"}},
            }}}
            override = Path(td) / "locked.json"
            override.write_text(json.dumps(data), encoding="utf-8")
            merged = load_tokens(TOKEN_PATH, override)
            self.assertEqual(merged["$extensions"]["org.oasis"]["brandLockStatus"], "locked_by_design_team")

    def test_circular_alias_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "circular.json"
            path.write_text(json.dumps({"color": {"semantic": {"surface": {
                "canvas": {"$value": "{color.semantic.surface.subtle}"},
                "subtle": {"$value": "{color.semantic.surface.canvas}"},
            }}}}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "circular token alias"):
                load_tokens(TOKEN_PATH, path)

    def test_palette_line_safe_excludes_yellow(self):
        palette = get_palette(self.tokens, "okabeIto", line_safe=True)
        self.assertEqual(len(palette), 7)
        self.assertNotIn("#f0e442", palette)
        self.assertEqual(palette, ["#0072b2", "#d55e00", "#009e73", "#e69f00", "#cc79a7", "#56b4e9", "#000000"])

    def test_journal_figsize_mm_conversion_and_cap(self):
        for layout, width in (("single", 85), ("oneHalf", 114), ("double", 174), ("scienceSingle", 55)):
            got_w, got_h = get_journal_figsize_inches(self.tokens, layout, 0.75)
            self.assertAlmostEqual(got_w, width / 25.4)
            self.assertAlmostEqual(got_h, width * 0.75 / 25.4)
        _, capped = get_journal_figsize_inches(self.tokens, "double", 2.0)
        self.assertLessEqual(capped, 170 / 25.4)
        self.assertAlmostEqual(capped, 170 / 25.4)
        for invalid in (0, -1, math.inf, math.nan):
            with self.assertRaises(ValueError):
                get_journal_figsize_inches(self.tokens, "single", invalid)

    def test_css_is_deterministic_and_in_sync(self):
        expected = generate_css(self.tokens)
        self.assertEqual(CSS_PATH.read_text(encoding="utf-8"), expected)
        self.assertIn("--color-semantic-surface-dark-canvas: #0b1120;", expected)
        self.assertIn("--color-semantic-status-success: #0f766e;", expected)
        self.assertIn("--color-brand-primary: #0b5d6b;", expected)
        dark = expected.split('[data-theme="dark"] {', 1)[1].split("}", 1)[0]
        self.assertNotRegex(dark, r"#[0-9a-fA-F]{6}")

    def test_translucent_colors_compile_to_rgba(self):
        tokens = json.loads(json.dumps(self.tokens))
        tokens["color"]["brand"]["primary"]["$value"]["alpha"] = 0.5
        css = generate_css(tokens)
        self.assertIn("--color-brand-primary: rgba(0.0431, 0.3647, 0.4196, 0.5);", css)

    def test_check_css_accepts_override_option(self):
        with tempfile.TemporaryDirectory() as td:
            override = Path(td) / "override.json"
            override.write_text(OVERRIDE_PATH.read_text(encoding="utf-8"), encoding="utf-8")
            output = Path(td) / "tokens.css"
            subprocess.run([
                "python3", "tools/token_loader.py", "export-css", "--override", str(override), "--out", str(output)
            ], cwd=ROOT, check=True, capture_output=True, text=True)
            checked = subprocess.run([
                "python3", "tools/token_loader.py", "check-css", "--override", str(override), "--css", str(output)
            ], cwd=ROOT, check=False, capture_output=True, text=True)
            self.assertEqual(checked.returncode, 0, checked.stderr)


class ExportHelperTests(unittest.TestCase):
    def test_rcparams_enforce_editable_export_and_font_stack(self):
        params = oasis_matplotlib_rcparams(load_tokens(TOKEN_PATH))
        self.assertEqual(params["svg.fonttype"], "none")
        self.assertEqual(params["pdf.fonttype"], 42)
        self.assertEqual(params["savefig.bbox"], "standard")
        self.assertEqual(params["svg.hashsalt"], "oasis-v1")
        self.assertEqual(params["axes.linewidth"], 0.75)
        self.assertEqual(params["lines.linewidth"], 1.25)
        for key in ("xtick.major.width", "ytick.major.width", "xtick.major.size", "ytick.major.size"):
            self.assertIn(key, params)
        self.assertNotIn("DejaVu Sans", params["font.sans-serif"])
        self.assertEqual(oasis_color_cycle(load_tokens(TOKEN_PATH)), ["#0072b2", "#d55e00", "#009e73", "#e69f00", "#cc79a7", "#56b4e9", "#000000"])

    def test_export_dual_artifacts_manifest_and_qa(self):
        class FakeFigure:
            def __init__(self):
                self.calls = []

            def savefig(self, filename, **kwargs):
                self.calls.append((filename, kwargs))
                Path(filename).write_bytes(b"fake-artifact")

            def get_size_inches(self):
                return (3.0, 2.0)

        fig = FakeFigure()
        qa_calls = []

        def qa(path, profile=None):
            qa_calls.append((Path(path).suffix, profile))
            return {"status": "pass"}

        with tempfile.TemporaryDirectory() as td:
            result = export_editable_2d(fig, td, "figure", qa_runner=qa)
            self.assertEqual(set(result["files"]), {"png", "svg", "pdf"})
            self.assertTrue(Path(result["manifest"]).is_file())
            manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
            self.assertEqual(manifest["physicalInches"], [3.0, 2.0])
            self.assertEqual(manifest["physicalMm"], [76.19999999999999, 50.8])
            self.assertEqual(len(manifest["files"]), 3)
            self.assertEqual(len(qa_calls), 2)
            self.assertTrue(all("bbox_inches" not in kwargs for _, kwargs in fig.calls))

    def test_export_requires_raster_and_vector(self):
        class FakeFigure:
            def savefig(self, filename, **kwargs):
                pass

        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(TypeError):
                export_editable_2d(FakeFigure(), td, "string", formats="png", run_qa=False)
            with self.assertRaisesRegex(ValueError, "at least one"):
                export_editable_2d(FakeFigure(), td, "empty", formats=(), run_qa=False)
            with self.assertRaisesRegex(ValueError, "dual-artifact"):
                export_editable_2d(FakeFigure(), td, "single", formats=("png",), run_qa=False)
            result = export_editable_2d(FakeFigure(), td, "allowed", formats=("png",), allow_single=True, run_qa=False)
            self.assertIn("png", result["files"])

    def test_tag_artist_groups_validates_ids(self):
        class Artist:
            def __init__(self):
                self.gid = None

            def set_gid(self, gid):
                self.gid = gid

        first, second = Artist(), Artist()
        self.assertEqual(tag_artist_groups({"axes-main": first, "series_1": second}), ["axes-main", "series_1"])
        self.assertEqual(first.gid, "axes-main")
        self.assertEqual(second.gid, "series_1")
        with self.assertRaises(ValueError):
            tag_artist_groups({"1-invalid": Artist()})
        with self.assertRaises(ValueError):
            tag_artist_groups({"bad id": Artist()})


if __name__ == "__main__":
    unittest.main()
