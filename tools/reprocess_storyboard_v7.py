#!/usr/bin/env python3
"""Upgrade the two registered storyboard deliveries to the Seedance v7 contract."""

from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "任务" / "storyboard"
DATE = "2026-12-03"
REQUIRED = "无水印无logo无文字无字幕无背景音乐"

TODAY_TASK = TASKS / "t-20261201-140008-acd210b8"
TODAY_OUT = TODAY_TASK / "results" / "今天也值得庆祝-AI分镜"
TODAY_ASSETS_ID = "t-20261202-004959-4a407cc6"
TODAY_KEYFRAMES_ID = "t-20261202-065132-8865f95e"
TODAY_ASSETS_RESULT = ROOT / "任务" / "storyboard-assets" / TODAY_ASSETS_ID / "results" / "今天也值得庆祝-视觉素材"
TODAY_KEYFRAMES_RESULT = ROOT / "任务" / "storyboard-keyframes" / TODAY_KEYFRAMES_ID / "results" / "今天也值得庆祝-分镜关键帧"

SPECIAL_TASK = TASKS / "t-20261201-140105-4d259918"
SPECIAL_OUT = SPECIAL_TASK / "results" / "特别行动组禁止说实话-AI分镜"


TODAY_EDIT_ROLES = {
    "SHOT-001": "establishing", "SHOT-002": "dialogue", "SHOT-003": "dialogue",
    "SHOT-004": "action_contact", "SHOT-005": "dialogue", "SHOT-006": "dialogue",
    "SHOT-007": "punchline", "SHOT-008": "dialogue", "SHOT-009": "action_result",
    "SHOT-010": "dialogue", "SHOT-011": "dialogue", "SHOT-012": "reaction",
    "SHOT-013": "punchline",
}

TODAY_END_STATES = {
    "SHOT-001": "艾尔妲右手仍扶门把，空白金色纸带搭在右肩，视线停在纸带上",
    "SHOT-002": "林德薇恩扶着椅背看向门口，德蕾琪娜端稳三只汤碗站定",
    "SHOT-003": "艾尔妲看着林德薇恩短暂停顿，德蕾琪娜端碗闭口观察两人",
    "SHOT-004": "工作终端屏幕朝下留在低桌，三姐妹朝厨房方向移动",
    "SHOT-005": "林德薇恩把厨刀和砧板护在身前，艾尔妲伸出的手停在操作台外侧",
    "SHOT-006": "艾尔妲抱稳洗菜篮看向林德薇恩，林德薇恩护住砧板，德蕾琪娜站在两人右侧",
    "SHOT-007": "胡萝卜段被夹回砧板，德蕾琪娜的夹子停在胡萝卜上方，林德薇恩看向她",
    "SHOT-008": "艾尔妲双手回到水槽继续洗菜，工作终端仍屏幕朝下留在客厅低桌",
    "SHOT-009": "空白金色纸带被艾尔妲压正贴在门框，三姐妹视线转向冒热气的汤锅",
    "SHOT-010": "三姐妹围坐餐桌，艾尔妲看向林德薇恩等待答案，蛋糕与三套餐具保持原位",
    "SHOT-011": "德蕾琪娜把汤碗推到艾尔妲面前，三姐妹视线在餐桌中央汇合",
    "SHOT-012": "艾尔妲的手从工作终端旁移开并收回桌边，终端保持反扣",
    "SHOT-013": "空白金色纸带被压正贴在门框，艾尔妲转身朝餐桌迈步",
}

TODAY_SEQUENCES = {
    "SHOT-001": "起始时金属门向内打开，艾尔妲迈进玄关；随后门框上的空白金色纸带松脱并落到她右肩；最终，{end_state}",
    "SHOT-002": "起始时林德薇恩看一眼歪斜纸带后看向门口，说{它本来就是斜的。}；随后德蕾琪娜端着三只汤碗走出厨房，说{欢迎回家。}；最终，{end_state}",
    "SHOT-003": "起始时艾尔妲扫过纸带、汤碗和低桌，问{家里出什么事了？}；随后林德薇恩抱臂看向艾尔妲，反问{非得出事才能庆祝？}；最终，{end_state}",
    "SHOT-004": "起始时艾尔妲抬起工作终端，说{还差五分钟。}；随后林德薇恩抽走终端并反扣在低桌，德蕾琪娜挡住去路说{今晚的任务是不工作。}；艾尔妲问{谁批准的？}，林德薇恩回答{反对票无效。}；最终，{end_state}",
    "SHOT-005": "起始时林德薇恩在砧板前调整胡萝卜和厨刀；随后艾尔妲卷起袖口向刀柄伸手，说{刀给我。}；林德薇恩把砧板和刀护到身前，回答{这是我的任务。}；最终，{end_state}",
    "SHOT-006": "起始时德蕾琪娜把洗菜篮递给艾尔妲，说{姐姐负责洗菜。}；随后艾尔妲接住篮子并检查砧板上的胡萝卜段，抬眼问林德薇恩{这叫切菜？}；最终，{end_state}",
    "SHOT-007": "起始时林德薇恩落刀，一小截胡萝卜弹入蘑菇篮；随后她看向篮子说{它申请换组。}；德蕾琪娜用夹子把胡萝卜夹回，回答{驳回申请。}；最终，{end_state}",
    "SHOT-008": "起始时艾尔妲在水槽洗菜，随后伸手指向客厅终端，说{终端先还我。}；林德薇恩挡住去路说{洗菜不能加班。}，德蕾琪娜补充{流程里没有这一项。}；最终，{end_state}",
    "SHOT-009": "起始时艾尔妲尝一口汤，德蕾琪娜说{批准。}；随后艾尔妲走到门框修正纸带，林德薇恩提醒{不许拆。}，艾尔妲回答{我只负责维修。}；最终，{end_state}",
    "SHOT-010": "起始时三姐妹在餐桌坐定，艾尔妲问{所以，庆祝什么？}；随后林德薇恩看向她回答{我十二分钟前到家。}；最终，{end_state}",
    "SHOT-011": "起始时德蕾琪娜把汤推向艾尔妲，说{你也回来了。}；艾尔妲问{就因为这个？}；德蕾琪娜回答{三个人都回来了。}，林德薇恩补充{而且汤还热着。}；最终，{end_state}",
    "SHOT-012": "起始时艾尔妲的手停在反扣的工作终端旁；随后她看向两位妹妹和桌上的热汤，手指放松并主动移开；最终，{end_state}",
    "SHOT-013": "起始时林德薇恩从餐桌方向喊{姐姐，汤要凉了。}；随后艾尔妲压紧门框上的空白金色纸带，回头回答{来了。}；最终，{end_state}",
}

TODAY_DIALOGUE_META = {
    "SHOT-002": [("艾尔妲", "画外门口的艾尔妲"), ("艾尔妲", "画外门口的艾尔妲")],
    "SHOT-003": [("林德薇恩", "画面中央的林德薇恩"), ("艾尔妲", "画面左侧的艾尔妲")],
    "SHOT-004": [("林德薇恩", "画面中央的林德薇恩"), ("艾尔妲", "画面左侧的艾尔妲"), ("林德薇恩与德蕾琪娜", "画面中央与右侧的两位妹妹"), ("艾尔妲", "画面左侧的艾尔妲")],
    "SHOT-005": [("林德薇恩", "操作台内侧的林德薇恩"), ("艾尔妲", "操作台外侧的艾尔妲")],
    "SHOT-006": [("艾尔妲", "画面中央的艾尔妲"), ("林德薇恩", "画面左侧的林德薇恩")],
    "SHOT-007": [("德蕾琪娜", "画面右侧的德蕾琪娜"), ("林德薇恩", "画面左侧的林德薇恩")],
    "SHOT-008": [("林德薇恩与德蕾琪娜", "画面右后方的两位妹妹"), ("艾尔妲", "水槽前的艾尔妲"), ("艾尔妲", "水槽前的艾尔妲")],
    "SHOT-009": [("艾尔妲", "画面中央的艾尔妲"), ("艾尔妲", "门框旁的艾尔妲"), ("林德薇恩与德蕾琪娜", "厨房内的两位妹妹")],
    "SHOT-010": [("林德薇恩与德蕾琪娜", "餐桌对面的两位妹妹"), ("艾尔妲", "餐桌另一侧的艾尔妲")],
    "SHOT-011": [("艾尔妲", "餐桌对面的艾尔妲"), ("德蕾琪娜", "餐桌一侧的德蕾琪娜"), ("艾尔妲", "餐桌对面的艾尔妲"), ("艾尔妲与德蕾琪娜", "餐桌旁的两位姐妹")],
    "SHOT-013": [("艾尔妲", "门框旁的艾尔妲"), ("林德薇恩", "餐桌方向的林德薇恩")],
}

TODAY_DYNAMIC_PROPS = {
    "SHOT-001": {"C01"}, "SHOT-002": {"C04"}, "SHOT-003": {"C04"},
    "SHOT-004": {"C02"}, "SHOT-005": {"C03"}, "SHOT-006": {"C03"},
    "SHOT-007": {"C03"}, "SHOT-008": {"C02", "C03"}, "SHOT-009": {"C01", "C03"},
    "SHOT-010": {"C04"}, "SHOT-011": {"C04"}, "SHOT-012": {"C02"},
    "SHOT-013": {"C01", "C04"},
}

SPECIAL_END_STATES = {
    "SHOT-001": "赛斯把提示牌举在胸前，摄影机红灯保持亮起",
    "SHOT-002": "赛斯继续举牌直视摄影机，口型在台词末尾闭合",
    "SHOT-003": "提示牌警示面朝向摄影机，赛斯双手仍握住牌柄",
    "SHOT-004": "赛斯露出紫色眼睛直视摄影机，墨镜停在鼻梁下方",
    "SHOT-005": "耳机落在控制台上，宣传科人员的手离开耳机",
    "SHOT-006": "宣传科人员视线停在赛斯脸上，赛斯仍举牌闭口",
    "SHOT-007": "朱鸢举手停在肩侧，视线落向画外宣传科人员",
    "SHOT-008": "朱鸢保持三根手指竖起，视线指向画外宣传科人员",
    "SHOT-009": "朱鸢的三根手指保持清楚分开并占据画面焦点",
    "SHOT-010": "宣传科人员双手摊开停在身侧，视线指向画外朱鸢和赛斯",
    "SHOT-011": "青衣端稳保温杯，视线停在画外赛斯与朱鸢之间",
    "SHOT-012": "赛斯仍举着提示牌，朱鸢放下手指，两人闭口对视",
    "SHOT-013": "场记板保持合拢，宣传科人员的手压在板边",
    "SHOT-014": "手机仍在桌面震动，抽象来电图标保持亮起",
    "SHOT-015": "青衣拿稳手机，另一只手的两根手指停在摄影机方向",
    "SHOT-016": "青衣越过手机看向录制红灯，嘴角保持克制",
    "SHOT-017": "青衣闭口看着手机录音区域，免提通话保持接通",
    "SHOT-018": "青衣肩背弯低，手机靠近嘴边，无助表情保持成立",
    "SHOT-019": "手机停在前景，青衣闭口侧脸朝向免提声源",
    "SHOT-020": "红色警示面朝向电话方向，赛斯双手握住提示牌",
    "SHOT-021": "朱鸢按住牌柄，赛斯停止抬牌，两人保持对视",
    "SHOT-022": "青衣把手机靠近嘴边，视线落在免提通话界面",
    "SHOT-023": "手机通话界面保持亮起，免提仍在通话状态",
    "SHOT-024": "青衣的杯盖停在门口方向，手机保持免提接通",
    "SHOT-025": "道具箱保持打开，赛斯怀中抱稳正好三盆塑料番茄",
    "SHOT-026": "正好三盆塑料番茄等距落在门前，赛斯双手离开花盆",
    "SHOT-027": "朱鸢俯身停在青衣身侧，视线指向青衣",
    "SHOT-028": "青衣平静举杯，视线停在朱鸢脸上",
    "SHOT-029": "朱鸢身体微微前倾，视线停在青衣脸上",
    "SHOT-030": "青衣的杯盖停在半空，嘴角保持极轻上扬",
    "SHOT-031": "焦点停在朱鸢短暂停顿的眼神上",
    "SHOT-032": "手机录音图标保持亮起，青衣的手指离开屏幕",
    "SHOT-033": "废剧本完全进入牛皮纸信封，青衣按住信封开口",
    "SHOT-034": "青衣从桌面抬眼看向画外众人，保温杯留在手边",
    "SHOT-035": "门把手停止震动，金属门保持关闭",
    "SHOT-036": "金属门保持打开，赛斯站在门内，取款人停在走廊",
    "SHOT-037": "取款人的视线从三盆番茄移到赛斯假金链上",
    "SHOT-038": "取款人摊开的黑手套停在身前，视线指向画外赛斯",
    "SHOT-039": "赛斯猫耳微竖，侧头看向画外取款人",
    "SHOT-040": "取款人进入棚内，赛斯让到门侧并回头看他",
    "SHOT-041": "取款人停在长桌前，赛斯留在后方门口位置",
    "SHOT-042": "牛皮纸信封被取款人的黑手套抓紧并离开桌面",
    "SHOT-043": "赛斯举着空白提示牌直视画外取款人",
    "SHOT-044": "取款人夹住信封并停下挥手动作，视线指向画外赛斯",
    "SHOT-045": "赛斯举牌的手停在半空，猫耳完全竖直",
    "SHOT-046": "赛斯从墨镜上缘露出紫色眼睛，视线锁定画外取款人",
    "SHOT-047": "取款人抱紧信封翻白眼，视线仍朝向画外赛斯",
    "SHOT-048": "朱鸢左手扣住取款人手腕，赛斯停在两人后方",
    "SHOT-049": "朱鸢保持扣腕，取款人的信封仍由另一只手抱住",
    "SHOT-050": "取款人用另一只手抱紧信封，视线指向画外朱鸢",
    "SHOT-051": "取款人停住反问，视线锁定画外朱鸢",
    "SHOT-052": "赛斯完全摘下墨镜回头看青衣，青衣把保温杯压在桌面",
    "SHOT-053": "赛斯完全摘下墨镜，猫耳竖起，视线指向画外取款人",
    "SHOT-054": "取款人抱着信封僵在原地，视线在画外治安官之间移动",
    "SHOT-055": "焦点停在取款人惊恐的眼睛上，红色录制灯仍在前景亮起",
    "SHOT-056": "朱鸢左手扣住取款人右腕，右手证件色块朝向他",
    "SHOT-057": "取款人被控制在低矮沙发旁，朱鸢保持规范扣腕姿势",
    "SHOT-058": "朱鸢保持控制姿势，取款人停止挣扎并闭口配合",
    "SHOT-059": "牛皮纸信封落在地面，废剧本纸张散开并停止滑动",
    "SHOT-060": "青衣低头看着散开的纸张，保温杯稳稳留在手中",
    "SHOT-061": "监视器播放游标停在抓捕画面上",
    "SHOT-062": "宣传科人员坐在键盘前，青衣与赛斯分站两侧，朱鸢停在门内",
    "SHOT-063": "宣传科人员轻轻点头，视线停在监视器画面上",
    "SHOT-064": "三条空白身份栏完整停留在监视器上",
    "SHOT-065": "赛斯摘下墨镜指向监视器，委屈视线停在画外宣传科人员和青衣之间",
    "SHOT-066": "青衣喝完一口水放低保温杯，平静看向画外赛斯",
    "SHOT-067": "赛斯指着监视器停下抗议动作，视线锁定画外宣传科人员",
    "SHOT-068": "新增的宽空白身份栏停留在监视器底部，宣传科人员的手离开回车键",
    "SHOT-069": "赛斯僵住直视监视器，青衣在后景喝水，宣传科人员停在键盘前",
}

SPECIAL_DIALOGUE_META = {
    "SHOT-002": ("摄影机", "镜头正前方"), "SHOT-004": ("摄影机", "镜头正前方"),
    "SHOT-006": ("赛斯", "画面内赛斯"), "SHOT-007": ("宣传科人员", "画外宣传科人员"),
    "SHOT-008": ("宣传科人员", "画外宣传科人员"), "SHOT-010": ("朱鸢与赛斯", "画外朱鸢与赛斯"),
    "SHOT-011": ("赛斯与朱鸢", "画外赛斯与朱鸢"), "SHOT-013": ("现场众人", "画外现场众人"),
    "SHOT-016": ("现场众人", "画外现场众人"), "SHOT-017": ("青衣", "手机免提声源指向青衣"),
    "SHOT-018": ("手机免提中的电话男声", "画面内手机"), "SHOT-019": ("青衣", "手机免提声源指向青衣"),
    "SHOT-022": ("手机免提中的电话男声", "画面内手机"), "SHOT-023": ("青衣", "手机免提声源指向青衣"),
    "SHOT-024": ("手机免提中的电话男声", "画面内手机"), "SHOT-027": ("青衣", "画面内青衣"),
    "SHOT-028": ("朱鸢", "画面内朱鸢"), "SHOT-029": ("青衣", "画外青衣"),
    "SHOT-030": ("朱鸢", "画外朱鸢"), "SHOT-033": ("青衣", "手机免提声源指向青衣"),
    "SHOT-034": ("现场众人", "画外现场众人"), "SHOT-038": ("赛斯", "画外赛斯"),
    "SHOT-039": ("取款人", "画外取款人"), "SHOT-042": ("赛斯", "画外赛斯"),
    "SHOT-043": ("取款人", "画外取款人"), "SHOT-044": ("赛斯", "画外赛斯"),
    "SHOT-046": ("取款人", "画外取款人"), "SHOT-047": ("赛斯", "画外赛斯"),
    "SHOT-049": ("取款人", "画面内取款人"), "SHOT-050": ("朱鸢", "画外朱鸢"),
    "SHOT-051": ("朱鸢", "画外朱鸢"), "SHOT-053": ("取款人", "画外取款人"),
    "SHOT-054": ("赛斯与朱鸢", "画外赛斯与朱鸢"), "SHOT-056": ("取款人", "画面内取款人"),
    "SHOT-058": ("取款人", "画面内取款人"), "SHOT-060": ("现场众人", "画外现场众人"),
    "SHOT-063": ("青衣、赛斯与朱鸢", "画外青衣、赛斯与朱鸢"),
    "SHOT-065": ("宣传科人员与青衣", "画外宣传科人员与青衣"),
    "SHOT-066": ("赛斯", "画外赛斯"), "SHOT-067": ("宣传科人员", "画外宣传科人员"),
}


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def archive(task_root: Path, out_dir: Path, names: list[str], label: str) -> None:
    target = task_root / "revisions" / label
    target.mkdir(parents=True, exist_ok=True)
    for name in names:
        source = out_dir / name
        if source.is_file():
            shutil.copy2(source, target / name)
    for name in ("brief.md", "task.json"):
        source = task_root / name
        if source.is_file():
            shutil.copy2(source, target / name)


def append_once(path: Path, marker: str, block: str) -> None:
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if marker in text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n\n" + block.strip() + "\n", encoding="utf-8")


def parse_dialogue(line: str) -> tuple[str, str]:
    speaker, text = line.split("：", 1)
    return speaker.strip(), text.strip()


def cast_line(in_frame: list[str]) -> str:
    if not in_frame:
        return "画面无人物。"
    if len(in_frame) == 1:
        return f"画面仅出现{in_frame[0]}，人物位置沿用图片1。"
    names = "、".join(in_frame)
    return f"画面仅出现{names}，每人只出现一次；所有人物左右与前后位置严格沿用图片1，不交换站位。"


def material_line(inputs: list[dict]) -> str:
    parts = []
    for entry in inputs:
        parts.append(f"{entry['slot']}{entry['role']}")
    return "素材职责：" + "；".join(parts) + "。"


def audio_line(cues: list[dict], sfx: list[str]) -> str:
    parts: list[str] = []
    for cue in cues:
        if cue.get("visible") is False:
            parts.append(
                f"{cue['source']}传出{cue['speaker']}对白{{{cue['text']}}}，画面内人物闭口并看向声源"
            )
        else:
            parts.append(
                f"{cue['speaker']}看向{cue['addressee']}说{{{cue['text']}}}，只有{cue['speaker']}产生口型，其他可见人物闭口"
            )
    if cues:
        parts.append("对白后期配音，本镜只生成口型与现场音，不生成角色对白声音")
    parts.extend(f"<{value}>" for value in sfx)
    return "声音：" + "；".join(parts) + "。" if parts else ""


def stability_line(shot: dict) -> str:
    role = shot.get("edit_role")
    count = len(shot.get("in_frame") or [])
    if role in {"action_contact", "action_result"}:
        return "稳定性：保持人物左右与前后站位、接触手、受力方向、双手结构、道具归属和最终落点稳定。"
    if not count:
        return "稳定性：保持道具数量、结构、运动轨迹、最终落点和场景固定物稳定。"
    if role in {"dialogue", "punchline"}:
        return "稳定性：保持人物身份、脸部、服装、视线和口型归属稳定，非说话人物闭口。"
    if role == "insert":
        return "稳定性：保持手部与道具接触关系、道具数量、结构和空间位置稳定。"
    return "稳定性：保持人物身份、脸部、服装、人物数量、视线对象和空间方向稳定。"


def make_prompt(shot: dict, sequence: str) -> str:
    pieces = [
        material_line(shot["seedance_inputs"]),
        "横屏都市科幻二次元赛璐璐动画。",
        cast_line(shot["in_frame"]),
        sequence.rstrip("。") + "。",
        f"镜头只做{shot['camera']}，本镜不切镜。",
    ]
    audio = audio_line(shot["dialogue_cues"], shot.get("sfx") or [])
    if audio:
        pieces.append(audio)
    pieces.extend([stability_line(shot), REQUIRED + "。"])
    return "".join(pieces)


def normalize_today_inputs(shot_id: str, characters: list[str], references: list[dict]) -> list[dict]:
    character_ids = {"艾尔妲": "A01", "林德薇恩": "A02", "德蕾琪娜": "A03"}
    wanted = {character_ids[name] for name in characters}
    wanted.update(TODAY_DYNAMIC_PROPS[shot_id])
    inputs = [{
        "slot": "图片1",
        "source_type": "shot_keyframe",
        "source_id": shot_id,
        "role": "作为本镜首帧，保持构图、机位、人物站位、动作起点、光线与空间方向",
        "is_first_frame": True,
        "path": f"../../../../storyboard-keyframes/{TODAY_KEYFRAMES_ID}/results/今天也值得庆祝-分镜关键帧/assets/keyframes/{shot_id}.png",
    }]
    selected = [item for item in references if item["id"] in wanted]
    for index, item in enumerate(selected, start=2):
        inputs.append({
            "slot": f"图片{index}",
            "source_type": "asset",
            "source_id": item["id"],
            "role": "只" + item["role"] + "，不改变图片1的姿势、构图与站位",
            "is_first_frame": False,
            "path": item["path"],
        })
    return inputs


def upgrade_today() -> None:
    archive(
        TODAY_TASK, TODAY_OUT,
        ["production-brief.md", "shot-list.json", "storyboard.html", "validation-report.json"],
        f"{DATE}-before-seedance-v7",
    )
    data = load_json(TODAY_OUT / "shot-list.json")
    keyframes = load_json(TODAY_KEYFRAMES_RESULT / "keyframe-generation.json")
    keyframe_by_source = {item["source_id"]: item for item in keyframes["shots"]}
    data["schema_version"] = 3
    data["spec"].update({
        "seedance_prompt_contract": "event-sequence-v1",
        "video_prompt_timing_mode": "generation-setting",
        "dialogue_audio_strategy": "post-dub",
        "animation_pacing": {
            "profile": "legacy-long-take-animation",
            "target_shots_per_minute": 6,
            "max_average_shot_seconds": 10,
            "max_hold_seconds": 12,
            "max_dialogue_lines_per_shot": 4,
            "require_edit_role": True,
        },
    })
    for index, shot in enumerate(data["shots"], start=1):
        old_id = shot["id"]
        shot_id = f"SHOT-{index:03d}"
        shot["legacy_id"] = old_id
        shot["id"] = shot_id
        shot["edit_role"] = TODAY_EDIT_ROLES[shot_id]
        shot["in_frame"] = list(shot.get("characters") or [])
        shot["end_state"] = TODAY_END_STATES[shot_id]
        meta = TODAY_DIALOGUE_META.get(shot_id, [])
        if len(meta) != len(shot.get("dialogue") or []):
            raise ValueError(f"{shot_id}: dialogue metadata count mismatch")
        cues = []
        for line, (addressee, eyeline) in zip(shot.get("dialogue") or [], meta):
            speaker, text = parse_dialogue(line)
            cues.append({
                "speaker": speaker, "text": text, "source": "现场人物", "visible": True,
                "addressee": addressee, "eyeline": eyeline,
            })
        shot["dialogue_cues"] = cues
        frame = keyframe_by_source[old_id]
        shot["seedance_inputs"] = normalize_today_inputs(shot_id, shot["in_frame"], frame["references"])
        # Dialogue text deliberately uses Chinese-style brace markers; only the
        # terminal-state token is templated here.
        sequence = TODAY_SEQUENCES[shot_id].replace("{end_state}", shot["end_state"])
        shot["video_prompt"] = make_prompt(shot, sequence)
    save_json(TODAY_OUT / "shot-list.json", data)

    all_assets: dict[str, dict] = {}
    shot_bindings = []
    for frame in keyframes["shots"]:
        for item in frame["references"]:
            if not re.fullmatch(r"[ABCD]\d{2}", item["id"]):
                continue
            all_assets.setdefault(item["id"], {
                "id": item["id"], "path": item["path"], "label": f"{item['id']} 正式选用图"
            })
        shot_bindings.append({
            "id": frame["id"],
            "path": f"../../../../storyboard-keyframes/{TODAY_KEYFRAMES_ID}/results/今天也值得庆祝-分镜关键帧/{frame['selected_file']}",
            "label": f"{frame['id']} 选用关键帧",
        })
    bindings = {
        "schema_version": 1,
        "source_tasks": {
            "storyboard_assets": {"id": TODAY_ASSETS_ID, "task_json": f"../../../../storyboard-assets/{TODAY_ASSETS_ID}/task.json"},
            "storyboard_keyframes": {"id": TODAY_KEYFRAMES_ID, "task_json": f"../../../../storyboard-keyframes/{TODAY_KEYFRAMES_ID}/task.json"},
        },
        "assets": [all_assets[key] for key in sorted(all_assets)],
        "shots": shot_bindings,
    }
    save_json(TODAY_OUT / "storyboard-image-bindings.json", bindings)
    append_once(TODAY_OUT / "production-brief.md", "2026-12-03 Seedance v7", f"""
## 2026-12-03 Seedance v7 重处理

- 本轮采用 `event-sequence-v1`，13 镜、128 秒、剧情、对白、三视图与正式关键帧保持不变。
- 正式视觉素材任务：`{TODAY_ASSETS_ID}`；正式关键帧任务：`{TODAY_KEYFRAMES_ID}`，两者均已完成并通过任务校验。
- Seedance 2.0 时长由生成参数控制，最终提示词不再写精确时间段；每镜新增 `in_frame`、具体 `end_state`、受话人与视线。
- 对白声音策略：`post-dub`。Seedance 只生成口型与现场音，角色对白统一后期配音。
- 13 镜旧版长镜结构作为既有制作约束保留，动画节奏档案登记为 `legacy-long-take-animation`。
""")
    append_once(TODAY_TASK / "brief.md", "Seedance v7 重处理", """
## Seedance v7 重处理

- 保留13镜既有镜头、时长、三视图与正式关键帧。
- 升级提示词、素材绑定、Seedance执行清单、HTML和联合校验；旧版归档到 `revisions/2026-12-03-before-seedance-v7/`。
""")
    (TODAY_OUT / "animation-design.md").write_text("""# 动画节奏与表演契约 ·《今天也值得庆祝》

- 成片形态：横屏都市科幻二次元日常短片；保留既有 13 镜、128 秒长镜结构。
- 空间轴线：玄关—客厅—厨房开口保持同一方向；厨房操作台内外、餐桌三人座位沿正式关键帧锁定。
- 常态表演：眼神、停顿、小幅手势、端碗、洗菜、推汤和纸带修正；不使用无动机的大幅推拉摇移。
- 多人物镜：准确列出人物，每人只出现一次，左右与前后位置沿图片1，不交换站位。
- 固定/静止镜：由流水、蒸汽、手指放松、终端焦点和纸带轻动提供局部微动作；停顿服务家庭关系与笑点。
- 对白声音：`post-dub`，模型只生成口型与现场音。

## 2026-12-03 人工快扫

三场空间关系、道具状态、人物视线和具体结束状态已按镜序复核；13 镜事实与正式关键帧保持一致。
""", encoding="utf-8")


ACTION_RE = re.compile(
    r"\d+(?:\.\d+)?-\d+(?:\.\d+)?秒，从图片1的状态开始，(.*?)(?:，动作结束后自然停在结果姿态。|。镜头只做)",
    flags=re.S,
)


def upgrade_special() -> None:
    archive(
        SPECIAL_TASK, SPECIAL_OUT,
        ["production-brief.md", "animation-design.md", "shot-list.json", "seedance-execution.json", "storyboard.html", "validation-report.json"],
        f"{DATE}-before-seedance-v7",
    )
    data = load_json(SPECIAL_OUT / "shot-list.json")
    data["spec"].update({
        "seedance_prompt_contract": "event-sequence-v1",
        "video_prompt_timing_mode": "generation-setting",
        "dialogue_audio_strategy": "post-dub",
    })
    for shot in data["shots"]:
        shot_id = shot["id"]
        shot["in_frame"] = list(shot.get("characters") or [])
        shot["end_state"] = SPECIAL_END_STATES[shot_id]
        match = ACTION_RE.search(shot["video_prompt"])
        if not match:
            raise ValueError(f"{shot_id}: cannot extract prior action")
        action = match.group(1).strip().rstrip("，。")
        meta = SPECIAL_DIALOGUE_META.get(shot_id)
        for cue in shot.get("dialogue_cues") or []:
            if meta is None:
                raise ValueError(f"{shot_id}: missing dialogue metadata")
            cue["addressee"], cue["eyeline"] = meta
        sequence = f"起始状态沿用图片1；随后，{action}；最终，{shot['end_state']}"
        shot["video_prompt"] = make_prompt(shot, sequence)
    save_json(SPECIAL_OUT / "shot-list.json", data)
    append_once(SPECIAL_OUT / "production-brief.md", "2026-12-03 Seedance v7", """
## 2026-12-03 Seedance v7 重处理

- 本轮采用 `event-sequence-v1`；69 镜、180 秒、剧情、对白、三视图与正式关键帧保持不变。
- Seedance 2.0 时长由生成参数控制，最终提示词不再写精确时间段；每镜新增 `in_frame`、具体 `end_state`、受话人与视线。
- 多人物镜增加准确名单、每人只出现一次和图片1站位锁；固定与插入镜保留停顿价值或局部微动作。
- 对白声音策略：`post-dub`。Seedance 只生成口型与现场音，角色对白统一后期配音。
""")
    append_once(SPECIAL_TASK / "brief.md", "2026-12-03 Seedance v7 重处理", """
## 2026-12-03 Seedance v7 重处理

- 保留69镜既有镜头、时长、三视图与正式关键帧。
- 升级提示词、Seedance执行清单、HTML和联合校验；旧版归档到 `revisions/2026-12-03-before-seedance-v7/`。
""")
    append_once(SPECIAL_OUT / "animation-design.md", "2026-12-03 Seedance v7 人工快扫", """
## 2026-12-03 Seedance v7 人工快扫

- 69 镜全部改为事件顺序表达，不使用精确时间段；具体结束状态与正式关键帧、动作阶段一致。
- 多人物镜登记准确名单、每人只出现一次和图片1站位锁；可见对白补齐受话人和视线。
- 电话男声继续明确来自手机免提；画面人物闭口。所有角色对白改为 `post-dub`，模型只生成口型与现场音。
- 固定和插入镜保留信息停顿；手机震动、录音图标、门把手、纸张、游标和回车等局部运动承担画面活性。
""")


def build_execution(out_dir: Path) -> None:
    data = load_json(out_dir / "shot-list.json")
    payload = {
        "schema_version": 1,
        "title": data["title"],
        "video_model": data["spec"]["video_model"],
        "seedance_prompt_contract": data["spec"]["seedance_prompt_contract"],
        "dialogue_audio_strategy": data["spec"]["dialogue_audio_strategy"],
        "input_order_rule": "图片1为本镜正式关键帧和首帧；其余素材按登记顺序只承担单一职责",
        "shots": [],
    }
    for shot in data["shots"]:
        payload["shots"].append({
            "id": shot["id"],
            "inputs": shot["seedance_inputs"],
            "dialogue_cues": shot["dialogue_cues"],
            "video_prompt": shot["video_prompt"],
        })
    save_json(out_dir / "seedance-execution.json", payload)


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def build_html(out_dir: Path) -> None:
    data = load_json(out_dir / "shot-list.json")
    bindings = load_json(out_dir / "storyboard-image-bindings.json")
    asset_text = (out_dir / "asset-prompts.md").read_text(encoding="utf-8")
    shots = data["shots"]
    total = sum(float(item["duration_seconds"]) for item in shots)
    asset_cards = []
    for item in bindings["assets"]:
        asset_cards.append(
            f'<figure class="asset-card"><div class="asset-visual" data-asset-id="{esc(item["id"])}">'
            f'<!-- EMBED_ASSET:{esc(item["id"])}:START --><!-- EMBED_ASSET:{esc(item["id"])}:END -->'
            f'</div><figcaption>{esc(item.get("label") or item["id"])}</figcaption></figure>'
        )
    rows = []
    cards = []
    for shot in shots:
        sid = shot["id"]
        duration = shot["duration_seconds"]
        dialogue = shot.get("dialogue") or []
        sfx = shot.get("sfx") or []
        input_lines = [
            f"{entry['slot']}｜{entry['source_id']}｜{entry['role']}｜{entry['path']}"
            for entry in shot["seedance_inputs"]
        ]
        rows.append(
            f'<tr><td><a href="#{esc(sid.lower())}">{esc(sid)}</a></td><td>{esc(shot["scene"])}</td>'
            f'<td>{esc(duration)}秒</td><td>{esc(shot["framing"])} / {esc(shot["camera"])}</td><td>{esc(shot["beat"])}</td></tr>'
        )
        facts = (
            f'<div><b>出镜</b><span>{esc("、".join(shot["in_frame"]) or "无人物")}</span></div>'
            f'<div><b>结束状态</b><span>{esc(shot["end_state"])}</span></div>'
            f'<div><b>对白</b><span>{"<br>".join(esc(x) for x in dialogue) if dialogue else "—"}</span></div>'
            f'<div><b>音效</b><span>{"<br>".join(esc(x) for x in sfx) if sfx else "—"}</span></div>'
        )
        cards.append(f'''<article class="shot" id="{esc(sid.lower())}" data-duration="{esc(duration)}">
<header><strong>{esc(sid)}</strong><span>{esc(duration)}秒</span></header><h3>{esc(shot["beat"])}</h3>
<div class="facts">{facts}</div>
<div class="shot-visual" data-shot-id="{esc(sid)}"><!-- EMBED_SHOT:{esc(sid)}:START --><!-- EMBED_SHOT:{esc(sid)}:END --></div>
<section class="seedance-inputs prompt-block"><h4>Seedance 素材顺序与职责</h4><pre>{esc(chr(10).join(input_lines))}</pre></section>
<section class="image-prompt prompt-block"><h4>AI 生图提示词</h4><button type="button" onclick="copyPrompt(this)">复制</button><pre>{esc(shot["image_prompt"])}</pre></section>
<section class="video-prompt prompt-block"><h4>Seedance 2.0 视频提示词</h4><button type="button" onclick="copyPrompt(this)">复制</button><pre>{esc(shot["video_prompt"])}</pre></section>
<section class="dialogue-panel prompt-block" data-shot-id="{esc(sid)}"><h4>对白</h4><pre>{esc(chr(10).join(dialogue) if dialogue else "—")}</pre></section>
</article>''')
    document = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(data["title"])}｜AI制作分镜</title><style>
:root{{--bg:#f3f5f2;--card:#fff;--ink:#17202a;--muted:#64748b;--line:#d8e0dc;--teal:#126e65;--gold:#d99127}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 "Microsoft YaHei",system-ui,sans-serif}}.wrap{{width:min(1180px,calc(100% - 32px));margin:auto}}
.hero{{background:linear-gradient(125deg,#102d29,#176257);color:#fff;padding:48px 0;border-bottom:5px solid var(--gold)}}h1{{margin:0 0 10px}}main{{padding:28px 0 64px}}.panel,.shot{{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:22px;margin-bottom:22px}}.note{{background:#e5f3ef;border-left:4px solid var(--teal);padding:12px}}
table{{width:100%;border-collapse:collapse;min-width:760px}}th,td{{padding:9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}.table-wrap{{overflow:auto}}a{{color:var(--teal)}}.asset-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}.asset-card{{margin:0;border:1px solid var(--line);border-radius:12px;overflow:hidden}}.asset-card img,.shot-visual img{{display:block;width:100%;max-height:680px;object-fit:contain;background:#edf0ee}}figcaption{{padding:9px;font-weight:700}}
.shot header{{display:flex;justify-content:space-between}}.shot header span{{color:#8a5200}}.facts{{display:grid;grid-template-columns:1fr 1fr;border:1px solid var(--line);border-radius:10px;overflow:hidden}}.facts div{{padding:9px;background:#fafbfa;border-bottom:1px solid var(--line)}}.facts b{{display:block;color:var(--teal);font-size:12px}}.shot-visual{{margin:14px 0;border:1px solid var(--line);border-radius:12px;overflow:hidden}}.prompt-block{{border:1px solid var(--line);border-radius:10px;margin-top:12px;overflow:hidden}}.prompt-block h4{{margin:0;padding:9px 12px;background:#edf4f1}}pre{{white-space:pre-wrap;word-break:break-word;margin:0;padding:13px;background:#fbfcfb;font:13px/1.7 "Microsoft YaHei",sans-serif}}button{{float:right;margin:-37px 10px 0 0;border:0;border-radius:6px;background:var(--teal);color:#fff;padding:5px 11px;cursor:pointer}}
@media(max-width:720px){{.asset-grid,.facts{{grid-template-columns:1fr}}}}
</style></head><body><header class="hero"><div class="wrap"><h1>{esc(data["title"])}</h1><p>Seedance v7 制作包｜{len(shots)}镜｜总时长 {total:g} 秒｜event-sequence-v1｜post-dub</p></div></header><main class="wrap">
<section class="panel"><h2>制作规格</h2><p class="note">时长由生成参数控制；提示词采用起始—变化—具体结束状态。对白统一后期配音，模型只生成口型与现场音。</p><p><b>视觉风格：</b>{esc(data["spec"]["style"])}</p><p><b>来源：</b>{esc(data["source"])}</p></section>
<section class="panel"><h2>正式资产图</h2><div class="asset-grid">{''.join(asset_cards)}</div></section>
<section class="panel"><h2>资产提示词</h2><details><summary>展开完整资产提示词</summary><pre>{esc(asset_text)}</pre></details></section>
<section class="panel"><h2>镜头索引</h2><div class="table-wrap"><table><thead><tr><th>镜号</th><th>场次</th><th>时长</th><th>摄影</th><th>叙事拍</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>
{''.join(cards)}</main><script>async function copyPrompt(b){{const p=b.closest('.prompt-block').querySelector('pre');await navigator.clipboard.writeText(p.innerText);b.textContent='已复制';setTimeout(()=>b.textContent='复制',1000)}}</script></body></html>'''
    (out_dir / "storyboard.html").write_text(document, encoding="utf-8")


def append_delivery(task_root: Path, out_dir: Path, title: str) -> None:
    path = task_root / "results" / "AI分镜交付记录.md"
    append_once(path, "2026-12-03 Seedance v7", f"""
## 2026-12-03 Seedance v7

- 作品：{title}
- 合同：`event-sequence-v1`
- 声音：`post-dub`
- 提示词、素材绑定、`seedance-execution.json`、HTML 和联合校验已按 storyboard v7 重建。
- 旧版保存在 `revisions/2026-12-03-before-seedance-v7/`。
""")


def main() -> None:
    upgrade_today()
    upgrade_special()
    for task_root, out_dir, title in (
        (TODAY_TASK, TODAY_OUT, "今天也值得庆祝"),
        (SPECIAL_TASK, SPECIAL_OUT, "特别行动组禁止说实话"),
    ):
        build_execution(out_dir)
        build_html(out_dir)
        append_delivery(task_root, out_dir, title)
    print("upgraded storyboard tasks to v7")


if __name__ == "__main__":
    main()
