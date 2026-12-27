#!/usr/bin/env python3
"""Deterministic Blender studio rig and glTF 2.0 handoff helper.

The module is deliberately usable outside Blender.  All configuration, camera
math, colour-temperature conversion and material audits use only the Python
standard library.  Blender is imported lazily and is optional.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

try:  # Blender supplies bpy; normal Python installations do not.
    import bpy  # type: ignore
except Exception:  # pragma: no cover - exercised by the no-Blender CLI
    bpy = None  # type: ignore


@dataclass(frozen=True)
class StudioSpec:
    units: dict[str, Any] = field(default_factory=lambda: {"system": "METRIC", "scale_length": 1.0, "length_unit": "METERS"})
    color_management: dict[str, Any] = field(default_factory=lambda: {
        "view_transform": "AgX",
        "view_transform_fallback": "Filmic",
        "look": "AgX - Base Contrast",
        "look_fallback": "Medium Contrast",
        "bloom": False,
        "glare": False,
    })
    collections: dict[str, str] = field(default_factory=lambda: {
        "geometry": "GEO_*",
        "studio": "CAM_Studio",
        "references": "REF_*",
        "materials": "MAT_* data-blocks (never a collection)",
    })
    camera_presets: dict[str, Any] = field(default_factory=lambda: {
        "hero": {"type": "PERSP", "lens_mm": 65.0, "sensor_width_mm": 36.0, "lens_range_mm": [50.0, 85.0]},
        "ortho_front": {"type": "ORTHO"},
        "ortho_side": {"type": "ORTHO"},
        "ortho_top": {"type": "ORTHO"},
        "ortho_iso": {"type": "ORTHO"},
        "ortho_margin": 1.35,
    })
    lights: dict[str, Any] = field(default_factory=lambda: {
        "KEY_Softbox_5600K": {"kelvin": 5600.0, "role": "key-front-left", "power_fraction": 1.0},
        "FILL_Softbox_6500K": {"kelvin": 6500.0, "role": "fill", "power_fraction": 0.45},
        "RIM_Edge_6000K": {"kelvin": 6000.0, "role": "rim-behind", "power_fraction": 0.60},
    })
    backdrop: dict[str, str] = field(default_factory=lambda: {"light": "#F8FAFC", "dark": "#1E293B"})


STUDIO_SPEC = StudioSpec()
BASE_COLOR_FLOOR = 20.0 / 255.0


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


def kelvin_to_srgb(kelvin: float) -> tuple[float, float, float]:
    """Return a deterministic Tanner Helland Planckian approximation in sRGB.

    The approximation is intended for studio white-balance colours rather than
    spectral simulation.  Inputs are clamped to the useful 1000–40000 K range.
    """
    kelvin_value = float(kelvin)
    if not math.isfinite(kelvin_value) or kelvin_value <= 0.0:
        raise ValueError("kelvin must be a positive finite number")
    k = _clamp(kelvin_value, 1000.0, 40000.0) / 100.0
    if k <= 66.0:
        red = 255.0
        green = 99.4708025861 * math.log(k) - 161.1195681661
        blue = 0.0 if k <= 19.0 else 138.5177312231 * math.log(k - 10.0) - 305.0447927307
    else:
        red = 329.698727446 * ((k - 60.0) ** -0.1332047592)
        green = 288.1221695283 * ((k - 60.0) ** -0.0755148492)
        blue = 255.0
    return (_clamp(red / 255.0), _clamp(green / 255.0), _clamp(blue / 255.0))


def _srgb_to_linear(channel: float) -> float:
    c = _clamp(channel)
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(channel: float) -> float:
    c = max(0.0, float(channel))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _vec(value: Sequence[float], name: str) -> tuple[float, float, float]:
    if len(value) != 3:
        raise ValueError(f"{name} must contain exactly three numbers")
    result = tuple(float(x) for x in value)
    if not all(math.isfinite(x) for x in result):
        raise ValueError(f"{name} must contain finite numbers")
    return result  # type: ignore[return-value]


def _bbox(bbox_min: Sequence[float], bbox_max: Sequence[float]) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float], float, tuple[float, float, float]]:
    lo, hi = _vec(bbox_min, "bbox_min"), _vec(bbox_max, "bbox_max")
    if any(a >= b for a, b in zip(lo, hi)):
        raise ValueError("bbox must have strictly positive extents")
    center = tuple((a + b) / 2.0 for a, b in zip(lo, hi))
    extent = tuple(b - a for a, b in zip(lo, hi))
    radius = math.sqrt(sum((x / 2.0) ** 2 for x in extent))
    return lo, hi, center, radius, extent  # type: ignore[return-value]


def _normalize(vector: Sequence[float]) -> tuple[float, float, float]:
    length = math.sqrt(sum(x * x for x in vector))
    if length <= 1e-12:
        raise ValueError("zero-length direction")
    return tuple(x / length for x in vector)  # type: ignore[return-value]


def _cross(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float]:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _camera_basis(location: Sequence[float], target: Sequence[float]) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    """Return camera local +X, +Y and -Z world-space unit vectors."""
    forward = _normalize(tuple(t - p for p, t in zip(location, target)))
    world_up = (0.0, 0.0, 1.0)
    right_raw = _cross(forward, world_up)
    if math.sqrt(_dot(right_raw, right_raw)) < 1e-8:
        world_up = (0.0, 1.0, 0.0)
        right_raw = _cross(forward, world_up)
    right = _normalize(right_raw)
    up = _normalize(_cross(right, forward))
    return right, up, forward


def _look_at_euler(location: Sequence[float], target: Sequence[float]) -> tuple[float, float, float]:
    """Build Blender XYZ Euler angles for a camera whose local -Z aims at target."""
    right, up, forward = _camera_basis(location, target)
    z_axis = tuple(-x for x in forward)
    m00, m01, m02 = right[0], up[0], z_axis[0]
    m10, m11, m12 = right[1], up[1], z_axis[1]
    m20, m21, m22 = right[2], up[2], z_axis[2]
    if abs(m20) < 1.0 - 1e-9:
        y = math.asin(_clamp(-m20, -1.0, 1.0))
        x = math.atan2(m21, m22)
        z = math.atan2(m10, m00)
    else:
        y = math.asin(_clamp(-m20, -1.0, 1.0))
        x = math.atan2(-m12, m11)
        z = 0.0
    return (x, y, z)


def compute_camera_pose(
    bbox_min: Sequence[float],
    bbox_max: Sequence[float],
    view: str = "hero",
    focal_mm: float = 65.0,
    margin: float = 1.35,
    resolution: tuple[int, int] = (1920, 1080),
    aspect: float | None = None,
) -> dict[str, Any]:
    """Compute a reproducible camera pose for a metric subject bounding box."""
    bbox_min, bbox_max, center, radius, extent = _bbox(bbox_min, bbox_max)
    if not math.isfinite(float(margin)) or margin <= 0.0:
        raise ValueError("margin must be finite and greater than 0")
    if not math.isfinite(float(focal_mm)) or not 50.0 <= float(focal_mm) <= 85.0:
        raise ValueError("focal_mm must be within the safe 50–85 mm hero range")
    if aspect is None:
        if len(resolution) != 2 or int(resolution[0]) <= 0 or int(resolution[1]) <= 0:
            raise ValueError("resolution must contain two positive integers")
        aspect = float(resolution[0]) / float(resolution[1])
    if not math.isfinite(float(aspect)) or float(aspect) <= 0.0:
        raise ValueError("aspect must be a positive finite number")
    aspect = float(aspect)
    view = str(view).lower()
    directions = {
        "hero": (1.0, -1.0, 0.72),
        "ortho_front": (0.0, -1.0, 0.0),
        "ortho_side": (1.0, 0.0, 0.0),
        "ortho_top": (0.0, 0.0, 1.0),
        "ortho_iso": (1.0, -1.0, 1.0),
    }
    if view not in directions:
        raise ValueError(f"unknown view {view!r}; expected {', '.join(directions)}")
    direction = _normalize(directions[view])
    if view == "hero":
        horizontal_tangent = 36.0 / (2.0 * float(focal_mm))
        vertical_tangent = (36.0 / aspect) / (2.0 * float(focal_mm))
        # Solve the perspective inequality for every bbox corner.  This is
        # stricter than a sphere fit and remains safe for tall, asymmetric
        # robots and hardware assemblies.
        provisional_location = tuple(center[i] + direction[i] for i in range(3))
        right, up, forward = _camera_basis(provisional_location, center)
        required_distance = 0.0
        for corner in ((x, y, z) for x in (bbox_min[0], bbox_max[0]) for y in (bbox_min[1], bbox_max[1]) for z in (bbox_min[2], bbox_max[2])):
            offset = tuple(corner[i] - center[i] for i in range(3))
            required_distance = max(
                required_distance,
                margin * abs(_dot(offset, right)) / max(horizontal_tangent, 1e-12) - _dot(offset, forward),
                margin * abs(_dot(offset, up)) / max(vertical_tangent, 1e-12) - _dot(offset, forward),
                -_dot(offset, forward),
            )
        distance = max(radius * 1.02, required_distance + radius * 1e-6, 1e-6)
        camera_type = "PERSP"
        ortho_scale = None
    else:
        distance = max(radius * 2.5, max(extent) * margin)
        camera_type = "ORTHO"
    location = tuple(center[i] + direction[i] * distance for i in range(3))
    if view != "hero":
        right, up, _ = _camera_basis(location, center)
        corners = ((x, y, z) for x in (bbox_min[0], bbox_max[0]) for y in (bbox_min[1], bbox_max[1]) for z in (bbox_min[2], bbox_max[2]))
        projected_x = [abs(_dot(tuple(corner[i] - center[i] for i in range(3)), right)) for corner in corners]
        corners = ((x, y, z) for x in (bbox_min[0], bbox_max[0]) for y in (bbox_min[1], bbox_max[1]) for z in (bbox_min[2], bbox_max[2]))
        projected_y = [abs(_dot(tuple(corner[i] - center[i] for i in range(3)), up)) for corner in corners]
        proj_w, proj_h = 2.0 * max(projected_x), 2.0 * max(projected_y)
        # Under Blender sensor_fit='AUTO', ortho_scale is the larger frame axis:
        # horizontal span in landscape (aspect >= 1), vertical span in portrait.
        if aspect >= 1.0:
            ortho_scale = max(proj_w, proj_h * aspect, 1e-6) * margin
        else:
            ortho_scale = max(proj_h, proj_w / aspect, 1e-6) * margin
    return {
        "view": view,
        "type": camera_type,
        "location": location,
        "target": center,
        "rotation_euler": _look_at_euler(location, center),
        "sensor_width": 36.0,
        "lens": float(focal_mm) if view == "hero" else None,
        "ortho_scale": ortho_scale,
        "subject_radius": radius,
        "margin": float(margin),
        "aspect": aspect,
    }


def audit_material_spec(name: str, base_color_rgb: Sequence[float], roughness: float, metallic: float) -> dict[str, Any]:
    """Clamp and audit a PBR material against the physical-honesty rules."""
    if len(base_color_rgb) < 3:
        raise ValueError("base_color_rgb must contain at least three channels")
    original = tuple(float(x) for x in base_color_rgb[:3])
    rough_original, metal_original = float(roughness), float(metallic)
    if not all(math.isfinite(x) for x in original + (rough_original, metal_original)):
        raise ValueError("material values must be finite")
    color = tuple(_clamp(x, BASE_COLOR_FLOOR, 1.0) for x in original)
    rough = _clamp(rough_original, 0.08, 1.0)
    metal = _clamp(metal_original, 0.0, 1.0)
    errors: list[str] = []
    warnings: list[str] = []
    if not str(name).startswith("MAT_"):
        errors.append("material name must start with MAT_")
    if any(x < BASE_COLOR_FLOOR for x in original):
        errors.append(f"base_color channel below {BASE_COLOR_FLOOR:.8f} was clamped")
    if rough_original < 0.08:
        errors.append("roughness below 0.08 was clamped")
    if rough_original > 1.0:
        warnings.append("roughness above 1.0 was clamped")
    if metal_original < 0.0 or metal_original > 1.0:
        warnings.append("metallic outside 0–1 was clamped")
    if metal_original > 0.05 and metal_original < 0.95:
        warnings.append("metallic must be approximately binary 0.0 or 1.0")
    if metal >= 0.5:
        if not 0.25 <= rough <= 0.45:
            warnings.append("metal roughness is outside recommended 0.25–0.45")
        material_class = "metal"
    else:
        if not 0.40 <= rough <= 0.65:
            warnings.append("matte dielectric roughness is outside recommended 0.40–0.65")
        material_class = "matte_dielectric"
    return {
        "name": str(name),
        "base_color_rgb": color,
        "roughness": rough,
        "metallic": metal,
        "material_class": material_class,
        "clamped": color != original or rough != rough_original or metal != metal_original,
        "errors": errors,
        "warnings": warnings,
        "compliant": not errors and not warnings,
        "valid": not errors,
    }


def _get_or_create_collection(bpy_module: Any, name: str) -> Any:
    collections = bpy_module.data.collections
    collection = collections.get(name) if hasattr(collections, "get") else None
    if collection is None:
        collection = collections.new(name)
    scene = getattr(bpy_module.context, "scene", None)
    root = getattr(getattr(scene, "collection", None), "children", None)
    if root is not None and hasattr(root, "link"):
        try:
            root.link(collection)
        except Exception:
            pass
    return collection


def _link_object(collection: Any, obj: Any) -> None:
    objects = getattr(collection, "objects", None)
    if objects is not None and hasattr(objects, "link"):
        try:
            objects.link(obj)
        except Exception:
            pass


def _new_object(bpy_module: Any, collection: Any, name: str, data: Any) -> Any:
    existing = bpy_module.data.objects.get(name) if hasattr(bpy_module.data.objects, "get") else None
    if existing is not None:
        _link_object(collection, existing)
        return existing
    obj = bpy_module.data.objects.new(name, data)
    _link_object(collection, obj)
    return obj


def _setattr_if(obj: Any, key: str, value: Any) -> None:
    try:
        setattr(obj, key, value)
    except Exception:
        pass


def _subject_from_bbox(subject_bbox: Any) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    if subject_bbox is None:
        return (-1.0, -1.0, -1.0), (1.0, 1.0, 1.0)
    if isinstance(subject_bbox, Mapping):
        return _vec(subject_bbox["min"], "bbox min"), _vec(subject_bbox["max"], "bbox max")
    if len(subject_bbox) == 2:
        return _vec(subject_bbox[0], "bbox min"), _vec(subject_bbox[1], "bbox max")
    if len(subject_bbox) == 6:
        return _vec(subject_bbox[:3], "bbox min"), _vec(subject_bbox[3:], "bbox max")
    raise ValueError("subject_bbox must be (min, max) or six values")


def apply_studio_rig(bpy_module: Any, subject_bbox: Any = None, *, backdrop: str = "light", focal_mm: float = 65.0) -> dict[str, Any]:
    """Apply the canonical CAM_Studio rig to a Blender scene."""
    if bpy_module is None:
        raise RuntimeError("Blender bpy is required to apply a studio rig")
    if backdrop not in STUDIO_SPEC.backdrop:
        raise ValueError("backdrop must be 'light' or 'dark'")
    bbox_min, bbox_max = _subject_from_bbox(subject_bbox)
    scene = bpy_module.context.scene
    units = getattr(scene, "unit_settings", None)
    if units is not None:
        _setattr_if(units, "system", "METRIC")
        _setattr_if(units, "scale_length", 1.0)
        _setattr_if(units, "length_unit", "METERS")
    view = getattr(scene, "view_settings", None)
    selected_transform = "Filmic"
    look_candidates: tuple[str, ...] = ("Medium Contrast", "Medium High Contrast")
    look_warning = None
    if view is not None:
        for candidate in ("AgX", "Filmic"):
            try:
                view.view_transform = candidate
                selected_transform = candidate
                break
            except Exception:
                continue
        look_candidates = ("AgX - Base Contrast", "AgX - Medium High Contrast") if selected_transform == "AgX" else ("Medium Contrast", "Medium High Contrast")
        look_applied = False
        for candidate in look_candidates:
            try:
                view.look = candidate
                look_applied = True
                break
            except Exception:
                continue
        if not look_applied:
            look_warning = f"no valid color-management look found for {selected_transform}"
    _setattr_if(getattr(scene, "eevee", None), "use_bloom", False)
    # Blender 4.2 removed Eevee Bloom.  Older files can still carry a
    # compositor Glare node, so mute any such node as an explicit safeguard.
    compositor_tree = getattr(scene, "node_tree", None)
    if compositor_tree is not None:
        for node in getattr(compositor_tree, "nodes", ()) or ():
            if str(getattr(node, "type", "")).upper() == "GLARE":
                _setattr_if(node, "mute", True)
    world = getattr(scene, "world", None)
    world_hex = STUDIO_SPEC.backdrop[backdrop]
    world_rgb = tuple(int(world_hex[i : i + 2], 16) / 255.0 for i in (1, 3, 5))
    if world is not None:
        _setattr_if(world, "color", tuple(_srgb_to_linear(c) for c in world_rgb))
        nodes = getattr(world, "node_tree", None)
        if nodes is not None and getattr(nodes, "nodes", None) is not None:
            bg = nodes.nodes.get("Background") if hasattr(nodes.nodes, "get") else None
            if bg is not None and getattr(bg, "inputs", None):
                try:
                    bg.inputs["Color"].default_value = tuple(_srgb_to_linear(c) for c in world_rgb) + (1.0,)
                except Exception:
                    pass
    collection = _get_or_create_collection(bpy_module, "CAM_Studio")
    camera_names: dict[str, str] = {}
    cameras_summary: dict[str, Any] = {}
    for view_name in ("hero", "ortho_front", "ortho_side", "ortho_top", "ortho_iso"):
        pose = compute_camera_pose(bbox_min, bbox_max, view_name, focal_mm=focal_mm)
        suffix = "Hero_%gmm" % focal_mm if view_name == "hero" else view_name.replace("ortho_", "Ortho_").title()
        name = "CAM_" + suffix
        try:
            existing = bpy_module.data.objects.get(name) if hasattr(bpy_module.data.objects, "get") else None
            cam_data = getattr(existing, "data", None) if existing is not None else bpy_module.data.cameras.new(name)
            cam_obj = _new_object(bpy_module, collection, name, cam_data)
            _setattr_if(cam_data, "type", pose["type"])
            _setattr_if(cam_data, "sensor_width", pose["sensor_width"])
            if pose["type"] == "PERSP":
                _setattr_if(cam_data, "lens", pose["lens"])
            else:
                _setattr_if(cam_data, "ortho_scale", pose["ortho_scale"])
            _setattr_if(cam_obj, "location", pose["location"])
            _setattr_if(cam_obj, "rotation_euler", pose["rotation_euler"])
            _setattr_if(cam_obj, "lock_location", (True, True, True))
            _setattr_if(cam_obj, "lock_rotation", (True, True, True))
            _setattr_if(cam_data, "clip_start", max(pose["subject_radius"] * 0.001, 1e-4))
            _setattr_if(cam_data, "clip_end", max(math.dist(pose["location"], pose["target"]) + pose["subject_radius"] * 4.0, 10.0))
            camera_names[view_name] = name
            cameras_summary[view_name] = pose | {"name": name}
        except Exception as exc:
            raise RuntimeError(f"could not create camera {name}: {exc}") from exc
    light_specs = (("KEY_Softbox_5600K", (1.0, -1.2, 1.2)), ("FILL_Softbox_6500K", (-1.2, -0.7, 0.7)), ("RIM_Edge_6000K", (0.6, 1.1, 1.5)))
    lights_summary: dict[str, Any] = {}
    center = compute_camera_pose(bbox_min, bbox_max, "hero", focal_mm=focal_mm)["target"]
    radius = compute_camera_pose(bbox_min, bbox_max, "hero", focal_mm=focal_mm)["subject_radius"]
    for name, direction in light_specs:
        spec = STUDIO_SPEC.lights[name]
        existing = bpy_module.data.objects.get(name) if hasattr(bpy_module.data.objects, "get") else None
        light_data = getattr(existing, "data", None) if existing is not None else bpy_module.data.lights.new(name, type="AREA")
        light_obj = _new_object(bpy_module, collection, name, light_data)
        pos_dir = _normalize(direction)
        position = tuple(center[i] + pos_dir[i] * max(radius * 2.4, 1.0) for i in range(3))
        _setattr_if(light_obj, "location", position)
        _setattr_if(light_obj, "rotation_euler", _look_at_euler(position, center))
        _setattr_if(light_data, "shape", "DISK")
        _setattr_if(light_data, "size", max(radius * 1.2, 0.5))
        _setattr_if(light_data, "energy", 1000.0 * float(spec["power_fraction"]))
        srgb = kelvin_to_srgb(float(spec["kelvin"]))
        _setattr_if(light_data, "color", tuple(_srgb_to_linear(c) for c in srgb))
        lights_summary[name] = {"kelvin": spec["kelvin"], "srgb": srgb, "linear_rgb": tuple(_srgb_to_linear(c) for c in srgb), "power_fraction": spec["power_fraction"]}
    scene.camera = getattr(bpy_module.data.objects, "get", lambda _: None)(camera_names["hero"])
    return {
        "units": {"system": "METRIC", "scale_length": 1.0},
        "color_management": {"view_transform": selected_transform, "look": getattr(view, "look", None) if view is not None else None, "bloom": False, "glare": False, "warning": look_warning},
        "collection": "CAM_Studio",
        "backdrop": backdrop,
        "cameras": cameras_summary,
        "camera_names": camera_names,
        "lights": lights_summary,
    }


def _object_collection_names(obj: Any) -> list[str]:
    return [str(getattr(c, "name", "")) for c in (getattr(obj, "users_collection", None) or [])]


def _is_excluded(obj: Any, prefixes: Sequence[str]) -> bool:
    name = str(getattr(obj, "name", ""))
    return any(name.startswith(p) or any(c.startswith(p) for c in _object_collection_names(obj)) for p in prefixes)


def _select(obj: Any, state: bool) -> None:
    method = getattr(obj, "select_set", None)
    if not callable(method):
        raise RuntimeError(f"object {getattr(obj, 'name', '<unnamed>')} has no select_set method")
    method(bool(state))


def _node_input(inputs: Any, name: str) -> Any:
    if hasattr(inputs, "get"):
        return inputs.get(name)
    try:
        return inputs[name]
    except Exception:
        return None


def _material_audit_from_blender(material: Any) -> dict[str, Any]:
    name = str(getattr(material, "name", ""))
    node_tree = getattr(material, "node_tree", None)
    nodes = getattr(node_tree, "nodes", None) if node_tree is not None else None
    principled = None
    node_iter = nodes.values() if hasattr(nodes, "values") else (nodes or ())
    for node in node_iter:
        if str(getattr(node, "type", "")).upper() == "BSDF_PRINCIPLED":
            principled = node
            break
    warning = None
    if principled is None:
        warning = "material has no Principled BSDF node"
        color = tuple(float(value) for value in getattr(material, "diffuse_color", (0.5, 0.5, 0.5))[:3])
        roughness = float(getattr(material, "roughness", 0.5))
        metallic = float(getattr(material, "metallic", 0.0))
    else:
        inputs = getattr(principled, "inputs", {})
        color_input = _node_input(inputs, "Base Color")
        rough_input = _node_input(inputs, "Roughness")
        metal_input = _node_input(inputs, "Metallic")
        linear_color = tuple(float(value) for value in getattr(color_input, "default_value", (0.5, 0.5, 0.5))[:3])
        color = tuple(_linear_to_srgb(value) for value in linear_color)
        roughness = float(getattr(rough_input, "default_value", 0.5))
        metallic = float(getattr(metal_input, "default_value", 0.0))
    result = audit_material_spec(name, color, roughness, metallic)
    if warning:
        result["warnings"].append(warning)
        result["compliant"] = False
    result["principled_bsdf"] = principled is not None
    return result


def _resolve_camera(bpy_module: Any, view_name: str, camera_names: Mapping[str, str] | None, focal_mm: float | None) -> tuple[str, Any | None]:
    objects = getattr(getattr(bpy_module, "data", None), "objects", None)
    if objects is None or not hasattr(objects, "get"):
        return "", None
    if camera_names and view_name in camera_names:
        name = str(camera_names[view_name])
        return name, objects.get(name)
    if view_name == "hero":
        if focal_mm is not None:
            expected = f"CAM_Hero_{float(focal_mm):g}mm"
            camera = objects.get(expected)
            if camera is not None:
                return expected, camera
        candidates = sorted(name for name in objects if str(name).startswith("CAM_Hero_") and str(name).endswith("mm"))
        if candidates:
            return candidates[0], objects.get(candidates[0])
        return "CAM_Hero", None
    name = "CAM_" + view_name.replace("ortho_", "Ortho_").title()
    return name, objects.get(name)


def export_dual_3d_handoff(
    bpy_module: Any,
    out_dir: os.PathLike[str] | str,
    stem: str,
    *,
    render_views: Sequence[str] = ("hero", "ortho_front"),
    resolution: tuple[int, int] = (1920, 1080),
    exclude_collections: Sequence[str] = ("REF_",),
    camera_names: Mapping[str, str] | None = None,
    focal_mm: float | None = None,
    rig_summary: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Export GLB, packed BLEND, standard PNG previews and a JSON manifest."""
    if bpy_module is None:
        raise RuntimeError("Blender bpy is required for export")
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    scene = bpy_module.context.scene
    objects_container = getattr(getattr(bpy_module, "data", None), "objects", [])
    objects = list(objects_container.values()) if hasattr(objects_container, "values") else list(objects_container or [])
    selected = []
    transform_scale_checks: list[dict[str, Any]] = []
    for obj in objects:
        _select(obj, False)
    for obj in objects:
        excluded = _is_excluded(obj, exclude_collections)
        object_name = str(getattr(obj, "name", ""))
        if not excluded and str(getattr(obj, "type", "")) == "MESH":
            selected.append(obj)
            _select(obj, True)
            bpy_module.context.view_layer.objects.active = obj
            bpy_module.ops.object.transform_apply(location=True, rotation=True, scale=True)
            scale = getattr(obj, "scale", (1.0, 1.0, 1.0))
            rotation = getattr(obj, "rotation_euler", (0.0, 0.0, 0.0))
            try:
                scale_values = tuple(float(value) for value in scale)
                scale_ok = all(abs(value - 1.0) <= 1e-6 for value in scale_values)
            except Exception:
                scale_values, scale_ok = (1.0, 1.0, 1.0), True
            try:
                rotation_values = tuple(float(value) for value in rotation)
                rotation_ok = all(abs(value) <= 1e-6 for value in rotation_values)
            except Exception:
                rotation_values, rotation_ok = (0.0, 0.0, 0.0), True
            transform_scale_checks.append({"object": object_name, "scale": scale_values, "rotation": rotation_values, "ok": scale_ok and rotation_ok})
    try:
        bpy_module.ops.export_scene.gltf(filepath=str(target / f"{stem}.glb"), export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    except Exception as exc:
        raise RuntimeError(f"glTF export failed: {exc}") from exc
    try:
        bpy_module.ops.file.pack_all()
    except Exception:
        pass
    blend_path = target / f"{stem}.blend"
    try:
        bpy_module.ops.wm.save_as_mainfile(filepath=str(blend_path))
    except Exception as exc:
        raise RuntimeError(f".blend save failed: {exc}") from exc
    render_paths: dict[str, str] = {}
    render_meta: dict[str, Any] = {}
    render_errors: list[str] = []
    render = getattr(scene, "render", None)
    if render is not None:
        image_settings = getattr(render, "image_settings", None)
        if image_settings is not None:
            _setattr_if(image_settings, "file_format", "PNG")
    for view_name in render_views:
        camera_name, camera = _resolve_camera(bpy_module, view_name, camera_names, focal_mm)
        png_path = target / f"{stem}_preview_{view_name}.png"
        item: dict[str, Any] = {"camera": camera_name, "resolution": [int(resolution[0]), int(resolution[1])], "path": str(png_path), "rendered": False}
        if camera is None:
            item["error"] = f"requested camera {camera_name!r} is missing"
            render_errors.append(item["error"])
            render_meta[view_name] = item
            continue
        scene.camera = camera
        if render is None:
            item["error"] = "scene.render is unavailable"
            render_errors.append(item["error"])
            render_meta[view_name] = item
            continue
        _setattr_if(render, "resolution_x", int(resolution[0]))
        _setattr_if(render, "resolution_y", int(resolution[1]))
        _setattr_if(render, "resolution_percentage", 100)
        _setattr_if(render, "filepath", str(png_path))
        try:
            bpy_module.ops.render.render(write_still=True)
        except Exception as exc:
            item["error"] = f"render failed: {exc}"
            render_errors.append(item["error"])
        else:
            if png_path.exists() and png_path.stat().st_size > 0:
                item["rendered"] = True
                render_paths[view_name] = str(png_path)
            else:
                item["error"] = "render reported success but PNG is missing or empty"
                render_errors.append(item["error"])
        data = getattr(camera, "data", camera)
        item.update({"lens": getattr(data, "lens", None), "sensor_width": getattr(data, "sensor_width", None), "ortho_scale": getattr(data, "ortho_scale", None)})
        render_meta[view_name] = item
    glb_path, blend_path = target / f"{stem}.glb", target / f"{stem}.blend"
    files = {"glb": str(glb_path), "blend": str(blend_path), "previews": render_paths}
    sizes = {key: (p.stat().st_size if Path(p).exists() else 0) for key, p in (("glb", glb_path), ("blend", blend_path))}
    sizes["previews"] = {key: (Path(path).stat().st_size if Path(path).exists() else 0) for key, path in render_paths.items()}
    warnings = list(render_errors)
    if sizes["blend"] > 5 * 1024 * 1024 or sizes["glb"] > 5 * 1024 * 1024:
        warnings.append(".blend or .glb exceeds 5 MB. Store in private storage or Git LFS.")
    material_audits = [_material_audit_from_blender(material) for material in list(getattr(getattr(bpy_module, "data", None), "materials", []) or [])]
    if any(not audit["compliant"] for audit in material_audits):
        warnings.append("one or more materials failed the physical-honesty audit")
    if rig_summary is None:
        view_settings = getattr(scene, "view_settings", None)
        color_management = {"view_transform": getattr(view_settings, "view_transform", None), "look": getattr(view_settings, "look", None)}
        lights = []
        for name in ("KEY_Softbox_5600K", "FILL_Softbox_6500K", "RIM_Edge_6000K"):
            match = re.search(r"_(\d+)K$", name)
            lights.append({"name": name, "kelvin": float(match.group(1)) if match else None})
    else:
        color_management = dict(rig_summary.get("color_management", {}))
        lights = [{"name": name, **dict(value)} for name, value in dict(rig_summary.get("lights", {})).items()]
    render_parameters = {"resolution": [int(resolution[0]), int(resolution[1])], "color_management": color_management, "lights": lights, "cameras": render_meta}
    manifest = {
        "schema": "oasis.3d-handoff.v1",
        "stem": stem,
        "files": files,
        "sizes_bytes": sizes,
        "camera_metadata": render_meta,
        "material_audits": material_audits,
        "transform_scale_checks": transform_scale_checks,
        "render_parameters": render_parameters,
        "export": {"format": "GLB", "export_yup": True, "export_apply": True, "excluded_prefixes": list(exclude_collections)},
        "warnings": warnings,
    }
    render_json_path = target / f"{stem}_render.json"
    render_json_path.write_text(json.dumps(render_parameters, indent=2, sort_keys=True), encoding="utf-8")
    files["render_json"] = str(render_json_path)
    sizes["render_json"] = render_json_path.stat().st_size
    manifest["files"] = files
    manifest_path = target / f"{stem}.3d-handoff.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return {"manifest": str(manifest_path), "files": files, "sizes_bytes": sizes, "warnings": warnings}


def _json_default(value: Any) -> Any:
    if isinstance(value, tuple):
        return list(value)
    raise TypeError(type(value).__name__)


def _describe() -> dict[str, Any]:
    bbox_min, bbox_max = (-0.5, -0.5, 0.0), (0.5, 0.5, 1.0)
    return {
        "studio_spec": asdict(STUDIO_SPEC),
        "kelvin_rgb": {str(k): list(kelvin_to_srgb(k)) for k in (5600.0, 6000.0, 6500.0)},
        "camera_math": {view: compute_camera_pose(bbox_min, bbox_max, view) for view in ("hero", "ortho_front", "ortho_side", "ortho_top", "ortho_iso")},
    }


def _parse_bbox(value: str) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    values = tuple(float(item.strip()) for item in value.split(","))
    if len(values) != 6:
        raise argparse.ArgumentTypeError("bbox requires six comma-separated numbers")
    return values[:3], values[3:]


def main(argv: Sequence[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if "--" in raw:
        raw = raw[raw.index("--") + 1 :]
    # argparse treats a comma-separated bbox beginning with a minus sign as a
    # new option. Normalize it to --bbox=<value> so the documented CLI works
    # both quoted and unquoted.
    for index, token in enumerate(list(raw[:-1])):
        if token == "--bbox":
            raw[index : index + 2] = [f"--bbox={raw[index + 1]}"]
            break
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    describe = sub.add_parser("describe")
    describe.add_argument("--format", choices=("json",), default="json")
    pose = sub.add_parser("compute-pose")
    pose.add_argument("--bbox", required=True, type=_parse_bbox)
    pose.add_argument("--view", default="hero", choices=("hero", "ortho_front", "ortho_side", "ortho_top", "ortho_iso"))
    pose.add_argument("--focal-mm", type=float, default=65.0)
    pose.add_argument("--format", choices=("json",), default="json")
    export = sub.add_parser("export")
    export.add_argument("--out-dir", required=True)
    export.add_argument("--stem", required=True)
    export.add_argument("--render-views", nargs="+", default=["hero", "ortho_front"])
    export.add_argument("--focal-mm", type=float, default=65.0)
    export.add_argument("--backdrop", choices=("light", "dark"), default="light")
    args = parser.parse_args(raw)
    if args.command == "describe":
        print(json.dumps(_describe(), indent=2, sort_keys=True, default=_json_default))
        return 0
    if args.command == "compute-pose":
        try:
            bbox_min, bbox_max = args.bbox
            result = compute_camera_pose(bbox_min, bbox_max, args.view, focal_mm=args.focal_mm)
        except (TypeError, ValueError) as exc:
            print(f"compute-pose failed: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2, sort_keys=True, default=_json_default))
        return 0
    if bpy is None:
        print("export requires Blender: bpy is unavailable. Run `blender --background input.blend --python tools/blender_studio_rig.py -- export ...`.", file=sys.stderr)
        return 2
    try:
        rig_summary = apply_studio_rig(bpy, backdrop=args.backdrop, focal_mm=args.focal_mm)
        result = export_dual_3d_handoff(bpy, args.out_dir, args.stem, render_views=args.render_views, focal_mm=args.focal_mm, camera_names=rig_summary["camera_names"], rig_summary=rig_summary)
    except Exception as exc:
        print(f"export failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, default=_json_default))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
