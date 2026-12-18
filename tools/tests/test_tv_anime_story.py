"""Authoring and timing checks for the animation story and performance script."""
import copy
import json
import unittest

from tools import tv_anime_story as story


class StoryTests(unittest.TestCase):
    def setUp(self):
        sample = story.templates()
        self.story = sample["story"]
        self.script = sample["script"]
        self.line = dict(speaker="小雨", text="给我的？", reading="气声起，最后一个字上扬", frames=18)

    def test_complete_silent_example_keeps_the_inputs_intact(self):
        original = copy.deepcopy(self.script)
        plan = story.check_script(self.script, self.story)
        self.assertEqual((plan["frames"], plan["seconds"], plan["fps"]), (168, 7, 24))
        self.assertEqual([beat["range"] for beat in plan["beats"]],
                         [[0, 48], [48, 108], [108, 168]])
        self.assertEqual(plan["beats"][2]["free_frames"], 48)
        self.assertEqual(plan, story.check_script(self.script, story.check_story(self.story)))
        json.dumps(plan, ensure_ascii=False)
        plan["beats"][0]["lines"].append(self.line)
        self.assertEqual(self.script, original)
        self.assertEqual(story.templates()["script"], original)

    def test_novel_or_original_passage_needs_no_new_cast_or_plot(self):
        passage = "  灯忽然灭了。\n\n远处传来一声咳嗽。\n"
        data = dict(mode="existing", text=passage, emotion="不安")
        result = story.check_story(data)
        self.assertEqual(result["chars"], len("灯忽然灭了。远处传来一声咳嗽。"))
        self.assertEqual(data["text"], passage)
        self.assertNotIn("text", result)
        data.update(mode="novel", sections=[dict(event="灯灭", emotion="惊觉", end="一声咳嗽")])
        self.assertEqual(story.check_story(data)["sections"], 1)
        del data["sections"][0]["end"]
        with self.assertRaisesRegex(ValueError, "end"):
            story.check_story(data)

    def test_story_rejects_blank_material_and_ambiguous_names(self):
        for data in (None, [], {}, dict(self.story, mode="film"), dict(self.story, text="  "),
                     dict(self.story, emotion="待填"), dict(self.story, keep=[""]),
                     dict(self.story, characters=["小雨"]), dict(self.story, characters=None),
                     dict(self.story, characters=self.story["characters"] * 2)):
            with self.subTest(data=data), self.assertRaises(ValueError):
                story.check_story(data)

    def test_lines_use_local_starts_and_preserve_a_quiet_tail(self):
        beat = self.script["beats"][-1]
        beat["lines"] = [dict(self.line, at=6),
                         dict(self.line, speaker="外婆", text="嗯。", reading="低声", frames=24)]
        plan = story.check_script(dict(self.script, frames=168), self.story)
        last = plan["beats"][-1]
        self.assertEqual((last["speech_frames"], last["hold"], last["free_frames"]), (42, 12, 6))
        for bad in (dict(at=23), dict(at=25), dict(frames=25), dict(reading=""), dict(text=" ")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                change = copy.deepcopy(self.script)
                change["beats"][-1]["lines"][1].update(bad)
                story.check_script(change)

    def test_original_script_can_enter_directly_and_spoken_text_is_ordered(self):
        self.script.update(text="小雨望向桌面。小雨：给我的？\n外婆：嗯。")
        beats = self.script["beats"]
        del beats[0]["lines"]
        beats[1]["lines"] = [self.line]
        beats[2]["lines"] = [dict(self.line, speaker="外婆", text="嗯。")]
        self.assertEqual(story.check_script(self.script)["beats"][0]["lines"], [])
        for source in ("外婆：嗯。小雨：给我的？", "小雨：给你。外婆：嗯。", ""):
            with self.subTest(source=source), self.assertRaises(ValueError):
                story.check_script(dict(self.script, text=source))
        beats[2]["lines"] = [self.line]
        with self.assertRaisesRegex(ValueError, "原文"):
            story.check_script(self.script)

    def test_cast_is_respected_if_supplied(self):
        beat = self.script["beats"][1]
        beat["lines"] = [dict(self.line, speaker="旁白")]
        story.check_script(self.script, self.story)
        beat["lines"][0]["speaker"] = "小雪"
        with self.assertRaisesRegex(ValueError, "说话人"):
            story.check_script(self.script, self.story)
        beat.update(lines=[], actor="小雪")
        with self.assertRaisesRegex(ValueError, "发起者"):
            story.check_script(self.script, self.story)

    def test_rejects_invalid_identifiers_frames_and_empty_beats(self):
        for data in (None, [], {}, dict(beats=[]), dict(beats=[None]), dict(self.script, frames=167),
                     dict(self.script, fps=30), dict(self.script, beats=self.script["beats"] * 2)):
            with self.subTest(data=data), self.assertRaises(ValueError):
                story.check_script(data)
        for patch in (dict(id=" "), dict(id=" B01"), dict(action="TODO"), dict(cause=""),
                      dict(result=None), dict(frames=True), dict(frames=0), dict(frames=2.5),
                      dict(hold=-1), dict(hold=49), dict(lines={}), dict(lines=[None]),
                      dict(lines=[dict(self.line, frames=False)]), dict(lines=[dict(self.line, at=-1)])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                story.check_script(dict(beats=[dict(self.script["beats"][0], **patch)]))
