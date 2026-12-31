#!/usr/bin/env python3
"""Pure, deterministic visual quality assurance for SVG, HTML, raster and tokens.

The implementation intentionally has no browser automation dependency.  HTML checks use
Chrome's DevTools Protocol when a Chrome binary is available and otherwise report the
browser checks as skipped.
"""
from __future__ import annotations

import argparse
import base64
import colorsys
import fnmatch
import hashlib
import json
import math
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Any, Iterable

try:
    from PIL import Image, ImageColor
except Exception:  # pragma: no cover - optional at runtime
    Image = None
    ImageColor = None
try:
    import numpy as np
except Exception:  # pragma: no cover - optional at runtime
    np = None

TOOL_VERSION = "0.2.0"
PROFILES = {"general", "journal", "web", "ppt"}
PROFILE_FONT = {
    "journal": (6.67, 9.33),
    "web": (11.0, 12.0),
    "ppt": (16.0, 18.67),
    "general": (9.0, 11.0),
}

# CSS named colours used by common design assets.  The full basic CSS set is included.
NAMED = {
    "black":"#000000", "silver":"#c0c0c0", "gray":"#808080", "grey":"#808080", "white":"#ffffff",
    "maroon":"#800000", "red":"#ff0000", "purple":"#800080", "fuchsia":"#ff00ff", "magenta":"#ff00ff",
    "green":"#008000", "lime":"#00ff00", "olive":"#808000", "yellow":"#ffff00", "navy":"#000080",
    "blue":"#0000ff", "teal":"#008080", "aqua":"#00ffff", "cyan":"#00ffff", "orange":"#ffa500",
    "transparent":"#00000000", "rebeccapurple":"#663399", "brown":"#a52a2a", "pink":"#ffc0cb",
    "gold":"#ffd700", "tomato":"#ff6347", "coral":"#ff7f50", "indigo":"#4b0082", "violet":"#ee82ee",
    "slategray":"#708090", "slategrey":"#708090", "lightgray":"#d3d3d3", "lightgrey":"#d3d3d3",
    "darkgray":"#a9a9a9", "darkgrey":"#a9a9a9", "whitesmoke":"#f5f5f5", "beige":"#f5f5dc",
}

# Machado et al. 2009 matrices at severity 1.0, in linear RGB.
CVD = {
    "protanopia": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deuteranopia": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "tritanopia": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def parse_color(value: Any) -> tuple[float, float, float, float] | None:
    """Parse CSS colour syntax into sRGB floats and alpha."""
    if not isinstance(value, str):
        return None
    s = value.strip().lower()
    if s in NAMED:
        s = NAMED[s]
    elif ImageColor is not None and not s.startswith("#") and not s.startswith(("rgb(", "rgba(")):
        try:
            r, g, b = ImageColor.getrgb(s)
            return r / 255, g / 255, b / 255, 1.0
        except Exception:
            pass
    if s == "none" or s == "currentcolor" or s == "inherit":
        return None
    if s.startswith("#"):
        h = s[1:]
        if len(h) in (3, 4): h = "".join(c * 2 for c in h)
        if len(h) == 6: h += "ff"
        if len(h) == 8:
            try: return tuple(int(h[i:i+2], 16) / 255 for i in range(0, 8, 2))  # type: ignore
            except ValueError: return None
    m = re.fullmatch(r"rgba?\(\s*([^)]*)\)", s)
    if m:
        parts = [x.strip() for x in re.split(r"\s*[,/]\s*|\s+", m.group(1).strip()) if x.strip()]
        if len(parts) >= 3:
            def chan(x: str) -> float:
                return clamp(float(x[:-1]) / 100 if x.endswith("%") else float(x) / 255)
            try:
                alpha = 1.0 if len(parts) < 4 else clamp(float(parts[3][:-1]) / 100 if parts[3].endswith("%") else float(parts[3]))
                return chan(parts[0]), chan(parts[1]), chan(parts[2]), alpha
            except ValueError: return None
    return None


def composite(fg: tuple[float, float, float, float], bg: tuple[float, float, float, float] = (1, 1, 1, 1)) -> tuple[float, float, float, float]:
    a = fg[3] + bg[3] * (1 - fg[3])
    if a <= 0: return 0, 0, 0, 0
    return tuple((fg[i] * fg[3] + bg[i] * bg[3] * (1 - fg[3])) / a for i in range(3)) + (a,)


def srgb_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb: Iterable[float]) -> float:
    r, g, b = (srgb_linear(float(x)) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[float, float, float, float] | Iterable[float], b: tuple[float, float, float, float] | Iterable[float]) -> float:
    aa = tuple(a)[:3]; bb = tuple(b)[:3]
    l1, l2 = luminance(aa), luminance(bb)
    return (max(l1, l2) + .05) / (min(l1, l2) + .05)


def cvd_rgb(rgb: Iterable[float], kind: str) -> tuple[float, float, float]:
    lin = [srgb_linear(clamp(float(x))) for x in rgb]
    mat = CVD[kind]
    out = [sum(mat[i][j] * lin[j] for j in range(3)) for i in range(3)]
    def encode(x: float) -> float:
        x = clamp(x)
        return 12.92 * x if x <= .0031308 else 1.055 * (x ** (1 / 2.4)) - .055
    return tuple(encode(x) for x in out)


def rgb_to_lab(rgb: Iterable[float]) -> tuple[float, float, float]:
    r, g, b = [srgb_linear(clamp(float(x))) for x in rgb]
    x = (r * .4124564 + g * .3575761 + b * .1804375) / .95047
    y = (r * .2126729 + g * .7151522 + b * .0721750) / 1.0
    z = (r * .0193339 + g * .1191920 + b * .9503041) / 1.08883
    def f(t: float) -> float: return t ** (1/3) if t > 0.008856451679 else 7.787037037 * t + 16/116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e00(rgb1: Iterable[float], rgb2: Iterable[float]) -> float:
    # CIEDE2000, Sharma et al. 2005, with degrees converted explicitly.
    L1, a1, b1 = rgb_to_lab(rgb1); L2, a2, b2 = rgb_to_lab(rgb2)
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2); Cbar = (C1 + C2) / 2
    G = .5 * (1 - math.sqrt(Cbar ** 7 / (Cbar ** 7 + 25 ** 7)))
    ap1, ap2 = (1 + G) * a1, (1 + G) * a2
    cp1, cp2 = math.hypot(ap1, b1), math.hypot(ap2, b2)
    def hp(a: float, b: float) -> float:
        h = math.degrees(math.atan2(b, a)); return h + 360 if h < 0 else h
    h1, h2 = hp(ap1, b1), hp(ap2, b2)
    dL, dC = L2 - L1, cp2 - cp1
    dh = h2 - h1
    if cp1 * cp2 == 0: dh = 0
    elif dh > 180: dh -= 360
    elif dh < -180: dh += 360
    dH = 2 * math.sqrt(cp1 * cp2) * math.sin(math.radians(dh / 2))
    Lbar, Cp = (L1 + L2) / 2, (cp1 + cp2) / 2
    if cp1 * cp2 == 0: hbar = h1 + h2
    elif abs(h1 - h2) <= 180: hbar = (h1 + h2) / 2
    elif h1 + h2 < 360: hbar = (h1 + h2 + 360) / 2
    else: hbar = (h1 + h2 - 360) / 2
    T = 1 - .17 * math.cos(math.radians(hbar - 30)) + .24 * math.cos(math.radians(2*hbar)) + .32 * math.cos(math.radians(3*hbar + 6)) - .20 * math.cos(math.radians(4*hbar - 63))
    Sl = 1 + .015 * (Lbar - 50) ** 2 / math.sqrt(20 + (Lbar - 50) ** 2)
    Sc, Sh = 1 + .045 * Cp, 1 + .015 * Cp * T
    Rt = -2 * math.sqrt(Cp ** 7 / (Cp ** 7 + 25 ** 7)) * math.sin(math.radians(60 * math.exp(-((hbar - 275) / 25) ** 2)))
    return math.sqrt((dL / Sl) ** 2 + (dC / Sc) ** 2 + (dH / Sh) ** 2 + Rt * (dC / Sc) * (dH / Sh))


def is_neutral(rgb: Iterable[float], tolerance: float = .06) -> bool:
    x = list(rgb); return max(x) - min(x) < tolerance


def color_pairs(colors: list[tuple[float, float, float]]) -> tuple[float | None, list[tuple[str, float, int, int]]]:
    if len(colors) < 2: return None, []
    mins: list[tuple[str, float, int, int]] = []
    normal_min = min(delta_e00(colors[i], colors[j]) for i, j in combinations(range(len(colors)), 2))
    for kind in CVD:
        vals = [(delta_e00(cvd_rgb(colors[i], kind), cvd_rgb(colors[j], kind)), i, j) for i, j in combinations(range(len(colors)), 2)]
        val, i, j = min(vals)
        mins.append((kind, val, i, j))
    return normal_min, mins


class Report:
    def __init__(self, target: str, target_type: str, profile: str):
        self.data = {"tool_version": TOOL_VERSION, "target": target, "target_type": target_type, "profile": profile,
                     "status": "pass", "summary": {"errors": 0, "warnings": 0, "checks_run": [], "checks_skipped": []},
                     "metrics": {}, "findings": []}
    def run(self, name: str):
        if name not in self.data["summary"]["checks_run"]: self.data["summary"]["checks_run"].append(name)
    def skip(self, check: str, reason: str): self.data["summary"]["checks_skipped"].append({"check": check, "reason": reason})
    def metric(self, key: str, value: Any): self.data["metrics"][key] = value
    def finding(self, rule: str, severity: str, message: str, locator: str = "", measured: Any = None, threshold: Any = None):
        self.data["findings"].append({"rule_id": rule, "severity": severity, "message": message, "locator": locator, "measured": measured, "threshold": threshold})
        self.data["summary"]["errors" if severity == "error" else "warnings"] += 1
    def finish(self, strict: bool = False):
        e, w = self.data["summary"]["errors"], self.data["summary"]["warnings"]
        self.data["status"] = "fail" if e or (strict and w) else ("warn" if w or self.data["summary"]["checks_skipped"] else "pass")
        return self.data


def parse_num(v: Any, default: float = 0.0, relative: float | None = None) -> float:
    if v is None: return default
    m = re.search(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", str(v))
    if not m: return default
    try: return float(m.group())
    except ValueError: return default


def css_style(el: ET.Element, styles: dict[str, dict[str, str]]) -> dict[str, str]:
    out: dict[str, str] = {}
    cls = el.attrib.get("class", "").split()
    for c in cls: out.update(styles.get("." + c, {}))
    out.update(styles.get(el.tag.split("}")[-1], {}))
    for k, v in el.attrib.items():
        if k == "style":
            for item in v.split(";"):
                if ":" in item:
                    a, b = item.split(":", 1); out[a.strip()] = b.strip()
        elif k in {"fill", "stroke", "font-size", "font-family", "font-weight", "opacity", "color", "text-anchor", "display", "visibility", "clip-path"}:
            out[k] = v
    return out


def parse_css(root: ET.Element) -> dict[str, dict[str, str]]:
    rules: dict[str, dict[str, str]] = {}
    for e in root.iter():
        if e.tag.split("}")[-1] == "style" and e.text:
            for sel, body in re.findall(r"([^{}]+)\{([^{}]+)\}", e.text):
                props = {}
                for bit in body.split(";"):
                    if ":" in bit:
                        k, v = bit.split(":", 1); props[k.strip()] = v.strip()
                for s in sel.split(","): rules[s.strip()] = props
    return rules


def matrix_for_transform(s: str | None) -> tuple[float, float, float, float, float, float]:
    a, b, c, d, e, f = 1, 0, 0, 1, 0, 0
    if not s: return a, b, c, d, e, f
    for name, vals in re.findall(r"(translate|scale|rotate|matrix)\s*\(([^)]*)\)", s):
        nums = [parse_num(x) for x in re.split(r"[,\s]+", vals.strip()) if x]
        if name == "translate": t = (1, 0, 0, 1, nums[0] if nums else 0, nums[1] if len(nums) > 1 else 0)
        elif name == "scale": t = (nums[0] if nums else 1, 0, 0, nums[1] if len(nums)>1 else (nums[0] if nums else 1), 0, 0)
        elif name == "rotate":
            angle = math.radians(nums[0] if nums else 0); co, si = math.cos(angle), math.sin(angle)
            t = (co, si, -si, co, 0, 0)
        else: t = tuple((nums + [0]*6)[:6])
        aa, bb, cc, dd, ee, ff = t
        a, b, c, d, e, f = a*aa+c*bb, b*aa+d*bb, a*cc+c*dd, b*cc+d*dd, a*ee+c*ff+e, b*ee+d*ff+f
    return a, b, c, d, e, f


def apply_pt(m, x, y): return m[0]*x + m[2]*y + m[4], m[1]*x + m[3]*y + m[5]


def transformed_bbox(m, x: float, y: float, w: float, h: float) -> tuple[float, float, float, float]:
    pts = [apply_pt(m, x, y), apply_pt(m, x + w, y), apply_pt(m, x, y + h), apply_pt(m, x + w, y + h)]
    return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


def resolved_svg_style(e: ET.Element, parent: dict[ET.Element, ET.Element], styles: dict[str, dict[str, str]]) -> dict[str, str]:
    chain = []
    q = e
    while q is not None:
        chain.append(q)
        q = parent.get(q)
    result: dict[str, str] = {}
    for n in reversed(chain):
        result.update(css_style(n, styles))
    return result


def _svg_handoff_checks(root: ET.Element, elems: list[ET.Element], parent: dict[ET.Element, ET.Element],
                        styles: dict[str, dict[str, str]], rep: Report, profile: str) -> None:
    """Run deterministic SVG handoff checks that do not depend on rendering."""
    # Font declarations can occur directly on an element, in an inline style, or in
    # a stylesheet rule.  Resolved styles cover all three locations, while the raw
    # declaration scan also catches an unused rule that would drift after import.
    font_locs: list[str] = []
    family_decl = re.compile(r"(?:^|[;{\s])font-family\s*:\s*[^;{}]*DejaVu", re.I)
    shorthand_decl = re.compile(r"(?:^|[;{\s])font\s*:\s*[^;{}]*DejaVu", re.I)
    for e in elems:
        tag = e.tag.split("}")[-1]
        if tag == "style" and e.text and (family_decl.search(e.text) or shorthand_decl.search(e.text)):
            font_locs.append("style")
        st = resolved_svg_style(e, parent, styles)
        if re.search(r"DejaVu", st.get("font-family", ""), re.I):
            font_locs.append(tag)
        inline = e.attrib.get("style", "")
        if family_decl.search(inline) or shorthand_decl.search(inline):
            font_locs.append(tag)
        if re.search(r"DejaVu", e.attrib.get("font-family", ""), re.I):
            font_locs.append(tag)
    rep.run("svg_font_hygiene")
    if font_locs:
        severity = "error" if profile == "journal" else "warning"
        rep.finding("SVG_FORBIDDEN_FONT", severity,
                    "SVG declares forbidden DejaVu fallback font", ",".join(sorted(set(font_locs))),
                    len(font_locs), 0)

    semantic_groups = []
    for e in elems:
        if e.tag.split("}")[-1] != "g":
            continue
        ident = e.attrib.get("id", "")
        if re.match(r"(?:series|line)_[^\s]+", ident, re.I) or e.attrib.get("data-series"):
            semantic_groups.append(e)
    legend_groups = [e for e in elems if e.tag.split("}")[-1] == "g" and
                     ("legend" in e.attrib.get("id", "").lower() or "legend" in e.attrib.get("class", "").lower())]
    legend_group_ids = {id(g) for g in legend_groups}
    legend_texts = [" ".join("".join(t.itertext()).split()) for g in legend_groups
                    for t in g.iter() if t.tag.split("}")[-1] == "text" and "".join(t.itertext()).strip()]
    # A direct callout is accepted when its colour matches a plotted series colour.
    # This intentionally stays conservative so UI cards and icons do not become
    # scientific figures merely because they contain multiple coloured paths.
    series_colors: set[tuple[float, float, float]] = set()
    for group in semantic_groups:
        for child in group.iter():
            st = resolved_svg_style(child, parent, styles)
            for key in ("stroke", "fill"):
                c = parse_color(st.get(key))
                if c and c[3] > .5 and not is_neutral(c[:3]):
                    series_colors.add(tuple(round(v, 3) for v in c[:3]))
    colored_data = []
    for e in elems:
        tag = e.tag.split("}")[-1]
        if tag not in {"path", "polyline"} or e in semantic_groups:
            continue
        # Heuristic coloured-path inference is limited to an explicitly named
        # plot/chart region.  This avoids treating multi-colour icons and UI
        # cards as scientific figures.  Semantic series groups above remain
        # deterministic and do not need this hint.
        q = e
        in_plot_area = False
        while q is not None:
            marker = (q.attrib.get("id", "") + " " + q.attrib.get("class", "")).lower()
            if re.search(r"(?:^|[-_ ])(?:plot|chart|graph|axes|data[-_ ]?region)(?:$|[-_ ])", marker):
                in_plot_area = True
                break
            q = parent.get(q)
        if not in_plot_area:
            continue
        st = resolved_svg_style(e, parent, styles)
        c = parse_color(st.get("stroke") or st.get("fill"))
        ident = e.attrib.get("id", "").lower()
        if c and c[3] > .5 and not is_neutral(c[:3]) and not any(x in ident for x in ("axis", "grid", "background", "bg")):
            colored_data.append(e)
            series_colors.add(tuple(round(v, 3) for v in c[:3]))
    matching_callout_labels: set[str] = set()
    for t in [e for e in elems if e.tag.split("}")[-1] == "text" and "".join(e.itertext()).strip()]:
        q = t
        in_legend = False
        while q is not None:
            if id(q) in legend_group_ids:
                in_legend = True
                break
            q = parent.get(q)
        if in_legend:
            continue
        st = resolved_svg_style(t, parent, styles)
        c = parse_color(st.get("fill") or st.get("color"))
        if c and tuple(round(v, 3) for v in c[:3]) in series_colors:
            matching_callout_labels.add(" ".join("".join(t.itertext()).split()))
    inferred_series = max(len(colored_data), len(series_colors))
    series_count = len(semantic_groups) if semantic_groups else (inferred_series if inferred_series >= 2 else 0)
    rep.metric("svg_series_count", series_count)
    rep.metric("svg_legend_text_count", len(legend_texts))
    rep.metric("svg_direct_callout_count", len(matching_callout_labels))
    rep.run("svg_legend_completeness")
    total_labels = len(legend_texts) + len(matching_callout_labels)
    if series_count >= 2 and total_labels < series_count:
        severity = "error" if len(semantic_groups) >= 2 and legend_groups else "warning"
        rep.finding("SVG_LEGEND_COMPLETENESS", severity,
                    f"Plotted series ({series_count}) exceed legend/direct labels ({total_labels})",
                    "legend" if legend_groups else "svg", total_labels, series_count)


def _svg_engine(path: Path, profile: str) -> dict:
    target = str(path); rep = Report(target, "svg", profile)
    try: root = ET.parse(path).getroot()
    except Exception as exc:
        rep.finding("SVG_PARSE", "error", f"Unable to parse SVG: {exc}", target); return rep.finish()
    styles = parse_css(root); elems = list(root.iter())
    vb = root.attrib.get("viewBox") or root.attrib.get("viewbox")
    if vb:
        vals = [parse_num(x) for x in re.split(r"[,\s]+", vb.strip()) if x]; view = tuple((vals + [0,0,0,0])[:4])
    else:
        view = (0, 0, parse_num(root.attrib.get("width"), 0), parse_num(root.attrib.get("height"), 0))
    if view[2] <= 0 or view[3] <= 0:
        rep.finding("SVG_VIEWBOX", "error", "SVG has no usable viewBox or width/height", target, None, "viewBox or positive width/height")
    else: rep.run("svg_viewbox")
    parent: dict[ET.Element, ET.Element] = {}
    for p in elems:
        for c in p: parent[c] = p
    _svg_handoff_checks(root, elems, parent, styles, rep, profile)
    def hidden_or_defs(e: ET.Element) -> bool:
        q = e
        while q is not None:
            if q.tag.split("}")[-1] == "defs": return True
            st = css_style(q, styles)
            if st.get("display", "").strip().lower() == "none" or st.get("visibility", "").strip().lower() == "hidden": return True
            q = parent.get(q)
        return False

    def ancestors_transform(e):
        chain=[]; q=e
        while q is not None: chain.append(q); q=parent.get(q)
        m=(1,0,0,1,0,0)
        for n in reversed(chain):
            t=matrix_for_transform(n.attrib.get("transform")); a,b,c,d,x,y=t; aa,bb,cc,dd,ee,ff=m
            m=(aa*a+cc*b, bb*a+dd*b, aa*c+cc*d, bb*c+dd*d, aa*x+cc*y+ee, bb*x+dd*y+ff)
        return m

    rects = []
    root_bg = (1,1,1,1)
    def svg_length(raw: Any, axis: int = 2) -> float:
        if isinstance(raw, str) and raw.strip().endswith("%") and view[axis] > 0:
            return parse_num(raw) * view[axis] / 100.0
        return parse_num(raw)
    for e in elems:
        if e.tag.split("}")[-1] != "rect" or hidden_or_defs(e): continue
        st = resolved_svg_style(e, parent, styles)
        c = parse_color(st.get("fill"))
        if not c or c[3] <= 0: continue
        x, y = svg_length(e.attrib.get("x"), 2), svg_length(e.attrib.get("y"), 3)
        w, h = svg_length(e.attrib.get("width"), 2), svg_length(e.attrib.get("height"), 3)
        rb = transformed_bbox(ancestors_transform(e), x, y, w, h)
        rects.append((e, rb, c))
        covers = (str(e.attrib.get("width", "")).strip() == "100%" and str(e.attrib.get("height", "")).strip() == "100%")
        if view[2] > 0 and view[3] > 0:
            covers = covers or ((rb[2]-rb[0])*(rb[3]-rb[1]) >= .9 * view[2] * view[3])
        if covers:
            root_bg = composite(c, root_bg)
    clip_rects = {}
    for ce in elems:
        if ce.tag.split("}")[-1] == "clipPath":
            ident = ce.attrib.get("id")
            for child in ce:
                if child.tag.split("}")[-1] == "rect" and ident:
                    clip_rects[ident] = (parse_num(child.attrib.get("x")), parse_num(child.attrib.get("y")), parse_num(child.attrib.get("width")), parse_num(child.attrib.get("height")))
    boxes = []
    texts = [e for e in elems if e.tag.split("}")[-1] == "text" and not hidden_or_defs(e)]
    for idx, e in enumerate(texts):
        st = resolved_svg_style(e, parent, styles); txt = "".join(e.itertext()).strip(); size = parse_num(st.get("font-size"), 16)
        if st.get("font-size", "").endswith("pt"): size *= 1.3333
        x = parse_num(e.attrib.get("x"), 0); y = parse_num(e.attrib.get("y"), 0)
        # A deterministic text metric is used as fallback where browser getBBox is unavailable.
        width = max(size * .6 * len(txt), size * .1); height = size
        anchor = st.get("text-anchor", e.attrib.get("text-anchor", "start")).strip().lower()
        if anchor == "middle": x -= width / 2
        elif anchor == "end": x -= width
        bx = transformed_bbox(ancestors_transform(e), x, y-size*.8, width, height)
        boxes.append((e,bx,txt,st,size,idx))
        if not txt: rep.finding("SVG_EMPTY_TEXT", "warning", "Text element is empty", f"text[{idx}]")
        if size < PROFILE_FONT[profile][0]: rep.finding("MIN_FONT_SIZE", "error", f"Font size {size:.2f}px is below profile minimum", f"text[{idx}]", size, PROFILE_FONT[profile][0])
        elif size < PROFILE_FONT[profile][1]: rep.finding("MIN_FONT_SIZE", "warning", f"Font size {size:.2f}px is below profile recommendation", f"text[{idx}]", size, PROFILE_FONT[profile][1])
        local_bg = root_bg
        for _rect, rb, rc in rects:
            cx, cy = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
            if rb[0] <= cx <= rb[2] and rb[1] <= cy <= rb[3]: local_bg = composite(rc, root_bg)
        fg = parse_color(st.get("fill") or st.get("color") or "#000") or (0,0,0,1)
        ratio = contrast_ratio(composite(fg, local_bg), local_bg)
        rep.metric("min_contrast_ratio", min(rep.data["metrics"].get("min_contrast_ratio", ratio), ratio))
        large = size >= 24 or (size >= 18.66 and str(st.get("font-weight", "")).lower() in {"bold", "700", "800", "900"})
        threshold = 3.0 if large else 4.5
        if ratio < threshold: rep.finding("WCAG_CONTRAST", "error", f"Text contrast ratio {ratio:.2f}:1 is below {threshold:.1f}:1", f"text[{idx}]", ratio, threshold)
        if view[2] > 0 and (bx[0] < view[0] or bx[1] < view[1] or bx[2] > view[0]+view[2] or bx[3] > view[1]+view[3]):
            rep.finding("SVG_TRUNCATION", "error", "Text bounding box extends outside SVG viewBox", f"text[{idx}]", list(map(round,bx)), list(map(round,view)))
        cp = st.get("clip-path", e.attrib.get("clip-path", ""))
        cm = re.search(r"url\(#([^)]+)\)", cp)
        if cm and cm.group(1) in clip_rects:
            cx, cy, cw, ch = clip_rects[cm.group(1)]; clip_box=(cx,cy,cx+cw,cy+ch)
            if bx[0] < clip_box[0] or bx[1] < clip_box[1] or bx[2] > clip_box[2] or bx[3] > clip_box[3]:
                rep.finding("SVG_TRUNCATION", "error", "Text bounding box extends outside parent clipPath", f"text[{idx}]", list(map(round,bx)), list(map(round,clip_box)))
    rep.run("svg_text_truncation"); rep.run("svg_wcag_contrast"); rep.run("svg_min_font_size")
    rep.metric("text_count", len(texts))
    overlaps=0
    for i,j in combinations(range(len(boxes)),2):
        a,b=boxes[i][1],boxes[j][1]; iw=max(0,min(a[2],b[2])-max(a[0],b[0])); ih=max(0,min(a[3],b[3])-max(a[1],b[1]))
        if iw>2 and ih>2:
            overlaps += 1; area=iw*ih; union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-area
            rep.finding("SVG_TEXT_OVERLAP", "error", f"Text labels overlap by {area:.2f}px² (IoU {area/union:.3f})", f"text[{boxes[i][5]}]↔text[{boxes[j][5]}]", area, 0)
    rep.metric("overlap_count", overlaps); rep.run("svg_label_overlap")
    colors=[]
    for e in elems:
        tag=e.tag.split("}")[-1]
        if hidden_or_defs(e): continue
        st=resolved_svg_style(e,parent,styles)
        c=parse_color(st.get("fill")) or parse_color(st.get("stroke"))
        if tag in {"path","rect","circle","line","polyline","polygon"} and c and c[3]>.5 and not is_neutral(c[:3]) and contrast_ratio(c, root_bg)>1.15: colors.append(composite(c,root_bg)[:3])
    colors=list(dict.fromkeys(tuple(round(x,5) for x in c) for c in colors)); normal, mins=color_pairs([tuple(x) for x in colors]); rep.metric("palette_color_count",len(colors))
    if mins:
        rep.metric("min_cvd_delta_e00", min(x[1] for x in mins))
        for kind,val,i,j in mins:
            if val < 6: rep.finding("CVD_DISTINGUISHABILITY", "error", f"{kind} palette separation ΔE00 {val:.2f} is below 6", f"palette[{i}]↔palette[{j}]", val, 6.0)
            elif val < 10: rep.finding("CVD_DISTINGUISHABILITY", "warning", f"{kind} palette separation ΔE00 {val:.2f} is below 10", f"palette[{i}]↔palette[{j}]", val, 10.0)
    rep.run("svg_colorblind_distinguishability")
    if not texts and sum(1 for e in elems if e.tag.split("}")[-1]=="path") >= 5: rep.finding("SVG_OUTLINED_TEXT", "warning", "SVG has paths but no editable text elements", "svg")
    return rep.finish()

# ---- Minimal Chrome DevTools Protocol client ---------------------------------
def _ws_frame(payload: bytes, opcode: int = 1) -> bytes:
    first = 0x80 | opcode; n = len(payload)
    if n < 126: head = bytes([first, 0x80 | n])
    elif n < 65536: head = bytes([first, 0x80 | 126]) + struct.pack("!H", n)
    else: head = bytes([first, 0x80 | 127]) + struct.pack("!Q", n)
    mask = os.urandom(4); body = bytes(payload[i] ^ mask[i % 4] for i in range(n))
    return head + mask + body


def _ws_read(sock: socket.socket) -> tuple[int, bytes]:
    def recv_exact(n: int) -> bytes:
        data = b""
        while len(data) < n:
            chunk = sock.recv(n - len(data))
            if not chunk: raise EOFError("WebSocket closed")
            data += chunk
        return data
    def read_frame():
        h = recv_exact(2); n = h[1] & 127
        if n == 126: n = struct.unpack("!H", recv_exact(2))[0]
        elif n == 127: n = struct.unpack("!Q", recv_exact(8))[0]
        mask = recv_exact(4) if h[1] & 128 else None
        data = recv_exact(n)
        if mask: data = bytes(data[i] ^ mask[i % 4] for i in range(n))
        return bool(h[0] & 0x80), h[0] & 15, data
    fin, opcode, data = read_frame()
    if not fin and opcode in (1, 2):
        fragments = [data]
        while True:
            fin2, op2, part = read_frame(); fragments.append(part)
            if op2 not in (0, opcode): raise RuntimeError("invalid WebSocket continuation frame")
            if fin2: break
        data = b"".join(fragments)
    return opcode, data


class CDP:
    def __init__(self, ws_url: str):
        from urllib.parse import urlsplit
        u = urlsplit(ws_url); self.sock = socket.create_connection((u.hostname, u.port), timeout=5)
        key = base64.b64encode(os.urandom(16)).decode()
        req = f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        self.sock.sendall(req.encode()); response=b""
        while b"\r\n\r\n" not in response: response += self.sock.recv(4096)
        self.ident=0
    def call(self, method: str, params: dict | None = None, timeout: float = 10):
        self.ident += 1; ident=self.ident
        self.sock.sendall(_ws_frame(json.dumps({"id":ident,"method":method,"params":params or {}}).encode()))
        self.sock.settimeout(timeout)
        while True:
            op, data = _ws_read(self.sock)
            if op == 8: raise EOFError("WebSocket close")
            if op != 1: continue
            msg=json.loads(data.decode())
            if msg.get("id") == ident:
                if "error" in msg: raise RuntimeError(msg["error"])
                return msg.get("result", {})
    def close(self):
        try: self.sock.close()
        except Exception: pass


def chrome_path() -> str | None:
    for p in (os.environ.get("CHROME_PATH"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("google-chrome"), shutil.which("chrome"), shutil.which("chromium"), shutil.which("chromium-browser")):
        if p and os.path.isfile(p) and os.access(p, os.X_OK): return p
    return None


HTML_JS = r'''(() => {
  const profile = %PROFILE%;
  const visible = e => { const s=getComputedStyle(e), r=e.getBoundingClientRect(); return s.display!=='none' && s.visibility!=='hidden' && parseFloat(s.opacity||1)>0 && r.width>0 && r.height>0; };
  const directText = e => Array.from(e.childNodes).some(n=>n.nodeType===3 && n.textContent.trim());
  const selector = e => { let a=[]; while(e && e.nodeType===1 && a.length<5){ let n=e.tagName.toLowerCase(); if(e.id)n+='#'+e.id; else if(e.className && typeof e.className==='string')n+='.'+e.className.trim().split(/\s+/).slice(0,2).join('.'); a.unshift(n); e=e.parentElement; } return a.join(' > '); };
  const rgba = s => { const m=s.match(/rgba?\(([^)]+)\)/i); if(!m)return null; const p=m[1].split(/[,/\s]+/).filter(Boolean).map(Number); return [p[0]/255,p[1]/255,p[2]/255,p.length>3?p[3]:1]; };
  const ancestorsBg = e => { const chain=[]; for(let q=e;q;q=q.parentElement) chain.push(q); chain.reverse(); let c=[1,1,1,1]; for(const q of chain){ const col=rgba(getComputedStyle(q).backgroundColor); if(col && col[3]>0){ const x=col[3]+c[3]*(1-col[3]); c=[(col[0]*col[3]+c[0]*c[3]*(1-col[3]))/x,(col[1]*col[3]+c[1]*c[3]*(1-col[3]))/x,(col[2]*col[3]+c[2]*c[3]*(1-col[3]))/x,x]; } } return c; };
  const els=[], nodes=[]; document.querySelectorAll('body *').forEach(e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect(); const srOnly=(r.width<=1&&r.height<=1&&(s.overflow==='hidden'||s.overflowX==='hidden'||s.clipPath!=='none'||s.clip!=='auto')); if(visible(e)&&!srOnly&&(directText(e)||e.tagName.toLowerCase()==='text')){const bg=ancestorsBg(e); els.push({selector:selector(e),text:(e.innerText||e.textContent||'').trim().slice(0,100),x:r.x,y:r.y,w:r.width,h:r.height,font:parseFloat(s.fontSize),weight:s.fontWeight,color:s.color,bg,overflowX:s.overflowX,overflowY:s.overflowY,ellipsis:s.textOverflow==='ellipsis',scrollW:e.scrollWidth,clientW:e.clientWidth,scrollH:e.scrollHeight,clientH:e.clientHeight,tag:e.tagName.toLowerCase()}); nodes.push(e); }});
  const pairs=[]; for(let i=0;i<els.length;i++)for(let j=i+1;j<els.length;j++){if(nodes[i].contains(nodes[j])||nodes[j].contains(nodes[i]))continue; const ra=Array.from(nodes[i].getClientRects()), rb=Array.from(nodes[j].getClientRects()); let mx=0,my=0; for(const p of ra)for(const q of rb){const x=Math.max(0,Math.min(p.right,q.right)-Math.max(p.left,q.left)), y=Math.max(0,Math.min(p.bottom,q.bottom)-Math.max(p.top,q.top)); if(x*y>mx*my){mx=x;my=y;}} if(mx>2&&my>2)pairs.push([i,j,mx,my]);}
  const svgOutside=[]; document.querySelectorAll('svg text').forEach(e=>{if(!visible(e))return;const r=e.getBoundingClientRect(),s=e.ownerSVGElement.getBoundingClientRect();if(r.left<s.left-1||r.right>s.right+1||r.top<s.top-1||r.bottom>s.bottom+1)svgOutside.push(selector(e));});
  const palette=[]; document.querySelectorAll('[data-vqa-palette]').forEach(e=>{const p=e.getAttribute('data-vqa-palette'); if(p)p.split(/[ ,]+/).forEach(x=>palette.push(x));}); document.querySelectorAll('svg [fill],svg [stroke]').forEach(e=>{['fill','stroke'].forEach(k=>{const v=e.getAttribute(k);if(v&&v!=='none')palette.push(v);});});
  return {overflow:document.documentElement.scrollWidth>innerWidth+2,els,pairs,svgOutside,palette};
})()'''


def _html_engine(path: Path, profile: str, screenshot: str | None, viewport: tuple[int,int]) -> dict:
    rep=Report(str(path), "html", profile); cp=chrome_path()
    if not cp:
        rep.skip("html_browser_checks", "Chrome executable not found")
        return rep.finish()
    tmp=tempfile.mkdtemp(prefix="visual-qa-chrome-"); proc=None; cdp=None
    try:
        # Reserve an unused TCP port deterministically for this invocation.
        s=socket.socket(); s.bind(("127.0.0.1",0)); port=s.getsockname()[1]; s.close()
        proc=subprocess.Popen([cp,"--headless=new",f"--remote-debugging-port={port}",f"--user-data-dir={tmp}","--no-first-run","--no-default-browser-check","--disable-gpu","--no-sandbox","--disable-dev-shm-usage","--disable-extensions","--disable-background-networking"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        version=None
        page_url=None
        startup_deadline=time.time()+20.0
        while time.time()<startup_deadline:
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version",timeout=.5) as f: version=json.load(f)
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list",timeout=.5) as f:
                    pages=json.load(f)
                page_url=next((x.get("webSocketDebuggerUrl") for x in pages if x.get("type")=="page"), None)
                if page_url: break
            except Exception: time.sleep(.1)
        if not version or not page_url: raise RuntimeError("Chrome DevTools page endpoint did not start")
        target_uri=path.resolve().as_uri()
        cdp=CDP(page_url); cdp.call("Page.enable"); cdp.call("Runtime.enable"); cdp.call("Emulation.setDeviceMetricsOverride",{"width":viewport[0],"height":viewport[1],"deviceScaleFactor":1,"mobile":False})
        cdp.call("Page.navigate",{"url":target_uri})
        deadline=time.time()+10.0
        result=None
        while time.time()<deadline:
            try:
                result=cdp.call("Runtime.evaluate",{"expression":"location.href + '|' + document.readyState + '|' + (document.fonts ? document.fonts.status : 'loaded')","returnByValue":True})["result"]["value"]
                if isinstance(result, str) and not result.startswith("about:blank|") and "|complete|loaded" in result: break
            except Exception: pass
            time.sleep(.1)
        expr=HTML_JS.replace("%PROFILE%",json.dumps(profile)); out=cdp.call("Runtime.evaluate",{"expression":expr,"returnByValue":True,"awaitPromise":True})
        raw=out.get("result",{}).get("value")
        if not isinstance(raw,dict): raise RuntimeError(f"DOM inspection failed: {out}")
        rep.run("html_dom_geometry"); rep.metric("horizontal_overflow",bool(raw.get("overflow")))
        if raw.get("overflow"): rep.finding("HTML_TRUNCATION","error","Page has horizontal overflow","document.documentElement",True,False)
        for i,e in enumerate(raw.get("els",[])):
            if e.get("overflowX") in ("hidden","clip") or e.get("overflowY") in ("hidden","clip") or e.get("ellipsis"):
                if e.get("scrollW",0)>e.get("clientW",0)+2 or e.get("scrollH",0)>e.get("clientH",0)+2: rep.finding("HTML_TRUNCATION","error","Visible text is clipped by an overflowing element",e.get("selector",""),[e.get("scrollW"),e.get("scrollH")],[e.get("clientW"),e.get("clientH")])
            font=float(e.get("font") or 0); lo, warn=PROFILE_FONT[profile]
            if font<lo: rep.finding("MIN_FONT_SIZE","error",f"Font size {font:.2f}px is below profile minimum",e.get("selector",""),font,lo)
            elif font<warn: rep.finding("MIN_FONT_SIZE","warning",f"Font size {font:.2f}px is below profile recommendation",e.get("selector",""),font,warn)
            fg=parse_color(e.get("color")) or (0,0,0,1); bg=tuple(e.get("bg") or (1,1,1,1)); ratio=contrast_ratio(composite(fg,bg),bg); rep.metric("min_contrast_ratio",min(rep.data["metrics"].get("min_contrast_ratio",ratio),ratio))
            large=font>=24 or (font>=18.66 and str(e.get("weight")) in {"bold","700","800","900"}); threshold=3 if large else 4.5
            if ratio<threshold: rep.finding("WCAG_CONTRAST","error",f"Text contrast ratio {ratio:.2f}:1 is below {threshold:.1f}:1",e.get("selector",""),ratio,threshold)
        for i,j,x,y in raw.get("pairs",[]): rep.finding("HTML_TEXT_OVERLAP","error",f"Text boxes overlap by {x*y:.2f}px²",f"{raw['els'][i].get('selector','')}↔{raw['els'][j].get('selector','')}",x*y,0)
        rep.metric("overlap_count",len(raw.get("pairs",[]))); rep.run("html_text_overlap")
        for loc in raw.get("svgOutside",[]): rep.finding("HTML_TRUNCATION","error","SVG text extends outside its SVG box",loc)
        cols=[]
        for c in raw.get("palette",[]):
            p=parse_color(c)
            if p and p[3]>.5 and not is_neutral(p[:3]): cols.append(tuple(round(x,5) for x in composite(p)[:3]))
        cols=list(dict.fromkeys(cols)); _,mins=color_pairs(cols); rep.metric("palette_color_count",len(cols))
        if mins:
            rep.metric("min_cvd_delta_e00",min(x[1] for x in mins))
            for kind,val,i,j in mins:
                if val<6: rep.finding("CVD_DISTINGUISHABILITY","error",f"{kind} palette separation ΔE00 {val:.2f} is below 6",f"palette[{i}]↔palette[{j}]",val,6)
                elif val<10: rep.finding("CVD_DISTINGUISHABILITY","warning",f"{kind} palette separation ΔE00 {val:.2f} is below 10",f"palette[{i}]↔palette[{j}]",val,10)
        rep.run("html_wcag_contrast"); rep.run("html_min_font_size"); rep.run("html_colorblind_distinguishability")
        if screenshot:
            is_dir = os.path.isdir(screenshot) or screenshot.endswith(os.sep)
            if is_dir:
                os.makedirs(screenshot, exist_ok=True)
                outpng=os.path.join(screenshot,path.stem+".png")
            else: outpng=screenshot
            os.makedirs(os.path.dirname(os.path.abspath(outpng)),exist_ok=True)
            shot=cdp.call("Page.captureScreenshot",{"format":"png","captureBeyondViewport":True}); Path(outpng).write_bytes(base64.b64decode(shot["data"])); rep.metric("screenshot",outpng)
    except Exception as exc:
        rep.skip("html_browser_checks", f"Chrome execution failed: {exc}")
    finally:
        if cdp: cdp.close()
        if proc:
            proc.terminate()
            try: proc.wait(timeout=3)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        shutil.rmtree(tmp,ignore_errors=True)
    return rep.finish()

# ---- Raster checker -----------------------------------------------------------
def _nearest_color(arr: Any, color: tuple[float,float,float]) -> Any:
    return np.sqrt(((arr.astype(float)/255 - np.array(color)) ** 2).sum(axis=2))


def _raster_engine(path: Path, profile: str) -> dict:
    rep=Report(str(path),"png",profile)
    if Image is None or np is None:
        rep.skip("raster_checks","Pillow/numpy unavailable"); return rep.finish()
    try: im=Image.open(path); rgb=np.asarray(im.convert("RGB")); w,h=im.size
    except Exception as exc: rep.finding("PNG_PARSE","error",f"Unable to read raster: {exc}",str(path)); return rep.finish()
    rep.metric("width_px",w); rep.metric("height_px",h); rep.run("png_raster_read")
    corners=np.concatenate([rgb[:min(8,h),:min(8,w)].reshape(-1,3),rgb[:min(8,h),max(0,w-8):].reshape(-1,3),rgb[max(0,h-8):,:min(8,w)].reshape(-1,3),rgb[max(0,h-8):,max(0,w-8):].reshape(-1,3)])
    bg=tuple(np.median(corners,axis=0)/255); border=np.concatenate([rgb[:2,:,:].reshape(-1,3),rgb[-2:,:,:].reshape(-1,3),rgb[:,:2,:].reshape(-1,3),rgb[:,-2:,:].reshape(-1,3)])
    dist=np.sqrt(((border.astype(float)/255-np.array(bg))**2).sum(axis=1)); changed=float((dist>.18).mean()); rep.metric("border_collision_fraction",changed)
    # A small localized collision at an otherwise uniform border is a clipping signal.
    if changed>.005 and changed<.65: rep.finding("PNG_EDGE_CLIPPING","error","High-contrast pixels touch the outer image border", "image border",changed,.005)
    rep.run("png_edge_clipping")
    gray=np.dot(rgb[...,:3],[.2126,.7152,.0722]); gx=np.abs(np.diff(gray,axis=1,prepend=gray[:,:1])); gy=np.abs(np.diff(gray,axis=0,prepend=gray[:1,:])); edge=(gx+gy)>18
    # Estimate local background by a 5x5 box without requiring scipy.
    low=0
    for y,x in zip(*np.where(edge)):
        y0,y1=max(0,y-3),min(h,y+4); x0,x1=max(0,x-3),min(w,x+4); patch=rgb[y0:y1,x0:x1].reshape(-1,3); p=rgb[y,x]/255
        local=np.median(patch,axis=0)/255
        if contrast_ratio(tuple(p)+(1,),tuple(local)+(1,))<3: low+=1
    rep.metric("low_contrast_edge_pixels",low)
    if low: rep.finding("PNG_LOW_CONTRAST","warning","Detected stroke-like pixels with local contrast below 3:1","image",low,0)
    rep.run("png_low_contrast")
    dpi=im.info.get("dpi"); min_px={"journal":1000,"web":600,"ppt":1280,"general":600}[profile]; rep.metric("dpi",list(dpi) if dpi else None)
    dpi_ok=bool(dpi and min(dpi)>=299.5); px_ok=w>=min_px
    if not dpi_ok and not px_ok: rep.finding("PNG_RESOLUTION","error",f"Raster is {w}x{h} without >=300 DPI metadata or profile width >= {min_px}px","image",w,min_px)
    rep.run("png_resolution")
    # Deterministic saturated histogram, excluding near-neutral and the corner background.
    flat=rgb.reshape(-1,3); q=(flat//16)*16+8; count=Counter(map(tuple,q.tolist())); cols=[]
    for c,n in count.most_common(32):
        c=np.array(c)/255
        if n<max(3,len(flat)//10000) or is_neutral(c,.08) or np.linalg.norm(c-np.array(bg))<.12: continue
        cols.append(tuple(c))
    cols=list(dict.fromkeys(cols[:8])); _,mins=color_pairs(cols); rep.metric("palette_color_count",len(cols))
    if mins:
        rep.metric("min_cvd_delta_e00",min(x[1] for x in mins))
        for kind,val,i,j in mins:
            if val<8: rep.finding("PNG_CVD_DISTINGUISHABILITY","warning",f"{kind} saturated colours collapse ΔE00 {val:.2f}",f"palette[{i}]↔palette[{j}]",val,8)
    rep.run("png_colorblind_distinguishability")
    return rep.finish()


# ---- W3C design tokens checker -----------------------------------------------
def _token_color(v: Any) -> tuple[float,float,float,float] | None:
    if isinstance(v,str): return parse_color(v)
    if isinstance(v,dict):
        explicit_alpha = None
        if "alpha" in v:
            try: explicit_alpha = clamp(float(v["alpha"]))
            except (TypeError, ValueError): explicit_alpha = None
        if v.get("hex"):
            parsed = parse_color(v["hex"])
            if parsed and explicit_alpha is not None: return parsed[:3] + (explicit_alpha,)
            return parsed
        comps=v.get("components")
        if isinstance(comps,list) and len(comps)>=3 and v.get("colorSpace","").lower() in {"srgb","rgb"}:
            try: vals=[float(x) for x in comps[:3]]
            except (TypeError, ValueError): return None
            vals=[x/100 if x>1 else x for x in vals]
            alpha = explicit_alpha if explicit_alpha is not None else (float(comps[3]) if len(comps)>3 else 1)
            return tuple(vals)+(alpha,)
    return None


def _tokens_engine(path: Path, profile: str) -> dict:
    rep=Report(str(path),"tokens_json",profile)
    try: data=json.loads(path.read_text())
    except Exception as exc: rep.finding("TOKENS_PARSE","error",f"Unable to parse JSON: {exc}",str(path)); return rep.finish()
    tokens={}
    def walk(obj: Any, parts: list[str]):
        if isinstance(obj,dict):
            if "$value" in obj: tokens[".".join(parts)]=obj["$value"]
            for k,v in obj.items():
                if not k.startswith("$"): walk(v,parts+[k])
    walk(data,[])
    def resolve(v, seen=()):
        if isinstance(v,str):
            m=re.fullmatch(r"\{([^}]+)\}",v.strip())
            if m and m.group(1) not in seen and m.group(1) in tokens:return resolve(tokens[m.group(1)],seen+(m.group(1),))
        return v
    colors={k:_token_color(resolve(v)) for k,v in tokens.items()}; colors={k:v for k,v in colors.items() if v}
    for key,v in colors.items():
        lk=key.lower()
        if any(x in lk for x in ("categorical","series","okabe","tol")): pass
    groups_by_parent: dict[str, list[tuple[str, tuple[float,float,float,float]]]] = {}
    for key, value in colors.items():
        parts = key.split("."); lower = [p.lower() for p in parts]
        if any(x in lower for x in ("sequential", "diverging", "baddata", "grey", "gray")): continue
        marker = next((i for i, p in enumerate(lower) if p in {"categorical", "series"}), None)
        if marker is None: continue
        parent_group = ".".join(parts[:-1])
        if parent_group: groups_by_parent.setdefault(parent_group, []).append((key, value))
    groups = [g for g in groups_by_parent.values() if len(g) >= 2]
    for group in groups:
        cols=[x[1][:3] for x in group]; _,mins=color_pairs(cols); rep.metric("palette_color_count",len(cols))
        if mins:
            rep.metric("min_cvd_delta_e00",min(x[1] for x in mins))
            for kind,val,i,j in mins:
                if val<6: rep.finding("TOKENS_CVD_DISTINGUISHABILITY","error",f"{kind} categorical palette separation ΔE00 {val:.2f} is below 6",f"{group[i][0]}↔{group[j][0]}",val,6)
                elif val<10: rep.finding("TOKENS_CVD_DISTINGUISHABILITY","warning",f"{kind} categorical palette separation ΔE00 {val:.2f} is below 10",f"{group[i][0]}↔{group[j][0]}",val,10)
    if groups: rep.run("tokens_colorblind_distinguishability")
    # Semantic foreground/background pairings stay within their intended mode.
    pairs: list[tuple[str, str]] = []
    for fk in colors:
        fl = fk.lower()
        if fl.endswith((".ondark", "ondark")):
            pairs.extend((fk, bk) for bk in colors if re.search(r"(?:darkcanvas|darkpanel)$", bk, re.I))
        elif fl.endswith((".onbrand", "onbrand")):
            pairs.extend((fk, bk) for bk in colors if re.search(r"color\.brand\.(?:primary|primaryhover|secondary)$", bk, re.I))
        elif fl in {"text.primary", "text.secondary", "text.muted"} or fl.endswith((".text.primary", ".text.secondary", ".text.muted")):
            pairs.extend((fk, bk) for bk in colors if re.search(r"(?:surface\.(?:canvas|subtle|panel)|background\.)", bk, re.I))
        m = re.search(r"(?:^|\.)status\.([^.]+)$", fk, re.I)
        if m:
            name = m.group(1); pairs.extend((fk, bk) for bk in colors if bk.lower() in {"surface.canvas", f"status.{name}bg"})
    for fk, bk in dict.fromkeys(pairs):
        fv, bv = colors[fk], colors[bk]
        ratio=contrast_ratio(composite(fv,bv),bv); rep.metric("min_contrast_ratio",min(rep.data["metrics"].get("min_contrast_ratio",ratio),ratio))
        if ratio<4.5: rep.finding("TOKENS_WCAG_CONTRAST","error",f"Token contrast ratio {ratio:.2f}:1 is below 4.5:1",f"{fk}↔{bk}",ratio,4.5)
    rep.run("tokens_wcag_contrast")
    font_vals=[]
    for k,v in tokens.items():
        if re.search(r"(?:font.?size|typography.*size)",k,re.I):
            rv = resolve(v)
            if isinstance(rv, dict):
                n = parse_num(rv.get("value")); unit = str(rv.get("unit", "")).strip().lower()
            else:
                n = parse_num(rv); unit = re.sub(r"^[\s0-9.+-]+", "", str(rv).strip()).lower()
            if unit == "rem": n *= 16.0
            elif unit == "pt": n *= 4 / 3
            font_vals.append(n)
            lo,warn=PROFILE_FONT[profile]
            if n<lo: rep.finding("MIN_FONT_SIZE","error",f"Token font size {n:.2f}px is below profile minimum",k,n,lo)
            elif n<warn: rep.finding("MIN_FONT_SIZE","warning",f"Token font size {n:.2f}px is below profile recommendation",k,n,warn)
    if font_vals: rep.metric("min_font_size_px",min(font_vals))
    rep.run("tokens_min_font_size")
    return rep.finish()


# ---- glTF 2.0 Binary handoff checker -----------------------------------------
def _glb_engine(path: Path, profile: str) -> dict:
    rep = Report(str(path), "glb", profile)
    try:
        payload = path.read_bytes()
    except OSError as exc:
        rep.finding("GLB_VALID_CONTAINER", "error", f"Unable to read GLB: {exc}", str(path))
        return rep.finish()
    size = len(payload)
    rep.metric("file_size_bytes", size)
    rep.metric("file_size_mb", round(size / (1024 * 1024), 4))
    rep.run("glb_container")
    doc: dict[str, Any] | None = None
    container_error = None
    if len(payload) < 20:
        container_error = "GLB is shorter than the 12-byte header and JSON chunk header"
    elif payload[:4] != b"glTF":
        container_error = "GLB magic must be b'glTF'"
    else:
        magic, version, declared_length = struct.unpack_from("<4sII", payload, 0)
        if version != 2:
            container_error = f"Unsupported glTF binary version {version}, expected 2"
        elif declared_length != size:
            container_error = f"GLB length field {declared_length} does not match file size {size}"
        else:
            chunk_len, chunk_type = struct.unpack_from("<II", payload, 12)
            if chunk_type != 0x4E4F534A:
                container_error = "First GLB chunk must be JSON (type 0x4E4F534A)"
            elif 20 + chunk_len > size:
                container_error = "GLB JSON chunk extends beyond the file"
            else:
                raw_json = payload[20:20 + chunk_len].rstrip(b"\x00 \t\r\n")
                try:
                    parsed = json.loads(raw_json.decode("utf-8"))
                    if not isinstance(parsed, dict):
                        container_error = "GLB JSON chunk must contain an object"
                    elif not isinstance(parsed.get("asset"), dict) or not str(parsed["asset"].get("version", "")).startswith("2."):
                        container_error = "GLB asset.version must start with '2.'"
                    else:
                        doc = parsed
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    container_error = f"Invalid GLB JSON chunk: {exc}"
    if container_error:
        rep.finding("GLB_VALID_CONTAINER", "error", container_error, str(path))
        return rep.finish()

    rep.metric("file_size_limit_mb", 5.0)
    if size > 5 * 1024 * 1024:
        rep.finding("GLB_FILE_SIZE_LIMIT", "warning", "GLB exceeds the 5 MB Git repository boundary",
                    str(path), round(size / (1024 * 1024), 4), 5.0)
    def glb_array(key: str) -> list[Any]:
        value = doc.get(key, []) if isinstance(doc, dict) else []
        if value is None or not isinstance(value, list):
            rep.finding("GLB_VALID_CONTAINER", "error", f"GLB field '{key}' must be an array",
                        key, type(value).__name__, "array")
            return []
        return value
    nodes = glb_array("nodes")
    materials = glb_array("materials")
    meshes = glb_array("meshes")
    scenes = glb_array("scenes")
    cameras = glb_array("cameras")
    textures = glb_array("textures")
    rep.metric("mesh_count", len(meshes)); rep.metric("node_count", len(nodes))
    rep.metric("material_count", len(materials)); rep.metric("camera_count", len(cameras))
    rep.metric("texture_count", len(textures))
    rep.run("glb_transforms")
    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            continue
        scale = node.get("scale", [1.0, 1.0, 1.0])
        if isinstance(scale, list) and len(scale) >= 3:
            try:
                values = [float(x) for x in scale[:3]]
            except (TypeError, ValueError):
                values = [1.0, 1.0, 1.0]
            if any(abs(x - 1.0) > 1e-3 for x in values):
                rep.finding("GLB_UNAPPLIED_TRANSFORM", "warning",
                            "Node has a non-unit scale. Apply transforms before handoff",
                            f"nodes[{index}].scale", values, [1.0, 1.0, 1.0])
        rotation = node.get("rotation")
        if isinstance(rotation, list) and len(rotation) >= 4:
            try:
                qx, qy, qz, qw = (float(x) for x in rotation[:4])
            except (TypeError, ValueError):
                qx = qy = qz = 0.0; qw = 1.0
            if abs(qx) > 1e-3 or abs(qy) > 1e-3 or abs(qz) > 1e-3 or abs(abs(qw) - 1.0) > 1e-3:
                rep.finding("GLB_UNAPPLIED_TRANSFORM", "warning",
                            "Node has a non-identity rotation. Apply transforms before handoff",
                            f"nodes[{index}].rotation", [qx, qy, qz, qw], [0.0, 0.0, 0.0, 1.0])
        matrix = node.get("matrix")
        if isinstance(matrix, list) and len(matrix) >= 16:
            try:
                values = [float(x) for x in matrix[:16]]
            except (TypeError, ValueError):
                values = []
            if values:
                upper = [values[row + col * 4] for row in range(3) for col in range(3)]
                identity = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
                if any(abs(actual - expected) > 1e-3 for actual, expected in zip(upper, identity)):
                    rep.finding("GLB_UNAPPLIED_TRANSFORM", "warning",
                                "Node matrix contains non-identity scale or rotation. Apply transforms before handoff",
                                f"nodes[{index}].matrix", upper, identity)
    rep.run("glb_pbr_materials")
    for index, material in enumerate(materials):
        if not isinstance(material, dict):
            continue
        pbr = material.get("pbrMetallicRoughness", {})
        if not isinstance(pbr, dict):
            continue
        if "baseColorTexture" not in pbr:
            factor = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
            if isinstance(factor, list) and len(factor) >= 3:
                try: rgb = [float(x) for x in factor[:3]]
                except (TypeError, ValueError): rgb = [1.0, 1.0, 1.0]
                srgb = [12.92 * max(0.0, x) if x <= 0.0031308 else 1.055 * max(0.0, x) ** (1 / 2.4) - 0.055 for x in rgb]
                if min(srgb) < 0.08:
                    rep.finding("GLB_MATERIAL_PHYSICAL_BOUNDS", "warning",
                                "Material base color is below the #141414 floor without a texture",
                                f"materials[{index}].pbrMetallicRoughness.baseColorFactor", srgb, 0.08)
        if "metallicRoughnessTexture" not in pbr:
            try: roughness = float(pbr.get("roughnessFactor", 1.0))
            except (TypeError, ValueError): roughness = 1.0
            if roughness < 0.08:
                rep.finding("GLB_MATERIAL_PHYSICAL_BOUNDS", "warning",
                            "Material roughness is below the anti-glare floor without a texture",
                            f"materials[{index}].pbrMetallicRoughness.roughnessFactor", roughness, 0.08)
    rep.run("glb_scene_structure")
    if not meshes:
        rep.finding("GLB_SCENE_STRUCTURE", "warning", "GLB contains zero meshes", "meshes", 0, "> 0")
    if not scenes:
        rep.finding("GLB_SCENE_STRUCTURE", "warning", "GLB contains zero scenes", "scenes", 0, "> 0")
    return rep.finish()


def detect_target(path: Path) -> str:
    ext=path.suffix.lower()
    if ext==".svg": return "svg"
    if ext in {".html",".htm"}: return "html"
    if ext in {".png",".jpg",".jpeg"}: return "png"
    if ext==".json": return "tokens_json"
    if ext==".glb": return "glb"
    raise ValueError(f"unsupported target extension: {ext or '(none)'}")


def run_check(path: Path, profile: str = "general", screenshot: str | None = None, viewport: tuple[int,int] = (1440,900), strict: bool = False) -> dict:
    typ=detect_target(path)
    if typ=="svg": out=_svg_engine(path,profile)
    elif typ=="html": out=_html_engine(path,profile,screenshot,viewport)
    elif typ=="png": out=_raster_engine(path,profile)
    elif typ=="glb": out=_glb_engine(path,profile)
    else: out=_tokens_engine(path,profile)
    if strict:
        out["status"]="fail" if (out["summary"]["errors"] or out["summary"]["warnings"] or out["summary"]["checks_skipped"]) else "pass"
    return out


def _looks_like_dtcg_tokens(path: Path) -> bool:
    try:
        data = json.loads(path.read_text())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    def has_value(value: Any) -> bool:
        if isinstance(value, dict):
            return "$value" in value or any(has_value(v) for v in value.values())
        if isinstance(value, list):
            return any(has_value(v) for v in value)
        return False
    return isinstance(data, dict) and has_value(data)


def _check_directory(root: Path, profile: str, viewport: tuple[int, int], strict: bool,
                     excludes: list[str]) -> dict:
    supported = {".svg", ".html", ".htm", ".png", ".jpg", ".jpeg", ".json", ".glb"}
    ignored_dirs = {".git", ".venv", "__pycache__", "node_modules"}
    files: list[Path] = []
    for directory, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored_dirs)
        for filename in sorted(filenames):
            path = Path(directory) / filename
            if not path.is_file() or path.suffix.lower() not in supported:
                continue
            relative = path.relative_to(root)
            rel = relative.as_posix()
            if any(fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(path.name, pattern) for pattern in excludes):
                continue
            if path.suffix.lower() == ".json" and not _looks_like_dtcg_tokens(path):
                continue
            files.append(path)
    files.sort()
    results = [run_check(path, profile, viewport=viewport, strict=strict) for path in files]
    summary = {
        "files_checked": len(results), "passed": sum(r["status"] == "pass" for r in results),
        "warned": sum(r["status"] == "warn" for r in results), "failed": sum(r["status"] == "fail" for r in results),
        "total_errors": sum(r["summary"]["errors"] for r in results),
        "total_warnings": sum(r["summary"]["warnings"] for r in results),
        "total_skipped": sum(len(r["summary"]["checks_skipped"]) for r in results),
    }
    if summary["total_errors"] or (strict and (summary["total_warnings"] or summary["total_skipped"])):
        status = "fail"
    elif summary["total_warnings"] or summary["total_skipped"]:
        status = "warn"
    else:
        status = "pass"
    return {"tool_version": TOOL_VERSION, "root": str(root), "profile": profile, "status": status,
            "summary": summary, "results": results}


def main(argv: list[str] | None = None) -> int:
    parser=argparse.ArgumentParser(prog="visual_qa.py")
    sub=parser.add_subparsers(dest="command",required=True)
    c=sub.add_parser("check"); c.add_argument("target_path"); c.add_argument("--profile",choices=sorted(PROFILES),default="general"); c.add_argument("--format",choices=("text","json"),default="text"); c.add_argument("--out"); c.add_argument("--viewport",default="1440x900"); c.add_argument("--screenshot"); c.add_argument("--strict",action="store_true")
    d=sub.add_parser("check-dir"); d.add_argument("dir_path"); d.add_argument("--profile",choices=sorted(PROFILES),default="general"); d.add_argument("--format",choices=("text","json"),default="text"); d.add_argument("--out"); d.add_argument("--viewport",default="1440x900"); d.add_argument("--strict",action="store_true"); d.add_argument("--exclude",action="append",default=[])
    sub.add_parser("self-test")
    ns=parser.parse_args(argv)
    if ns.command=="self-test":
        with tempfile.TemporaryDirectory(prefix="visual-qa-self-test-") as td:
            sample = Path(td) / "sample.svg"
            sample.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text x="10" y="30" font-size="16" fill="#000">ok</text></svg>')
            report = run_check(sample)
        print(json.dumps({"tool_version":TOOL_VERSION,"status":"pass" if report["summary"]["errors"] == 0 else "fail"}))
        return 0 if report["summary"]["errors"] == 0 else 1
    try:
        m=re.fullmatch(r"(\d+)x(\d+)",ns.viewport)
        if not m or int(m.group(1)) <= 0 or int(m.group(2)) <= 0: raise ValueError("--viewport must be positive WIDTHxHEIGHT")
        viewport=(int(m.group(1)),int(m.group(2)))
        if ns.command == "check-dir":
            path=Path(ns.dir_path)
            if not path.is_dir(): raise OSError(f"unreadable directory: {path}")
            out=_check_directory(path, ns.profile, viewport, ns.strict, ns.exclude)
        else:
            path=Path(ns.target_path)
            if not path.is_file(): raise OSError(f"unreadable target: {path}")
            out=run_check(path,ns.profile,ns.screenshot,viewport,ns.strict)
        encoded=json.dumps(out,ensure_ascii=False,indent=2)
        if ns.out:
            try: Path(ns.out).write_text(encoded+"\n")
            except OSError as exc: raise OSError(f"unable to write --out: {exc}") from exc
    except (OSError,ValueError) as exc:
        print(f"visual_qa: {exc}",file=sys.stderr); return 2
    if ns.format=="json": print(encoded)
    else:
        if ns.command == "check-dir":
            s=out["summary"]; print(f"{out['status'].upper()} {out['root']} files={s['files_checked']} errors={s['total_errors']} warnings={s['total_warnings']} skipped={s['total_skipped']}")
            for result in out["results"]:
                rs=result["summary"]; print(f"  {result['status'].upper()} {result['target']} errors={rs['errors']} warnings={rs['warnings']}")
        else:
            s=out["summary"]; print(f"{out['status'].upper()} {out['target']} errors={s['errors']} warnings={s['warnings']}")
            for f in out["findings"]: print(f"[{f['severity']}] {f['rule_id']}: {f['message']} ({f['locator']})")
    if ns.command == "check-dir":
        return 1 if out["summary"]["total_errors"] or (ns.strict and (out["summary"]["total_warnings"] or out["summary"]["total_skipped"])) else 0
    return 1 if out["summary"]["errors"] or (ns.strict and (out["summary"]["warnings"] or out["summary"]["checks_skipped"])) else 0

if __name__ == "__main__":
    raise SystemExit(main())
