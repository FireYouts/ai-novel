"""Report compression must leave review evidence and source decisions untouched."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import tv_anime_batch as batch


def fixture():
    common = dict(look={"line":"细线"}, questions=["表情"], departments=["声音"], range_note="左闭右开",
                  media=dict(frames=12, fps=24, canvas=[2048,1152], audio_hz=48000, sha256="a"))
    files, edit = {}, []
    for i, (sid, use) in enumerate([("S01",[3,10]), ("S02",[1,6])]):
        shot = dict(id=sid, frames=12, use=use, layout="桌边", action="伸手", description="桌边伸手",
                    refs=dict(action={"use":"伸手"}), soundscape="瓷器声", lines=[str(i)])
        files[sid] = dict(deepcopy(common), source=sid, use=use, shot=shot, diagnostic=dict(
            mean_delta=.5, note="定位", peaks=[dict(frame=5,delta=2.3)]))
        edit.append(dict(id=sid, use=use, version="v001", sha256="a"))
    files["film"] = dict(common, source="film.mp4", edit=edit)
    return files


class BatchTest(unittest.TestCase):
    def test_ranges_original_and_no_write(self):
        data = fixture()
        before = deepcopy(data)
        result = batch.brief(data)
        self.assertEqual(data, before)
        self.assertEqual([s["cut"] for s in result["shots"]], [[0,7],[7,12]])
        self.assertEqual(result["shots"][0]["peaks"], [[5,2.3]])
        self.assertEqual(result["shots"][1]["use"], [1,6])
        self.assertEqual(result["shots"][0]["lines"], ["0"])
        self.assertEqual(result["common"]["soundscape"], "瓷器声")
        self.assertNotIn("description",result["common"])
        self.assertNotIn("refs",result["common"])
        self.assertNotIn("verdict",result)

    def test_exceptions_kept(self):
        data = fixture()
        s = data["S02"]
        s["look"]["line"] = "粗线"
        s["shot"]["description"] = "窗边伸手"
        s["shot"]["refs"]["action"]["file"] = "hands.png"
        s["questions"] = ["谁接字"]
        s["media"]["canvas"] = [1344,768]
        out = batch.brief(data)
        self.assertEqual(out["shots"][1]["look"], s["look"])
        self.assertEqual(out["shots"][1]["description"], "窗边伸手")
        self.assertEqual(out["shots"][1]["refs"], s["shot"]["refs"])
        self.assertEqual(out["overrides"][1],dict(questions=["谁接字"],canvas=[1344,768]))

    def test_stale_edit_fails(self):
        for mutate in [lambda d:d["film"]["edit"].pop(),
                       lambda d:d["film"]["media"].update(frames=9),
                       lambda d:d["film"]["edit"][1].update(use=[0,6]),
                       lambda d:d["film"]["edit"].reverse()]:
            data = fixture()
            mutate(data)
            with self.assertRaises(ValueError):
                batch.brief(data)

    def test_archive_identity_and_missing_media(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "revisions/inspect/film/v001/v001"
            folder.mkdir(parents=True)
            packet = fixture()["film"]
            packet.update(use=[0,12],audio="sound.wav",images="frames.jpg")
            record = dict(shots=packet["edit"])
            (folder/"director.json").write_text(json.dumps(packet),encoding="utf8")
            index = folder/"index.json"
            for file in ["sound.wav","frames.jpg"]:
                (folder/file).write_bytes(b"test")
            def run():
                return batch.load_packet(root,"film","v001",record)
            with patch.object(batch.director,"source",return_value=(
                    root/"film.mp4",packet["media"],record,{},[0,12])):
                index.write_text(json.dumps(dict(source="film.mp4",sha256="wrong")),encoding="utf8")
                with self.assertRaises(ValueError):
                    run()
                index.write_text(json.dumps(dict(source="film.mp4",sha256="a")),encoding="utf8")
                self.assertEqual(run()[1],packet)
                (folder/"sound.wav").unlink()
                with self.assertRaises(ValueError):
                    run()


if __name__ == "__main__":
    unittest.main()
