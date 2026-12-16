"""Stereo platform Foley and frame-accurate speech placement."""
from pathlib import Path
import tempfile
import unittest

import numpy as np
from scipy.io import wavfile

from tools import tv_anime_sound as sound


class SoundTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cues = dict(call=8, turn=24, reach=47, handoff=65, returning=77)
        self.wav = self.root / "D01.wav"
        sine = np.sin(np.arange(11025)*2*np.pi*380/22050)
        wavfile.write(self.wav, 22050, (sine*3000).astype("<i2"))

    def test_rebuild_stems_and_timing(self):
        info = sound.mix(self.root, 96, self.cues)
        self.assertEqual(info, sound.mix(self.root, 96, self.cues, folder="v2"))
        tracks = {}
        for name in ("mix", "foley", "station", "voice"):
            path = self.root / "mix" / (name+".wav")
            self.assertEqual(path.read_bytes(), (self.root / "v2" / path.name).read_bytes())
            sr, data = wavfile.read(path)
            self.assertEqual((sr, data.shape), (48000, (192000, 2)))
            self.assertGreater(np.max(abs(data)), 100)
            self.assertLess(np.max(abs(data)), 27000)
            tracks[name] = data.astype(float)
        voice = tracks["voice"]
        self.assertFalse(voice[:16000].any())
        self.assertTrue(voice[16000:18000].any())
        self.assertGreater(np.linalg.norm(voice[:, 1]), np.linalg.norm(voice[:, 0]))
        self.assertFalse(tracks["foley"][:38000].any())
        self.assertTrue(tracks["foley"][65*2000:66*2000].any())
        delta = tracks["mix"] - tracks["voice"] - tracks["station"] - tracks["foley"]
        self.assertLessEqual(abs(delta).max(), 2)
        with self.assertRaises(FileExistsError):
            sound.mix(self.root, 96, self.cues)

    def test_invalid_cues_and_bad_audio_do_not_publish(self):
        for changes in ({"call": -1}, {"turn": 8}, {"handoff": 78}, {"returning": 96}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                sound.mix(self.root, 96, self.cues | changes)
        for data in (np.zeros(22050), np.zeros((22050, 2)), np.sin(np.arange(22050*6)*.2)):
            wavfile.write(self.wav, 22050, data)
            with self.assertRaises(ValueError):
                sound.mix(self.root, 96, self.cues)
        self.assertFalse((self.root / "mix").exists())

    def test_standalone_turn_preview(self):
        with self.assertRaises(ValueError):
            sound.mix(self.root, 73, dict(call=8, turn=24, reach=51))
        info = sound.mix(self.root, 73, dict(call=8, turn=24))
        self.assertEqual(info["frames"], 73)
        _, data = wavfile.read(self.root / "mix" / "foley.wav")
        self.assertFalse(data[48*2000:].any())
