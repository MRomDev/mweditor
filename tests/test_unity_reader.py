"""Tests for unity_reader and game_cache. Run from the repo root:
    python -m unittest discover -s tests

The synthetic tests need nothing; the ones on the game files run when the game data is found
(MWC_DATA or the usual places) and are skipped otherwise.
"""
import json
import os
import struct
import sys
import tempfile
import unittest
from array import array

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from unity_reader import fsm, mesh, texture  # noqa: E402
from unity_reader.serialized import _Buf, _compile, reader_for  # noqa: E402
from unity_reader.crosscheck import diff, _norm  # noqa: E402
from game_cache import formats  # noqa: E402


def _game_data():
    cands = [os.environ.get("MWC_DATA"),
             os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                          "My Winter Car", "mywintercar_Data")]
    for c in cands:
        if c and os.path.exists(os.path.join(c, "level2")):
            return c
    return None


GAME = _game_data()


class LayoutTest(unittest.TestCase):
    def test_transform_layout(self):
        # PPtr go, quaternion, position, scale, 1 child, father
        data = struct.pack("<iq", 0, 42) + struct.pack("<4f", 0, 0, 0, 1) + struct.pack("<3f", 1, 2, 3) \
            + struct.pack("<3f", 1, 1, 1) + struct.pack("<i", 1) + struct.pack("<iq", 0, 7) + struct.pack("<iq", 0, 0)
        b = _Buf(data)
        t = reader_for(4)(b)
        self.assertEqual(b.p, len(data))
        self.assertEqual(t["m_GameObject"], (0, 42))
        self.assertEqual(t["m_LocalPosition"], {"x": 1.0, "y": 2.0, "z": 3.0})
        self.assertEqual(t["m_Children"], [(0, 7)])

    def test_string_is_aligned(self):
        node = ("GameObject", "Base", False, (
            ("string", "m_Name", False, (("Array", "Array", True, (("int", "size", False, ()),
                                                                   ("char", "data", False, ()))),)),
            ("int", "after", False, ())))
        data = struct.pack("<i", 5) + b"hello" + b"\0\0\0" + struct.pack("<i", 9)
        b = _Buf(data)
        self.assertEqual(_compile(node)(b), {"m_Name": "hello", "after": 9})
        self.assertEqual(b.p, len(data))


class TextureTest(unittest.TestCase):
    def test_argb32_and_rgb24(self):
        t = {"m_Name": "t", "m_Width": 1, "m_Height": 1, "m_TextureFormat": texture.ARGB32,
             "image data": bytes([10, 20, 30, 40])}
        self.assertEqual(texture.level0(t).data, bytes([20, 30, 40, 10]))
        t.update(m_TextureFormat=texture.RGB24, **{"image data": bytes([1, 2, 3])})
        self.assertEqual(texture.level0(t).data, bytes([1, 2, 3, 255]))

    def test_rgb565_like_pil(self):
        v = (31 << 11) | (0 << 5) | 16
        t = {"m_Name": "t", "m_Width": 1, "m_Height": 1, "m_TextureFormat": texture.RGB565,
             "image data": struct.pack("<H", v)}
        self.assertEqual(texture.level0(t).data, bytes([255, 0, 16 * 255 // 31, 255]))

    def test_dxt1_block(self):
        # colour 0 = white, colour 1 = black, all pixels index 0 -> white, opaque
        block = struct.pack("<HHI", 0xFFFF, 0x0000, 0)
        rgba = texture.decode_dxt(block, 4, 4, dxt5=False)
        self.assertEqual(rgba, bytes([255, 255, 255, 255]) * 16)

    def test_dxt_stays_compressed_and_mips(self):
        lvl0 = bytes(8 * 4)                          # 8x8 DXT1 = 4 blocks
        lvl1 = b"\x01" * 8                           # 4x4 = 1 block
        t = {"m_Name": "t", "m_Width": 8, "m_Height": 8, "m_TextureFormat": texture.DXT1, "m_MipMap": True,
             "image data": lvl0 + lvl1 + b"\x02" * 8}
        img = texture.level0(t)
        self.assertTrue(img.compressed)
        self.assertEqual(img.data, lvl0)
        small = texture.level_at_most(t, 4)
        self.assertEqual((small.width, small.height, small.data), (4, 4, lvl1))

    def test_dxt_levels_without_mip_count(self):
        # Unity 5.0 has only m_MipMap: the chain is read down to 1x1 as far as the data goes
        lvl = [bytes([i]) * n for i, n in enumerate((32, 8, 8, 8))]      # 8x8, 4x4, 2x2, 1x1
        t = {"m_Name": "t", "m_Width": 8, "m_Height": 8, "m_TextureFormat": texture.DXT1,
             "m_MipMap": True, "image data": b"".join(lvl)}
        self.assertEqual(texture.dxt_levels(t, 1024), ((8, 8), lvl))
        self.assertEqual(texture.dxt_levels(t, 4), ((4, 4), lvl[1:]))

    def test_dxt_alpha(self):
        opaque = struct.pack("<HHI", 0xFFFF, 0x0000, 0)                 # c0 > c1: 4 colours
        punch = struct.pack("<HHI", 0x0000, 0xFFFF, 0xFFFFFFFF)         # c0 <= c1, index 3
        self.assertFalse(texture.dxt_has_alpha(opaque, texture.DXT1))
        self.assertTrue(texture.dxt_has_alpha(punch, texture.DXT1))
        solid5 = bytes([255, 255]) + bytes(6) + opaque
        holes5 = bytes([255, 0]) + bytes([0xFF] * 6) + opaque           # index 7 of a0 > a1 = a1 = 0
        self.assertFalse(texture.dxt_has_alpha(solid5, texture.DXT5))
        self.assertTrue(texture.dxt_has_alpha(holes5, texture.DXT5))

    def test_texture_file_levels(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.mwt")
            formats.write_texture(p, "t", 8, 8, "DXT1", [b"a" * 32, b"b" * 8], cutout=False)
            h, blob = formats.read_texture(p)
            self.assertEqual((h["levels"], h["cutout"]), ([32, 8], False))
            self.assertEqual(bytes(blob), b"a" * 32 + b"b" * 8)


class MeshTest(unittest.TestCase):
    def _mesh(self, topology=0, indices=(0, 1, 2)):
        verts = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
        data = b"".join(struct.pack("<3f3f2f", *v, 0, 0, 1, v[0], v[1]) for v in verts)
        chans = [{"stream": 0, "offset": 0, "format": 0, "dimension": 3},
                 {"stream": 0, "offset": 12, "format": 0, "dimension": 3},
                 {"stream": 0, "offset": 0, "format": 0, "dimension": 0},
                 {"stream": 0, "offset": 24, "format": 0, "dimension": 2}] + \
                [{"stream": 0, "offset": 0, "format": 0, "dimension": 0}] * 4
        return {"m_Name": "tri", "m_MeshCompression": 0,
                "m_VertexData": {"m_VertexCount": 3, "m_Channels": chans, "m_DataSize": data},
                "m_IndexBuffer": struct.pack(f"<{len(indices)}H", *indices),
                "m_SubMeshes": [{"firstByte": 0, "indexCount": len(indices), "topology": topology}],
                "m_LocalAABB": {"m_Center": {"x": 0.5, "y": 0.5, "z": 0}, "m_Extent": {"x": 0.5, "y": 0.5, "z": 0}}}

    def test_triangle(self):
        g = mesh.decode(self._mesh())
        self.assertEqual(g.vertex_count, 3)
        self.assertEqual(list(array("f", g.positions)), [0, 0, 0, 1, 0, 0, 0, 1, 0])
        self.assertEqual(list(array("f", g.uv0)), [0, 0, 1, 0, 0, 1])
        self.assertEqual(list(array("I", g.submeshes[0])), [0, 1, 2])

    def test_strip_winding(self):
        g = mesh.decode(self._mesh(topology=1, indices=(0, 1, 2, 1)))
        # second triangle of a strip has its winding flipped; (1, 2, 1) is degenerate and skipped
        self.assertEqual(list(array("I", g.submeshes[0])), [0, 1, 2])

    def test_mesh_file_roundtrip(self):
        g = mesh.decode(self._mesh())
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.mwm")
            formats.write_mesh(p, g)
            h, blob = formats.read_mesh(p)
            self.assertEqual(h["vertices"], 3)
            self.assertEqual(bytes(blob[h["v"][0]:sum(h["v"])]), g.positions)
            self.assertEqual(h["subs"], [[h["subs"][0][0], 3]])


class CrossCheckTest(unittest.TestCase):
    def test_pptr_forms_are_equal(self):
        self.assertEqual(diff(_norm({"a": (0, 5)}), _norm({"a": {"m_FileID": 0, "m_PathID": 5}})), [])

    def test_difference_found(self):
        d = diff(_norm({"a": [1.0, 2.0]}), _norm({"a": [1.0, 2.5]}))
        self.assertEqual(d[0][0], "/a[1]")


@unittest.skipUnless(GAME, "game data not found")
class GameFilesTest(unittest.TestCase):
    def test_every_needed_object_reads_exactly(self):
        from unity_reader import SerializedFile
        sf = SerializedFile(os.path.join(GAME, "sharedassets3.assets"))
        n = 0
        for o in sf.objects.values():
            if o.class_id in (1, 4, 21, 23, 28, 33, 43, 48, 115):
                o.read()                              # raises on any layout mismatch
                n += 1
        self.assertGreater(n, 10000)
        sf.close()

    def test_products_build(self):
        from game_cache.manager import CacheManager
        with tempfile.TemporaryDirectory() as d:
            os.environ["MWE_NO_CROSSCHECK"] = "1"
            try:
                cm = CacheManager(root=d, data_dir=GAME, log=None)
                cm.ensure(["corris", "parts"])
                self.assertEqual(cm.status("corris"), "fresh")
                with open(os.path.join(d, "corris", "scene.json"), encoding="utf-8") as f:
                    scene = json.load(f)
                self.assertIn("VINP_Battery", scene["slots"])
                self.assertGreater(len(scene["prefabs"]), 100)
                with open(os.path.join(d, "parts", "parts.json"), encoding="utf-8") as f:
                    parts = json.load(f)
                self.assertEqual(parts["assembly"]["Wheels"][1], "VINP_WheelFL")
                self.assertEqual(parts["wires"]["WiringBatteryStarter"], "battery-starter")
                self.assertTrue(any(b["mm"] == 11.0 for b in parts["bolts"]["VIN133"]["bolts"]))
                # every part prefab the shops sell has a model (Part Preview)
                self.assertFalse(set(parts["prefabs"]) - set(scene["prefabs"]))
                from mwe3d.corris import CorrisModel
                car = CorrisModel(os.path.join(d, "corris"))
                self.assertEqual(car.prefab_of("VIN2041AID"), "VIN204")
                self.assertEqual(car.prefab_of("RIM14STEELa01"), "RIM14STEELa0")
                self.assertEqual(car.prefab_of("HOODa0"), "HOODa0")
                self.assertIsNone(car.prefab_of("PlayerMoney"))
                objs = car.part_objs("VIN411", (1.0, 0.5, 0.0))
                self.assertTrue(objs)
                self.assertFalse([o for o in objs if o.tags.get("bolt") is not None])
                # a rim with a tyre (TT > 0) gets the TireDB model of its size, without (TT 0) none
                bare = car.part_objs("RIM14STEELb0", None, 0, (0, 0))
                tyred = car.part_objs("RIM14STEELb0", None, 0, (6, 0))
                self.assertGreater(len(tyred), len(bare))
                self.assertEqual(scene["tables"]["tires"]["sizes"]["14"][0], "TireSize_175-75-14")
                rusty = next(m for m in scene["materials"].values() if m["name"] == "RIM_PAINT_RUSTY")
                self.assertTrue(rusty["detail"])            # the rust texture over the rim
            finally:
                os.environ.pop("MWE_NO_CROSSCHECK", None)


if __name__ == "__main__":
    unittest.main()
