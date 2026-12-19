"""Time, staging and camera checks for new productions, without changing historical fixtures."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from tools import tv_anime as tv, tv_anime_directing as directing, tv_anime_layers as layers


class DirectionTest(unittest.TestCase):
    def setUp(self):
        self.shots = [dict(id="S01", use=[7, 39], direction=dict(route="External", risk="simple")),
                      dict(id="S02", use=[0, 18], direction=dict(route="External", risk="camera"))]
        self.data = directing.outline(self.shots)
        self.data["look"] = dict(line="细线", light="侧光", simplify="弱化窗格")
        self.data["scenes"][0].update(change="听到来人", omit="略去脚步过程", color="灰蓝")
        for row in self.data["shots"]:
            row.update(fixed=["门框"], method="hold", focus="空门", sound="脚步", cut="门把手响",
                       beats=[[0, "画外来人"]])
        self.data["shots"][1].update(method="camera", reveal="桌上的钥匙",
                                     beats=[[0, "门框"], [17, "钥匙"]])

    def test_source_range_and_version(self):
        directing.transfer(self.data, self.shots)
        self.assertEqual(self.data["shots"][0]["frames"], 32)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            tv.WRITE(root / "workflow.snapshot.json", dict(natural_direction=dict(schema="tv-natural/1")))
            self.assertFalse(directing.enabled(root))
            tv.WRITE(root / "workflow.snapshot.json", tv.READ(tv.tasks.SCENE_ROOT/tv.SCENE/"workflow.json"))
            self.assertTrue(directing.enabled(root))
            (root/"drafts").mkdir()
            tv.WRITE(root / directing.FILE, self.data)
            self.assertEqual(directing.read(root, self.shots), self.data)
            self.assertIn("桌上的钥匙", directing.notes(self.data))
            self.shots[0]["use"][0] += 1
            with self.assertRaisesRegex(ValueError, "镜长"):
                directing.read(root, self.shots)

    def test_reject_invalid_choices(self):
        for edit in (dict(id="S01"), dict(frames=19), dict(method="zoom"), dict(reveal=""),
                     dict(beats=[[0,"起"],[18,"过界"]]), dict(beats=[[1,"漏起点"],[12,"止"]]),
                     dict(beats=[[0,"起"],[7,"停"],[7,"重复"]]), dict(beats=[[0,"起"],[False,"非整数"]]),
                     dict(fixed=[]), dict(method="local"), dict(method="action",moving=["手"]),
                     dict(method="hold", moving=["嘴"]), dict(method="local", moving=["门框"])):
            data = deepcopy(self.data)
            data["shots"][1].update(edit)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                directing.validate(data, self.shots)
        for field in ("line", "light", "simplify"):
            data = deepcopy(self.data)
            data["look"][field] = ""
            with self.assertRaises(ValueError):
                directing.validate(data, self.shots)
        self.data["scenes"][0]["through"] = "S01"
        with self.assertRaisesRegex(ValueError, "末镜"):
            directing.validate(self.data, self.shots)

    def test_route_guard(self):
        d = self.shots[0]["direction"]
        d.update(route="FL2VA")
        with self.assertRaisesRegex(ValueError, "External"):
            directing.transfer(self.data, self.shots)
        self.data["shots"][0].update(method="local", moving=["眼"], beats=[[0,"看窗"],[9,"看门"]])
        with self.assertRaisesRegex(ValueError, "lock_test"):
            directing.transfer(self.data, self.shots)
        d["lock_test"] = "门框与原画对照"
        directing.transfer(self.data, self.shots)
        self.shots[1]["direction"]["weight_bearing"] = True
        with self.assertRaisesRegex(ValueError, "承重"):
            directing.transfer(self.data, self.shots)

    def test_single_plate_and_bounds(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            plate = Image.new("RGB", (128,64), "navy")
            plate.paste((230,80,10), (64,0,128,64))
            plate.save(root / "bg.png")
            sheet = dict(schema="tv-layers/1", frames=9, canvas=[64,32],
                         framing=[[0,64,16,64],[2,64,16,64],[6,0,0,128]],
                         layers=[dict(id="one",role="background",cells=[["bg.png",9]])])
            record = layers.plan(root, "crop.json", sheet)
            images = list(layers.composite(root, record))
            self.assertEqual(len(images), 9)
            self.assertEqual(images[0].tobytes(), images[2].tobytes())
            self.assertEqual(images[6].tobytes(), images[8].tobytes())
            self.assertNotEqual(images[0].getpixel((4, 8)), images[8].getpixel((4, 8)))
            for x, y, right, bottom in record["framing"]:
                self.assertEqual(right-x, 2*(bottom-y))
            for patch in (dict(framing=[[0,1,0,128]]), dict(framing=[[0,0,0,32]]),
                          dict(framing=[[0,0,-1,128]]), dict(framing=[[1,0,0,64]]),
                          dict(camera=[[0,0,0]]), dict(layers=sheet["layers"]+[dict(id="two",
                               role="prop", cells=[["bg.png",9]])])):
                with self.assertRaises(ValueError):
                    layers.plan(root, "bad.json", dict(sheet, **patch))


if __name__ == "__main__":
    unittest.main()
