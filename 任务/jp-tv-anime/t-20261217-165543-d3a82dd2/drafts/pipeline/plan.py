"""《坐好，薇斯纳！》前两幕。按原片帧号分段，计划不代表放行。"""
from __future__ import annotations

import math

FPS = 24
N = FPS * 32
CANVAS = [2048, 1152]
MIX = "inputs/mix.wav"
DRY = "inputs/dialogue/dry.wav"
TIMING = "inputs/dialogue/timing.json"
PILOT = "S08"

LOOK = dict(
    model="作者给出的《锚刃旋游》预告。保持达妮卡的深青发、女仆头饰和手套，薇斯纳的金发、耳尖、薄翼。撞掌时两人一同切换至小身体、大头身。",
    line="正常画面用色线、分束尖发。Q版用简化的轮廓和更少的衣褶，避免正常五官与Q版身体交叠。",
    palette="低饱和雪蓝反光，茶色木质回廊，金发与深青发在动势中可分辨。",
    shadow="肤色以一层浅硬边投影为主，撞掌后保留发际与手掌接触处的阴影。",
    light="冬日下午的窗光。室内偏暖，窗侧轮廓亮，人物受光保持稳定。"
)
# 终帧、用意、布局、动作、出点、声音。上下段共用同一接点描述。
BEATS = [
    (52, "用偷糖小动作交代两人的相处方式。", "桌面近景，茶具在上，手从桌沿探入。",
     "注茶，银匙敲向第一只手，偷糖者缩回再试另一侧。",
     "糖碟边再有动静，达妮卡点名。", "注水声、银匙轻响，古典乐起。"),
    (154, "达妮卡早已识破，却不动声色。", "从桌面切到达妮卡，保留桌下对话对象的位置。",
     "达妮卡叫住薇斯纳，目光落向桌边，请她坐好等茶。",
     "要求坐好的话音刚落，薇斯纳想到主意。", "达妮卡的点名与长句清楚，留出等待反应的空隙。"),
    (259, "薇斯纳钻字眼，把答应变成恶作剧的开始。", "薇斯纳从凳子回看同伴，达妮卡的回应落在两句提问之间。",
     "歪头确认坐在凳上，等到应声后追问，眼神比笑容先泄露意图。",
     "薇斯纳问完第二句，达妮卡回味出不对劲。", "薇斯纳两次反问之间留一个短促的嗯。"),
    (320, "达妮卡的制止晚了一拍。", "达妮卡脸部和掠过桌沿的白布，风沿后续滑行方向吹。",
     "警觉、出声叫停，白布被掀起盖脸，桌边日常转成追逐。",
     "风声带出第一圈。", "慢半拍的等一下接强风，轻快节拍接管。"),
    (448, "薇斯纳真的坐住了，凳子却跑了。", "左进右出，翅膀、凳脚、桌布的运动方向彼此呼应。",
     "端坐连凳飞滑，拉长亲爱两字，达妮卡把布揭下，余风带动发梢。",
     "第一圈滑出，达妮卡准备盯下一圈。", "亲爱由远及近再远去，布料扑动和滑行声。"),
    (576, "从冷脸到悄悄掐表，给后续反转埋线索。", "过桌方向不变，第二圈回看同伴，插入怀表。",
     "薇斯纳回身送飞吻，达妮卡移眼、低头，拇指落到怀表。",
     "怀表按下，节奏一下加快。", "单字的拖音、飞吻、表钮清响。"),
    (690, "最夸张的一圈冲到掌心，撞停之前保持正常比例。", "低机位掠过凳脚，回到来向与掌心的连线。",
     "凳脚贴地过弯，火花带出加速，达妮卡伸掌迎住薇斯纳。",
     "冲势在掌心截住，F690 硬切Q版。", "热血加速、凳脚摩擦，达妮两字后停乐。"),
    (768, "用骤停和最后一个字收尾。", "Q版合镜，突出掌心压脸、脚和翅膀的余动，留出达妮卡眼神。",
     "脸颊压入手掌，腿仍扑腾，达妮卡平静地补上自己的名字。",
     "卡字落定，在两人的反应里收镜，保留续接第三幕的位置。", "撞击后让出静默，余动与卡字分开。"),
]
INTENT = {
    "d1": "点名，轻声压住对方再试的手。",
    "d2": "泡茶的时间轻轻带过，在要求坐好时加一点无奈。",
    "v1": "试探，问到凳子时抬一下尾音。",
    "d3": "毫无防备地简短应答。",
    "v2": "故作乖巧，抓住对方的字眼，再藏不住兴奋。",
    "d4": "意识到不妙，慢半拍制止。",
    "v3": "第一圈乘风拖长亲爱，注意滑过时的音量变化。",
    "v4": "第二圈轻巧挑高，给飞吻留气口。",
    "v5": "第三圈高速冲入，拖住妮，截在接触点前。",
    "d5": "压低收尾，和此前的喧闹形成落差。",
}
# 仅供音频到位前排练。录音就绪后使用实测的 start、end。
BLOCKING = [
    (2.2, 2.95, "薇斯纳。"), (3.2, 6.4, "茶还要泡两分钟。能不能老老实实坐一会儿？"),
    (6.7, 8.0, "坐在这张凳子上？"), (8.1, 8.45, "嗯。"), (8.55, 10.4, "屁股不离开就行？"),
    (11, 11.85, "……等一下。"), (14, 15.5, "亲——爱——"), (20.15, 21.2, "的——"),
    (26.85, 28.55, "达——妮——"), (30.65, 31.1, "卡。")
]
GAZE = [
    (50, 87, "达妮卡先看糖碟再看桌沿，点名时锁住薇斯纳。"),
    (87, 152, "长句里保持目光，不把语气演成训斥。"),
    (154, 196, "薇斯纳看凳子，再抬眼等达妮卡应声。"),
    (196, 253, "视线落回同伴，盯住她答应的瞬间，眼角先露笑。"),
    (259, 289, "达妮卡短暂停住，再抬眼制止。"),
    (346, 390, "第一圈坐直朝前，滑出后留达妮卡的反应。"),
    (469, 521, "第二圈回眼看同伴，飞吻有明确对象。"),
    (522, 573, "达妮卡先移眼到表盘再按表，动作尽量小。"),
    (634, 690, "薇斯纳看过弯方向，达妮卡看着她接近。"),
    (690, 765, "Q版接触后保留惊讶，达妮卡盯住掌心，末字不跟着对方兴奋。")
]
TURN = [
    (154, 193, "薇斯纳歪头试探，耳尖、刘海随头部停稳。"),
    (259, 290, "达妮卡的反应先落在眼睑与眉上，再跟一点头部抬起。"),
    (470, 520, "第二圈回身，鼻尖、远眼与翅膀朝向跟转，凳子仍向右。"),
    (522, 565, "达妮卡目光先下，低头看表，头饰不脱离发际。"),
    (644, 690, "压弯和转面同向，先把正比姿势做完再切换画风。")
]


def ranges():
    start = 0
    for i, row in enumerate(BEATS, 1):
        yield f"S{i:02}", start, row[0]
        start = row[0]


def create(style, timing=None):
    """Use global dub cues so a sentence can bridge two consecutive shots."""
    if timing is None:
        lines = [dict(id=k, start=a, end=b, text=t, speaker="达妮卡" if k.startswith("d") else "薇斯纳")
                 for k, (a, b, t) in zip(INTENT, BLOCKING, strict=True)]
    else:
        lines = sorted(timing["lines"], key=lambda line: line["start"])
        if [line["id"] for line in lines] != list(INTENT):
            raise ValueError("核对对白顺序和数量")
    dub, speech = [], []
    for row in lines:
        sid = row["id"]
        # Round out to complete frames. A partially shared frame goes to the earlier line.
        a = max(math.floor(row["start"] * FPS), speech[-1]["range"][1] if speech else 0)
        b = math.ceil(row["end"] * FPS)
        if not 0 <= row["start"] < row["end"] <= N/FPS or not 0 <= a < b <= N:
            raise ValueError(f"对白区间越界或重叠 {sid}")
        dub.append(dict(id=sid, speaker=row["speaker"], text=row["text"], frames=[a,b]))
        speech.append(dict(id=sid, speaker=row["speaker"], text=row["text"], range=[a,b], intent=INTENT[sid]))
    shots = []
    start = "午后，茶桌前，茶与方糖在手边。"
    for (sid, a, b), (_, purpose, layout, action, end, sound) in zip(ranges(), BEATS, strict=True):
        shots.append(dict(
            id=sid, engine={"mode": "External"}, source=f"inputs/sync/{sid}.mov",
            animatic=dict(file=f"inputs/previs/{sid}.mp4", method="分段预演 · 外部渲染"),
            frames=b-a, use=[0,b-a], lines=[], keys_ok=False, key_review="",
            purpose=purpose, layout=layout, start=start, action=action, end=end,
            description=layout+action, soundscape=sound,
            refs=dict(identity=dict(use="据作者所给预告区分正比与Q版，保持发色、发饰、翅膀与制服。"),
                      action=dict(use=action), continuity=dict(use=start+end))))
        start = end
    mode = "预排" if timing is None else "分句音频时间表"
    board = dict(schema="tv-cel/2", style=style, canvas=CANVAS, pilot=PILOT, look=LOOK,
                 edit_frames=N, shots=shots, dub=dub, timing=mode,
                 animatic_audio=[dict(file=MIX, frames=[0,N])],
                 mix=dict(mode="replace", file=MIX, gain_db=0,
                          source="作者提供预告的角色音色、分句后配、独立配乐及拟音。整片从零点连续替换。"))
    def track(rows):
        return [dict(range=[a,b], intent=intent) for a,b,intent in rows]
    plan = dict(dialogue=DRY, speech=speech, gaze=track(GAZE), turn=track(TURN), timing=mode)
    return board, plan
