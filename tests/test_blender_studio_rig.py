import json
import math
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

from tools import blender_studio_rig as rig


class FakeCollection:
    def __init__(self, name):
        self.name = name
        self.objects = FakeLinker()


class FakeLinker(list):
    def link(self, item):
        if item not in self:
            self.append(item)

    def get(self, name, default=None):
        for item in self:
            if getattr(item, "name", None) == name:
                return item
        return default


class FakeDataMap(dict):
    def new(self, name, *args, **kwargs):
        if name in self:
            return self[name]
        if "cameras" in kwargs or (args and args[0] == "CAMERA"):
            value = types.SimpleNamespace(name=name)
        else:
            value = types.SimpleNamespace(name=name)
        self[name] = value
        return value


class FakeObjects(FakeDataMap):
    def new(self, name, data):
        value = FakeObject(name, data)
        self[name] = value
        return value


class FakeObject:
    def __init__(self, name, data):
        self.name = name
        self.data = data
        self.type = getattr(data, "type", "MESH")
        self.users_collection = []
        self.selected = False

    def select_set(self, state):
        self.selected = bool(state)


class FakeOps:
    def __init__(self, base):
        self.base = Path(base)
        self.export_calls = []
        self.render_calls = []
        self.fail_render = False
        self.object = types.SimpleNamespace(transform_apply=self.transform_apply)
        self.export_scene = types.SimpleNamespace(gltf=self.gltf)
        self.file = types.SimpleNamespace(pack_all=lambda: None)
        self.wm = types.SimpleNamespace(save_as_mainfile=self.save_as_mainfile)
        self.render = types.SimpleNamespace(render=self.render)

    def transform_apply(self, **kwargs):
        return None

    def gltf(self, **kwargs):
        self.export_calls.append(kwargs)
        Path(kwargs["filepath"]).write_bytes(b"glb")

    def save_as_mainfile(self, filepath):
        Path(filepath).write_bytes(b"blend")

    def render(self, **kwargs):
        self.render_calls.append(kwargs)
        if self.fail_render:
            raise RuntimeError("synthetic render failure")
        # Blender writes the file, and the fake does too for manifest testing.
        scene = self.scene if hasattr(self, "scene") else self.base_scene
        Path(scene.render.filepath).write_bytes(b"png")


class FakeBpy:
    def __init__(self, base, agx=True):
        self._agx = agx
        self.collections = FakeLinker()
        self.collections.new = lambda name: self._new_collection(name)
        self.objects = FakeObjects()
        self.cameras = FakeDataMap()
        self.lights = FakeDataMap()
        self.materials = []
        self.data = types.SimpleNamespace(collections=self.collections, objects=self.objects, cameras=self.cameras, lights=self.lights, materials=self.materials)
        self.scene = types.SimpleNamespace(
            unit_settings=types.SimpleNamespace(),
            view_settings=FakeViewSettings(agx),
            eevee=types.SimpleNamespace(use_bloom=True),
            world=types.SimpleNamespace(color=None, node_tree=None),
            collection=types.SimpleNamespace(children=FakeLinker()),
            render=types.SimpleNamespace(),
            camera=None,
        )
        self.context = types.SimpleNamespace(scene=self.scene, view_layer=types.SimpleNamespace(objects=types.SimpleNamespace(active=None)))
        self.ops = FakeOps(base)
        self.ops.base_scene = self.scene

    def _new_collection(self, name):
        c = FakeCollection(name)
        self.collections.append(c)
        return c


class FakeViewSettings:
    def __init__(self, agx=True):
        self._agx = agx
        self.look = None
        self._view_transform = None

    @property
    def view_transform(self):
        return self._view_transform

    @view_transform.setter
    def view_transform(self, value):
        if value == "AgX" and not self._agx:
            raise ValueError("AgX unavailable")
        self._view_transform = value


class FakeInput:
    def __init__(self, value):
        self.default_value = value


class FakePrincipled:
    type = "BSDF_PRINCIPLED"

    def __init__(self, color, roughness, metallic):
        self.inputs = {
            "Base Color": FakeInput(color),
            "Roughness": FakeInput(roughness),
            "Metallic": FakeInput(metallic),
        }


class FakeMaterial:
    def __init__(self, name, node=None):
        self.name = name
        self.node_tree = types.SimpleNamespace(nodes=[node] if node else [])
        self.diffuse_color = (0.5, 0.5, 0.5, 1.0)
        self.roughness = 0.5
        self.metallic = 0.0


class BlenderStudioRigTests(unittest.TestCase):
    def test_kelvin_is_deterministic_and_warm_channel_order(self):
        warm = rig.kelvin_to_srgb(5600)
        cool = rig.kelvin_to_srgb(6500)
        self.assertEqual(warm, rig.kelvin_to_srgb(5600))
        self.assertLess(warm[2], cool[2])
        self.assertLess(warm[1], cool[1])
        for rgb in (warm, cool):
            self.assertTrue(all(0 <= c <= 1 for c in rgb))

    def test_camera_views_and_validation(self):
        for view in ("hero", "ortho_front", "ortho_side", "ortho_top", "ortho_iso"):
            pose = rig.compute_camera_pose((-0.5, -0.5, 0), (0.5, 0.5, 1), view)
            distance = math.dist(pose["location"], pose["target"])
            self.assertGreater(distance, pose["subject_radius"])
            self.assertTrue(all(math.isfinite(x) for x in pose["rotation_euler"]))
            if view != "hero":
                self.assertGreater(pose["ortho_scale"], 0)
        with self.assertRaises(ValueError):
            rig.compute_camera_pose((0, 0, 0), (1, 1, 1), focal_mm=40)
        with self.assertRaises(ValueError):
            rig.compute_camera_pose((0, 0, 0), (0, 1, 1))

    def test_all_bbox_corners_project_inside_1920x1080(self):
        for bbox in (((-0.5, -0.5, 0.0), (0.5, 0.5, 1.0)), ((-0.1, -0.1, 0.0), (0.1, 0.1, 4.0))):
            for view in ("hero", "ortho_front", "ortho_side", "ortho_top", "ortho_iso"):
                pose = rig.compute_camera_pose(*bbox, view=view, resolution=(1920, 1080))
                right, up, forward = rig._camera_basis(pose["location"], pose["target"])
                aspect = 1920 / 1080
                max_x = max_y = 0.0
                for x in (bbox[0][0], bbox[1][0]):
                    for y in (bbox[0][1], bbox[1][1]):
                        for z in (bbox[0][2], bbox[1][2]):
                            offset = (x - pose["target"][0], y - pose["target"][1], z - pose["target"][2])
                            xx, yy = rig._dot(offset, right), rig._dot(offset, up)
                            if view == "hero":
                                depth = rig._dot((x - pose["location"][0], y - pose["location"][1], z - pose["location"][2]), forward)
                                x_ndc = (xx / depth) / (36.0 / (2.0 * pose["lens"]))
                                y_ndc = (yy / depth) / ((36.0 / aspect) / (2.0 * pose["lens"]))
                            else:
                                x_span = pose["ortho_scale"] if aspect >= 1.0 else pose["ortho_scale"] * aspect
                                y_span = (pose["ortho_scale"] / aspect) if aspect >= 1.0 else pose["ortho_scale"]
                                x_ndc = xx / (x_span / 2.0)
                                y_ndc = yy / (y_span / 2.0)
                            max_x, max_y = max(max_x, abs(x_ndc)), max(max_y, abs(y_ndc))
                self.assertLessEqual(max_x, 1.0)
                self.assertLessEqual(max_y, 1.0)

    def test_material_audit(self):
        bad = rig.audit_material_spec("metal", (0, 0.02, 0.1), 0.01, 1)
        self.assertFalse(bad["compliant"])
        self.assertTrue(bad["clamped"])
        self.assertTrue(any("MAT_" in item for item in bad["errors"]))
        alu = rig.audit_material_spec("MAT_Anodized_Alu", (0.3, 0.3, 0.3), 0.35, 1)
        ceramic = rig.audit_material_spec("MAT_Ceramic", (0.8, 0.8, 0.8), 0.50, 0)
        self.assertTrue(alu["compliant"])
        self.assertTrue(ceramic["compliant"])
        self.assertTrue(rig.audit_material_spec("MAT_Floor", (20 / 255, 20 / 255, 20 / 255), 0.5, 0)["compliant"])
        self.assertFalse(rig.audit_material_spec("MAT_Intermediate", (0.3, 0.3, 0.3), 0.5, 0.5)["compliant"])
        with self.assertRaises(ValueError):
            rig.audit_material_spec("MAT_NaN", (float("nan"), 0.3, 0.3), 0.5, 0.0)

    def test_apply_and_export_fake_bpy(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeBpy(tmp, agx=True)
            # A mesh and REF object verify selection/exclusion behavior.
            geo_data = types.SimpleNamespace(type="MESH")
            ref_data = types.SimpleNamespace(type="MESH")
            geo = fake.objects.new("GEO_Body", geo_data)
            ref = fake.objects.new("REF_Scale", ref_data)
            ref.users_collection = [FakeCollection("REF_Refs")]
            ref.select_set(True)
            summary = rig.apply_studio_rig(fake, ((-1, -1, -1), (1, 1, 1)))
            self.assertEqual(summary["units"]["scale_length"], 1.0)
            self.assertEqual(summary["color_management"]["view_transform"], "AgX")
            self.assertEqual(summary["collection"], "CAM_Studio")
            result = rig.export_dual_3d_handoff(fake, tmp, "sample")
            self.assertTrue(Path(result["manifest"]).exists())
            self.assertTrue(fake.ops.export_calls[0]["export_yup"])
            self.assertTrue(fake.ops.export_calls[0]["export_apply"])
            self.assertEqual(fake.ops.export_calls[0]["use_selection"], True)
            self.assertFalse(ref.selected)
            self.assertTrue(geo.selected)
            manifest = json.loads(Path(result["manifest"]).read_text())
            self.assertEqual(manifest["export"]["excluded_prefixes"], ["REF_"])
            self.assertTrue(Path(tmp, "sample_preview_hero.png").exists())
            self.assertTrue(Path(tmp, "sample_render.json").exists())

    def test_principled_material_audit_and_non_mat_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeBpy(tmp)
            fake.objects.new("GEO_Body", types.SimpleNamespace(type="MESH"))
            fake.materials.extend([
                FakeMaterial("MAT_Alu", FakePrincipled((0.3, 0.3, 0.3), 0.35, 1.0)),
                FakeMaterial("Material", FakePrincipled((0.5, 0.5, 0.5), 0.5, 0.0)),
                FakeMaterial("MAT_NoShader"),
            ])
            rig.apply_studio_rig(fake)
            result = rig.export_dual_3d_handoff(fake, tmp, "materials")
            manifest = json.loads(Path(result["manifest"]).read_text())
            audits = {item["name"]: item for item in manifest["material_audits"]}
            self.assertTrue(audits["MAT_Alu"]["principled_bsdf"])
            self.assertIn("MAT_", " ".join(audits["Material"]["errors"]))
            self.assertIn("no Principled", " ".join(audits["MAT_NoShader"]["warnings"]))

    def test_render_failure_is_recorded_without_fake_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeBpy(tmp)
            fake.objects.new("GEO_Body", types.SimpleNamespace(type="MESH"))
            rig.apply_studio_rig(fake)
            fake.ops.fail_render = True
            result = rig.export_dual_3d_handoff(fake, tmp, "failed-render")
            manifest = json.loads(Path(result["manifest"]).read_text())
            self.assertFalse(manifest["render_parameters"]["cameras"]["hero"]["rendered"])
            self.assertNotIn("hero", manifest["files"]["previews"])
            self.assertTrue(manifest["warnings"])

    def test_custom_focal_camera_name_and_look(self):
        fake = FakeBpy(tempfile.gettempdir())
        summary = rig.apply_studio_rig(fake, focal_mm=85.0)
        self.assertEqual(summary["camera_names"]["hero"], "CAM_Hero_85mm")
        self.assertEqual(summary["color_management"]["look"], "AgX - Base Contrast")

    def test_filmic_fallback(self):
        fake = FakeBpy(tempfile.gettempdir(), agx=False)
        summary = rig.apply_studio_rig(fake)
        self.assertEqual(summary["color_management"]["view_transform"], "Filmic")

    def test_cli_commands(self):
        root = Path(__file__).resolve().parents[1]
        describe = subprocess.run([sys.executable, str(root / "tools/blender_studio_rig.py"), "describe", "--format", "json"], capture_output=True, text=True)
        self.assertEqual(describe.returncode, 0)
        self.assertIn("studio_spec", json.loads(describe.stdout))
        pose = subprocess.run([sys.executable, str(root / "tools/blender_studio_rig.py"), "compute-pose", "--bbox", "-0.5,-0.5,0,0.5,0.5,1.0", "--view", "hero", "--format", "json"], capture_output=True, text=True)
        self.assertEqual(pose.returncode, 0)
        self.assertEqual(json.loads(pose.stdout)["view"], "hero")
        export = subprocess.run([sys.executable, str(root / "tools/blender_studio_rig.py"), "export", "--out-dir", tempfile.gettempdir(), "--stem", "outside"], capture_output=True, text=True)
        self.assertEqual(export.returncode, 2)
        self.assertIn("bpy", export.stderr)


if __name__ == "__main__":
    unittest.main()
