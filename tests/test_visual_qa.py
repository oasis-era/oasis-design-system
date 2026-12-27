import json
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "visual_qa.py"


def run(path, profile="general", strict=False):
    from tools.visual_qa import run_check
    return run_check(Path(path), profile, strict=strict)


class VisualQATest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        p = self.d / name
        p.write_text(text)
        return p

    def svg(self, name, body, view="0 0 200 100"):
        return self.write(name, f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}"><rect width="100%" height="100%" fill="#fff"/>{body}</svg>')

    def test_svg_truncation_positive_negative(self):
        clean = self.svg("clean.svg", '<text x="10" y="30" font-size="16" fill="#000">Clean</text>')
        bad = self.svg("bad.svg", '<text x="190" y="30" font-size="16" fill="#000">Clipped label</text>')
        self.assertEqual(run(clean)["summary"]["errors"], 0)
        self.assertIn("SVG_TRUNCATION", {x["rule_id"] for x in run(bad)["findings"]})

    def test_svg_overlap_positive_negative(self):
        clean = self.svg("clean.svg", '<text x="10" y="30" font-size="16">One</text><text x="10" y="70" font-size="16">Two</text>')
        bad = self.svg("bad.svg", '<text x="10" y="30" font-size="16">One</text><text x="12" y="31" font-size="16">Two</text>')
        self.assertEqual(run(clean)["summary"]["errors"], 0)
        self.assertIn("SVG_TEXT_OVERLAP", {x["rule_id"] for x in run(bad)["findings"]})

    def test_svg_contrast_positive_negative(self):
        clean = self.svg("clean.svg", '<text x="10" y="30" font-size="16" fill="#000">Readable</text>')
        bad = self.svg("bad.svg", '<text x="10" y="30" font-size="16" fill="#A0A0A0">Faint</text>')
        self.assertEqual(run(clean)["summary"]["errors"], 0)
        self.assertIn("WCAG_CONTRAST", {x["rule_id"] for x in run(bad)["findings"]})

    def test_svg_font_positive_negative(self):
        clean = self.svg("clean.svg", '<text x="10" y="30" font-size="8pt">Journal text</text>')
        bad = self.svg("bad.svg", '<text x="10" y="30" font-size="4pt">Tiny</text>')
        self.assertEqual(run(clean, "journal")["summary"]["errors"], 0)
        self.assertIn("MIN_FONT_SIZE", {x["rule_id"] for x in run(bad, "journal")["findings"]})

    def test_svg_cvd_positive_negative(self):
        bad = self.svg("bad.svg", '<rect x="10" y="10" width="30" height="30" fill="#D62728"/><rect x="50" y="10" width="30" height="30" fill="#2CA02C"/>')
        clean = self.svg("clean.svg", '<rect x="10" y="10" width="30" height="30" fill="#0072B2"/><rect x="50" y="10" width="30" height="30" fill="#E69F00"/>')
        self.assertIn("CVD_DISTINGUISHABILITY", {x["rule_id"] for x in run(bad)["findings"]})
        self.assertEqual(run(clean)["summary"]["errors"], 0)

    def test_html_real_chrome_checks(self):
        clean = self.write("clean.html", """<!doctype html><style>body{background:#fff;color:#111} .label{font-size:16px;display:block;margin:24px}</style><div class=label>Readable label</div>""")
        bad = self.write("bad.html", """<!doctype html><style>.clip{width:30px;height:20px;overflow:hidden;font-size:8px}.a,.b{position:absolute;left:10px;top:10px;color:#aaa}.b{left:12px}</style><div class=clip>Very long clipped label</div><span class=a>Overlap</span><span class=b>Overlap</span>""")
        good = run(clean, "web")
        badr = run(bad, "web")
        self.assertEqual(good["summary"]["errors"], 0, good)
        rules = {x["rule_id"] for x in badr["findings"]}
        self.assertTrue({"HTML_TRUNCATION", "HTML_TEXT_OVERLAP", "WCAG_CONTRAST", "MIN_FONT_SIZE"} <= rules, badr)

    def make_png(self, name, clipped=False, washed=False):
        im = Image.new("RGB", (640, 480), "white")
        d = ImageDraw.Draw(im)
        if clipped: d.rectangle((0, 200, 12, 215), fill=(0, 0, 0))
        if washed: d.line((100, 100, 500, 100), fill=(190, 190, 190), width=4)
        p = self.d / name; im.save(p, dpi=(300, 300)); return p

    def test_png_edge_low_contrast_and_positive(self):
        clean = self.make_png("clean.png")
        bad = self.make_png("bad.png", clipped=True, washed=True)
        self.assertEqual(run(clean, "journal")["summary"]["errors"], 0)
        rules = {x["rule_id"] for x in run(bad, "journal")["findings"]}
        self.assertIn("PNG_EDGE_CLIPPING", rules)
        self.assertIn("PNG_LOW_CONTRAST", rules)

    def test_png_resolution_negative(self):
        p = self.d / "small.png"; Image.new("RGB", (100, 100), "white").save(p)
        self.assertIn("PNG_RESOLUTION", {x["rule_id"] for x in run(p, "ppt")["findings"]})

    def tokens(self, name, bad=False):
        palette = ["#D62728", "#2CA02C"] if bad else ["#0072B2", "#E69F00"]
        text = "#A0A0A0" if bad else "#111827"
        obj = {"color": {"categorical": {"one": {"$value": palette[0]}, "two": {"$value": palette[1]}}, "text": {"primary": {"$value": text}}, "surface": {"canvas": {"$value": "#FFFFFF"}}}, "fontSize": {"body": {"$value": "16px"}}}
        return self.write(name, json.dumps(obj))

    def glb(self, name, *, scale=None, rotation=None, matrix=None, black=False, base_color=None, roughness=0.35, valid=True, extra=None):
        color = base_color if base_color is not None else ([0.001, 0.001, 0.001, 1] if black else [0.5, 0.5, 0.5, 1])
        doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{}],
               "meshes": [{}], "nodes": [{}], "materials": [{"pbrMetallicRoughness": {
                   "baseColorFactor": color,
                   "roughnessFactor": roughness}}]}
        if scale is not None:
            doc["nodes"][0]["scale"] = scale
        if rotation is not None:
            doc["nodes"][0]["rotation"] = rotation
        if matrix is not None:
            doc["nodes"][0]["matrix"] = matrix
        if extra:
            doc.update(extra)
        raw = json.dumps(doc, separators=(",", ":")).encode("utf-8")
        raw += b" " * ((4 - len(raw) % 4) % 4)
        payload = b"glTF" if valid else b"bad!"
        payload += struct.pack("<II", 2, 20 + len(raw))
        payload += struct.pack("<II", len(raw), 0x4E4F534A) + raw
        return self._write_bytes(name, payload)

    def _write_bytes(self, name, data):
        p = self.d / name
        p.write_bytes(data)
        return p

    def test_svg_forbidden_font_hygiene_profiles(self):
        clean = self.write("inter.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><style>text{font-family:Inter}</style><text x="10" y="30" font-size="16">Clean</text></svg>')
        bad = self.write("dejavu.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><style>text{font-family:DejaVu Sans}</style><text x="10" y="30" font-size="16">Bad</text></svg>')
        self.assertNotIn("SVG_FORBIDDEN_FONT", {f["rule_id"] for f in run(clean, "journal")["findings"]})
        report = run(bad, "journal")
        self.assertIn("SVG_FORBIDDEN_FONT", {f["rule_id"] for f in report["findings"]})
        finding = next(f for f in report["findings"] if f["rule_id"] == "SVG_FORBIDDEN_FONT")
        self.assertEqual(finding["severity"], "error")
        custom = self.write("custom-property.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><style>:root{--font-family:DejaVu Sans} text{font:16px Inter}</style><text x="10" y="30">Clean</text></svg>')
        self.assertNotIn("SVG_FORBIDDEN_FONT", {f["rule_id"] for f in run(custom, "journal")["findings"]})
        shorthand = self.write("font-shorthand.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><style>text{font:16px DejaVu Sans}</style><text x="10" y="30">Bad</text></svg>')
        self.assertIn("SVG_FORBIDDEN_FONT", {f["rule_id"] for f in run(shorthand, "journal")["findings"]})

    def test_svg_legend_completeness_and_ui_false_positive(self):
        def chart(name, legend):
            return self.write(name, f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">
              <g id="series_a"><path d="M10 80L90 20" stroke="#0072B2" fill="none"/></g>
              <g id="series_b"><path d="M10 20L90 80" stroke="#E69F00" fill="none"/></g>{legend}</svg>''')
        bad = chart("chart-bad.svg", '<g id="legend"><text x="120" y="20">A</text></g>')
        good = chart("chart-good.svg", '<g id="legend"><text x="120" y="20">A</text><text x="120" y="40">B</text></g>')
        self.assertIn("SVG_LEGEND_COMPLETENESS", {f["rule_id"] for f in run(bad)["findings"]})
        self.assertEqual(run(good)["summary"]["errors"], 0)
        ui = self.write("ui.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect width="80" height="40" fill="#0072B2"/><path d="M5 5h10" stroke="#E69F00"/></svg>')
        self.assertNotIn("SVG_LEGEND_COMPLETENESS", {f["rule_id"] for f in run(ui)["findings"]})

    def test_glb_container_transforms_materials_and_clean_fixture(self):
        clean = self.glb("clean.glb")
        self.assertEqual(run(clean)["summary"]["errors"], 0)
        self.assertEqual(run(clean)["summary"]["warnings"], 0)
        charcoal = self.glb("charcoal.glb", base_color=[0.0073, 0.0073, 0.0073, 1])
        self.assertNotIn("GLB_MATERIAL_PHYSICAL_BOUNDS", {f["rule_id"] for f in run(charcoal)["findings"]})
        broken = self.glb("broken.glb", scale=[2, 1, 1], black=True, roughness=0.02)
        rules = {f["rule_id"] for f in run(broken)["findings"]}
        self.assertIn("GLB_UNAPPLIED_TRANSFORM", rules)
        self.assertIn("GLB_MATERIAL_PHYSICAL_BOUNDS", rules)
        corrupt = self.glb("corrupt.glb", valid=False)
        self.assertIn("GLB_VALID_CONTAINER", {f["rule_id"] for f in run(corrupt)["findings"]})

    def test_glb_malformed_arrays_and_matrix_quaternion_transforms(self):
        malformed = self.glb("malformed.glb", extra={"nodes": None, "materials": 5})
        malformed_report = run(malformed)
        self.assertGreaterEqual(malformed_report["summary"]["errors"], 2)
        self.assertIn("GLB_VALID_CONTAINER", {f["rule_id"] for f in malformed_report["findings"]})
        matrix = [1, 0, 0, 0, 0, 2, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
        scaled = run(self.glb("matrix.glb", matrix=matrix))
        self.assertIn("GLB_UNAPPLIED_TRANSFORM", {f["rule_id"] for f in scaled["findings"]})
        rotated = run(self.glb("rotation.glb", rotation=[0, 0, 0.7071068, 0.7071068]))
        self.assertIn("GLB_UNAPPLIED_TRANSFORM", {f["rule_id"] for f in rotated["findings"]})

    def test_svg_plot_callouts_and_legend_class(self):
        def plot(name, labels, legend="") :
            text = "".join(f'<text x="80" y="{20 + i * 20}" fill="{color}">{label}</text>' for i, (color, label) in enumerate(labels))
            return self.write(name, f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><g id="plot-area">
              <path d="M10 80L90 20" stroke="#0072B2" fill="none"/><path d="M10 20L90 80" stroke="#E69F00" fill="none"/>{text}</g>{legend}</svg>''')
        labels = [("#0072B2", "A"), ("#E69F00", "B")]
        self.assertNotIn("SVG_LEGEND_COMPLETENESS", {f["rule_id"] for f in run(plot("callouts.svg", labels))["findings"]})
        swatch = '<g class="legend"><rect width="20" height="10" fill="#0072B2"/><rect x="20" width="20" height="10" fill="#E69F00"/></g>'
        self.assertNotIn("SVG_LEGEND_COMPLETENESS", {f["rule_id"] for f in run(plot("swatch.svg", labels, swatch))["findings"]})
        self.assertIn("SVG_LEGEND_COMPLETENESS", {f["rule_id"] for f in run(plot("one-callout.svg", labels[:1]))["findings"]})
        semantic = self.write("legend-class.svg", '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">
          <g id="series_a"><path d="M10 80L90 20" stroke="#0072B2"/></g>
          <g id="series_b"><path d="M10 20L90 80" stroke="#E69F00"/></g>
          <g class="legend"><text x="120" y="20">A</text><text x="120" y="40">B</text></g></svg>''')
        self.assertNotIn("SVG_LEGEND_COMPLETENESS", {f["rule_id"] for f in run(semantic)["findings"]})

    def test_check_dir_json_schema_and_exit_codes(self):
        clean_dir = self.d / "clean"
        clean_dir.mkdir()
        (clean_dir / "clean.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><text x="10" y="30" font-size="16">Clean</text></svg>')
        (clean_dir / "tokenizer.json").write_text('{"name":"not a design token file"}')
        self.glb_from = self.glb("clean.glb")
        self.glb_from.rename(clean_dir / "clean.glb")
        good = subprocess.run([sys.executable, str(TOOL), "check-dir", str(clean_dir), "--format", "json"], text=True, capture_output=True)
        self.assertEqual(good.returncode, 0, good.stderr)
        report = json.loads(good.stdout)
        self.assertEqual(report["tool_version"], "0.2.0")
        self.assertEqual(set(report["summary"]), {"files_checked", "passed", "warned", "failed", "total_errors", "total_warnings", "total_skipped"})
        bad_dir = self.d / "bad"
        bad_dir.mkdir()
        (bad_dir / "bad.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><text x="19" y="10" font-size="4">Too small</text></svg>')
        bad = subprocess.run([sys.executable, str(TOOL), "check-dir", str(bad_dir), "--format", "json"], text=True, capture_output=True)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stdout)["status"], "fail")

    def test_check_dir_prunes_generated_directories_and_strict_skips(self):
        for dirname in (".git", ".venv", "__pycache__", "node_modules"):
            nested = self.d / dirname
            nested.mkdir()
            (nested / "bad.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><text x="19" y="10" font-size="4">Bad</text></svg>')
        from tools.visual_qa import _check_directory, main
        report = _check_directory(self.d, "general", (1440, 900), False, [])
        self.assertEqual(report["summary"]["files_checked"], 0)
        page = self.write("needs-browser.html", "<p>browser check</p>")
        with patch("tools.visual_qa.chrome_path", return_value=None):
            strict_report = _check_directory(self.d, "general", (1440, 900), True, [])
            self.assertGreater(strict_report["summary"]["total_skipped"], 0)
            self.assertEqual(strict_report["status"], "fail")
            self.assertEqual(main(["check-dir", str(self.d), "--strict", "--format", "json"]), 1)

    def test_tokens_positive_negative(self):
        good = run(self.tokens("good.json"), "web")
        bad = run(self.tokens("bad.json", True), "web")
        self.assertEqual(good["summary"]["errors"], 0, good)
        rules = {x["rule_id"] for x in bad["findings"]}
        self.assertIn("TOKENS_CVD_DISTINGUISHABILITY", rules)
        self.assertIn("TOKENS_WCAG_CONTRAST", rules)

    def test_strict_skipped_fails(self):
        page = self.write("skip.html", "<p>browser check</p>")
        with patch("tools.visual_qa.chrome_path", return_value=None):
            report = run(page, strict=True)
            from tools.visual_qa import main
            self.assertEqual(main(["check", str(page), "--strict", "--format", "json"]), 1)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(report["summary"]["checks_skipped"])

    def test_svg_stroke_only_palette(self):
        bad = self.svg("stroke.svg", '<path d="M10 10 L80 10" fill="none" stroke="#D62728"/><path d="M10 20 L80 20" fill="none" stroke="#2CA02C"/>')
        self.assertIn("CVD_DISTINGUISHABILITY", {x["rule_id"] for x in run(bad)["findings"]})

    def test_structured_alpha_and_svg_local_background_anchor_defs(self):
        alpha = self.write("alpha.json", json.dumps({"color": {"text": {"primary": {"$value": {"colorSpace": "srgb", "hex": "#000000", "alpha": 0.15}},}, "surface": {"canvas": {"$value": "#FFFFFF"}}}}))
        self.assertIn("TOKENS_WCAG_CONTRAST", {x["rule_id"] for x in run(alpha)["findings"]})
        svg = self.write("dark.svg", '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><defs><text x="-100" y="-100">hidden</text></defs><rect width="200" height="100" fill="#111827"/><text text-anchor="end" x="190" y="30" fill="#fff" font-size="16">End</text><text text-anchor="middle" x="100" y="70" fill="#fff" font-size="16">Middle</text></svg>''')
        report = run(svg)
        self.assertEqual(report["summary"]["errors"], 0, report)

    def test_tokens_multiple_palette_modes_and_rem(self):
        obj = {"color": {
            "categorical": {"okabeIto": {"blue": {"$value": "#0072B2"}, "orange": {"$value": "#E69F00"}}, "tolVibrant": {"blue": {"$value": "#332288"}, "yellow": {"$value": "#CCBB44"}}},
            "sequential": {"one": {"$value": "#EEEEEE"}, "two": {"$value": "#111111"}},
            "text": {"primary": {"$value": "#111827"}, "onDark": {"$value": "#FFFFFF"}, "onBrand": {"$value": "#FFFFFF"}},
            "surface": {"canvas": {"$value": "#FFFFFF"}, "darkCanvas": {"$value": "#111827"}},
            "brand": {"primary": {"$value": "#2563EB"}},
        }, "fontSize": {"body": {"$value": {"value": 1, "unit": "rem"}}}}
        report = run(self.write("modes.json", json.dumps(obj)), "web")
        self.assertEqual(report["summary"]["errors"], 0, report)
        self.assertEqual(report["metrics"]["min_font_size_px"], 16)

    def test_cli_invalid_viewport_and_out(self):
        svg = self.svg("cli.svg", '<text x="10" y="30" font-size="16">ok</text>')
        from tools.visual_qa import main
        self.assertEqual(main(["check", str(svg), "--viewport", "0x0"]), 2)
        self.assertEqual(main(["check", str(svg), "--out", str(self.d / "missing" / "report.json")]), 2)

    def test_detection_rate_all_target_types(self):
        svg_bad = self.svg("rate_svg_bad.svg", '<text x="198" y="20" font-size="4pt" fill="#A0A0A0">bad</text>')
        svg_good = self.svg("rate_svg_good.svg", '<text x="10" y="30" font-size="16" fill="#000">good</text>')
        html_bad = self.write("rate_bad.html", '<style>.x{width:20px;height:10px;overflow:hidden;font-size:8px}</style><div class=x>long clipped text</div>')
        html_good = self.write("rate_good.html", '<div style="font-size:16px;color:#111">good</div>')
        png_bad = self.make_png("rate_bad.png", clipped=True)
        png_good = self.make_png("rate_good.png")
        tok_bad = self.tokens("rate_bad.json", True)
        tok_good = self.tokens("rate_good.json")
        negatives = [svg_bad, html_bad, png_bad, tok_bad]
        positives = [svg_good, html_good, png_good, tok_good]
        tp = sum(bool(run(p, "web")["findings"]) for p in negatives)
        fn = len(negatives) - tp
        fp = sum(bool(run(p, "web")["findings"]) for p in positives)
        tn = len(positives) - fp
        self.assertEqual((tp, fp, tn, fn), (4, 0, 4, 0))

    def test_detection_rate_and_cli(self):
        negatives = [self.svg("n.svg", '<text x="198" y="20" font-size="4pt" fill="#A0A0A0">bad</text>')]
        positives = [self.svg("p.svg", '<text x="10" y="30" font-size="16" fill="#000">good</text>')]
        tp = sum(run(p)["summary"]["errors"] > 0 for p in negatives)
        tn = sum(run(p)["summary"]["errors"] == 0 for p in positives)
        self.assertEqual((tp, tn), (1, 1))
        bad = self.d / "n.svg"; good = self.d / "p.svg"
        rbad = subprocess.run([sys.executable, str(TOOL), "check", str(bad), "--format", "json"], text=True, capture_output=True)
        rgood = subprocess.run([sys.executable, str(TOOL), "check", str(good), "--format", "json"], text=True, capture_output=True)
        self.assertEqual(rbad.returncode, 1); self.assertEqual(rgood.returncode, 0)
        self.assertEqual(json.loads(rbad.stdout)["target_type"], "svg")


if __name__ == "__main__":
    unittest.main()
