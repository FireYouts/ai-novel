#!/usr/bin/env python3
"""Build the animation-density v2 shot list without changing story facts."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results" / "特别行动组禁止说实话-AI分镜"
SOURCE = ROOT / "revisions" / "2026-12-02-animation-density-v1" / "shot-list.json"
TARGET = OUT / "shot-list.json"
DESIGN = OUT / "animation-design.md"
ANCHORS = OUT / "legacy-anchor-map.json"
BINDINGS = OUT / "storyboard-image-bindings.json"
EXECUTION = OUT / "seedance-execution.json"

CHAR_REFS = {"赛斯": "A03-D", "朱鸢": "A01", "青衣": "A02", "取款人": "A04", "宣传科人员": "A05"}
CHAR_DESC = {
    "赛斯": "高挑灰白短发猫耳青年赛斯，黑外套、墨镜、假金链和灰白尾巴组成骗子戏服",
    "朱鸢": "深蓝黑高马尾带红橙发束的朱鸢，穿深蓝治安制服",
    "青衣": "娇小绿发双束、珠饰和机械关节清楚的青衣，穿蓝黑治安制服",
    "取款人": "四十岁偏瘦取款人，戴深灰软帽、穿炭灰夹克和黑手套",
    "宣传科人员": "短棕发宣传科人员，穿灰蓝摄影马甲并戴单耳耳机",
}
REF_DESC = {
    "B01": "日间反诈摄影棚，金属门、长桌、沙发、摄影机、监视器与柔光灯位置明确，冷白棚灯",
    "B02": "同一摄影棚的夜间监视器区，宽屏监视器、键盘和设备灯清楚，蓝色屏光配橙色指示灯",
    "C01": "空白双面诈骗话术提示牌",
    "C02": "黑色厚边涉案手机，界面只显示抽象色块",
    "C03": "带空白红色色带的牛皮纸信封与灰线占位废剧本",
    "C04": "从左到右果实数量为三、四、五颗的三盆塑料番茄",
    "C05": "摄影机、红色录制灯和宽屏监视器",
    "C06": "深绿色保温杯与杯盖",
}

ASSET_ROLE = {
    "A01": "朱鸢的脸型、发型与治安制服",
    "A02": "青衣的脸型、绿发双束、珠饰、制服与机械关节",
    "A03-D": "赛斯的脸型、猫耳、灰白短发、骗子戏服与尾巴",
    "A04": "取款人的脸型、软帽、炭灰夹克与黑手套",
    "A05": "宣传科人员的脸型、短棕发、摄影马甲与单耳耳机",
    "C01": "双面提示牌的结构、尺寸与正反面状态",
    "C02": "黑色厚边手机的结构与界面留白",
    "C03": "牛皮纸信封、红色色带与废剧本纸张结构",
    "C04": "三盆塑料番茄的数量、花盆结构与果实分布",
    "C05": "摄影机、录制灯与宽屏监视器结构",
    "C06": "深绿色保温杯与杯盖结构",
}

ASSET_KEYWORDS = {
    "C01": ("提示牌", "牌柄", "举牌", "牌面"),
    "C02": ("手机", "免提", "来电", "通话", "录音"),
    "C03": ("信封", "废剧本", "纸张"),
    "C04": ("番茄", "花盆", "道具箱"),
    "C05": ("摄影机", "监视器", "录制灯", "红灯", "屏幕", "键盘", "游标"),
    "C06": ("保温杯", "杯盖", "举杯", "端杯", "喝水"),
}


def p(src, dur, framing, camera, role, chars, refs, beat, action, dialogue=(), sfx=(), anchor=None):
    return {
        "source": src, "duration": dur, "framing": framing, "camera": camera,
        "role": role, "chars": list(chars), "refs": list(refs), "beat": beat,
        "action": action, "dialogue": list(dialogue), "sfx": list(sfx), "anchor": anchor,
    }


PLAN = [
    p("SHOT-001",3,"摄影棚建立大全景","短促前推后停","establishing",("赛斯",),("C01","C05"),"建立反诈片拍摄现场","赛斯站在布景桌前举起提示牌，摄影机红灯亮起"),
    p("SHOT-001",4,"赛斯中近景","固定机位","dialogue",("赛斯",),("C01",),"赛斯过分诚恳地念诈骗话术","赛斯直视摄影机举牌念出台词",("赛斯：请把存款转入安全账户。",),anchor="SHOT-001"),
    p("SHOT-002",3,"提示牌与手部特写","固定机位","insert",("赛斯",),("C01",),"提示牌突然翻到警示面","赛斯双手快速翻转空白提示牌",sfx=("提示牌翻面声",)),
    p("SHOT-002",3,"赛斯脸部近景","轻微推近","dialogue",("赛斯",),("C01",),"赛斯认真拆穿自己的诈骗话术","赛斯从墨镜上缘露出紫色眼睛并严肃纠错",("赛斯：正规治安官绝不会这么做。",),anchor="SHOT-002"),
    p("SHOT-003",2,"耳机与桌面插入特写","固定机位","insert",("宣传科人员",),("C05",),"宣传科摘下耳机落桌","宣传科人员把耳机疲惫地放到控制台",sfx=("耳机落桌声",)),
    p("SHOT-003",3,"宣传科过肩中景","固定机位","dialogue",("宣传科人员","赛斯"),("C01","C05"),"宣传科纠正赛斯的角色任务","宣传科人员隔着摄影机看向仍在举牌的赛斯",("宣传科人员：赛斯，你演的是诈骗犯。",),anchor="SHOT-003"),
    p("SHOT-003",2,"朱鸢反应近景","快速切入固定","reaction",("朱鸢",),(),"朱鸢举手认真补充程序问题","朱鸢从画外举手进入画面，眉头认真",("朱鸢：他的流程也不完整。",)),
    p("SHOT-004",3,"朱鸢胸像近景","固定机位","dialogue",("朱鸢",),(),"朱鸢逐项列出程序缺项","朱鸢依次竖起三根手指",("朱鸢：没有警号、案号、文书。",),anchor="SHOT-004"),
    p("SHOT-004",2,"三根手指极近特写","固定机位","insert",("朱鸢",),(),"三项程序被视觉化强调","朱鸢的三根手指占据画面焦点，指节自然清楚"),
    p("SHOT-004",2,"宣传科反应近景","短促后拉","reaction",("宣传科人员",),(),"宣传科当场破防","宣传科人员双手摊开并提高音量",("宣传科人员：假的不用这么完整！",)),
    p("SHOT-005",3,"青衣单人近景","固定机位","dialogue",("青衣",),("C06",),"青衣从容总结两人的本性","青衣端杯扫视画外的赛斯和朱鸢",("青衣：一个不肯骗，一个不肯被骗。",),anchor="SHOT-005"),
    p("SHOT-005",3,"赛斯与朱鸢双人反应中景","固定机位","reaction",("赛斯","朱鸢"),("C01",),"两名治安官同时被说中","赛斯仍举牌，朱鸢放下三根手指，两人短暂停住"),
    p("SHOT-005",2,"场记板插入近景","固定机位","punchline",("宣传科人员",),(),"宣传科宣布第十八条作废","宣传科人员把空白场记板重重合上",("宣传科人员：第十八条，作废。",),("场记板合拢声",)),
    p("SHOT-006",3,"手机极近特写","固定机位","insert",(),("C02",),"涉案手机突然来电","黑色厚边手机在桌面震动，抽象来电图标亮起",sfx=("手机铃声",)),
    p("SHOT-006",3,"手部转人物中景","缓慢上摇","action_setup",("青衣",),("C02","C06","C05"),"青衣接起电话并制止停机","青衣拿起手机，另一只手向摄影机抬起两指",anchor="SHOT-006"),
    p("SHOT-006",3,"青衣眼神近景","轻微推近","dialogue",("青衣",),("C02",),"青衣判断真正的骗子入场","青衣绿色眼睛越过手机看向录制红灯",("青衣：先别停。会演的来了。",)),
    p("SHOT-007",3,"青衣倾听近景","固定机位","dialogue",("青衣",),("C02",),"电话男声施压保密","青衣安静听免提，眼神落向手机录音区域",("电话男声：账户有异常，别通知家人。",),("电话免提底噪",)),
    p("SHOT-007",2,"青衣表演转折近景","固定机位","performance_key",("青衣",),("C02",),"青衣瞬间切换成无助老人姿态","青衣肩背弯低，面部装出迟钝无助",("青衣：哎呀，我不会转账。",),anchor="SHOT-007"),
    p("SHOT-007",3,"手机与青衣侧脸特写","固定机位","dialogue",("青衣",),("C02",),"骗子顺势提出指导","手机在前景发声，青衣侧脸冷静倾听",("电话男声：我们可以指导。",),("电话免提底噪",)),
    p("SHOT-008",3,"赛斯中景","固定机位","action_setup",("赛斯",),("C01",),"赛斯条件反射举起防骗牌","赛斯快速抬起红色警示面的提示牌",sfx=("纸牌轻响",)),
    p("SHOT-008",4,"双手与双人近景","短促横移","action_contact",("赛斯","朱鸢"),("C01",),"朱鸢压住提示牌阻止拆台","朱鸢从右侧按住牌柄，两人对视，赛斯猫耳向后压",anchor="SHOT-008"),
    p("SHOT-009",3,"青衣侧面中近景","固定机位","dialogue",("青衣",),("C02","C06"),"青衣提出上门取钱","青衣用老人声对着免提试探",("青衣：要不叫个人来拿？",)),
    p("SHOT-009",2,"手机插入特写","固定机位","dialogue",(),("C02",),"电话男声追问地址","手机抽象通话界面占满画面",("电话男声：地址。",),("电话免提底噪",)),
    p("SHOT-009",2,"青衣与门口方向中景","轻微侧移","dialogue",("青衣",),("C02","C06"),"青衣报出番茄暗号","青衣用杯盖指向左侧空荡门口",("青衣：门口三盆番茄。",),anchor="SHOT-009"),
    p("SHOT-010",3,"道具箱低机位近景","固定机位","action_setup",("赛斯",),("C04",),"赛斯打开道具箱搬番茄","赛斯掀开箱盖并抱起三盆塑料番茄",sfx=("道具箱开启声",)),
    p("SHOT-010",4,"摄影棚大全景","固定机位","action_result",("赛斯","青衣","朱鸢"),("C04","C02"),"三盆番茄被摆到门口","赛斯把正好三盆番茄等距放在门前，青衣与朱鸢看向结果",sfx=("花盆落地声",),anchor="SHOT-010"),
    p("SHOT-011",3,"朱鸢近景","固定机位","dialogue",("朱鸢",),("C02",),"朱鸢把真骗子误认成新演员","朱鸢俯身靠近青衣压低声音",("朱鸢：前辈，这是新演员？",),anchor="SHOT-011"),
    p("SHOT-011",3,"青衣反打近景","固定机位","dialogue",("青衣",),("C02","C06"),"青衣用双关回答朱鸢","青衣看一眼手机后平静举杯",("青衣：确实是新的。",)),
    p("SHOT-012",2,"朱鸢脸部特写","固定机位","dialogue",("朱鸢",),(),"朱鸢继续追问演员来源","朱鸢琥珀眼疑惑，身体微微前倾",("朱鸢：谁请的？",)),
    p("SHOT-012",2,"青衣脸部反打特写","固定机位","dialogue",("青衣",),("C06",),"青衣把误会推得更深","青衣轻抬杯盖，嘴角极轻上扬",("青衣：他自己。",),anchor="SHOT-012"),
    p("SHOT-012",2,"朱鸢无言反应特写","快速拉焦","reaction",("朱鸢",),(),"朱鸢认真消化这个答案","焦点落到朱鸢短暂停顿的眼神"),
    p("SHOT-013",2,"手机录音键俯拍特写","固定机位","insert",("青衣",),("C02",),"青衣打开通话录音","青衣机械关节手指按亮抽象录音图标",sfx=("录音提示音",)),
    p("SHOT-013",2,"信封与废剧本俯拍特写","固定机位","insert",("青衣",),("C03","C06"),"青衣用废剧本填充信封","青衣把灰线占位废剧本塞进牛皮纸信封",("电话男声：二十分钟后到。",),("纸张塞入声",),anchor="SHOT-013"),
    p("SHOT-013",2,"青衣抬眼近景","快速上摇","dialogue",("青衣",),("C02","C03"),"青衣命令众人继续演戏","青衣从桌面抬眼看向众人",("青衣：各位，继续投入。",)),
    p("SHOT-014",2,"金属门把手极近特写","固定机位","insert",(),(),"门外敲门声打断摄影棚","金属门把手在三声敲门后轻微震动",sfx=("敲门三声",)),
    p("SHOT-014",2,"门内外双人中景","固定机位","action_setup",("赛斯","取款人"),("C04",),"赛斯开门迎接取款人","赛斯拉开金属门，取款人站在偏暗走廊",sfx=("门锁开启声",)),
    p("SHOT-014",3,"取款人视线主观近景","短促下摇再上摇","reaction",("赛斯","取款人"),("C04",),"取款人核对三盆番茄和假金链","取款人先数正好三盆番茄，再抬眼扫过赛斯金链",anchor="SHOT-014"),
    p("SHOT-015",3,"取款人近景","轻微推近","dialogue",("取款人",),("C04",),"取款人把赛斯认成同行","取款人压低身体并朝棚内摊出黑手套",("取款人：同行，钱呢？",),anchor="SHOT-015"),
    p("SHOT-015",4,"赛斯反打近景","固定机位","dialogue",("赛斯",),("C04",),"赛斯礼貌地把取款人当新演员","赛斯侧头，猫耳微竖，神情真诚困惑",("赛斯：您是新演员？",)),
    p("SHOT-016",2,"门口擦肩中景","向右短移","action_setup",("赛斯","取款人"),(),"取款人从赛斯肩边挤进棚内","取款人侧身挤过，赛斯下意识让路",sfx=("衣料擦过声",)),
    p("SHOT-016",3,"跟拍中景","向右平移跟拍","action_contact",("赛斯","取款人"),("C03",),"取款人径直走向长桌","镜头跟随取款人越过赛斯接近桌上信封",anchor="SHOT-016"),
    p("SHOT-016",2,"黑手套与信封特写","固定机位","action_result",("取款人",),("C03",),"取款人抓起信封暴露目的","黑手套一把抓紧牛皮纸信封",("取款人：演什么？我只管拿钱。",),("信封抓取声",)),
    p("SHOT-017",3,"赛斯中近景","固定机位","dialogue",("赛斯",),("C01",),"赛斯继续认真对诈骗台词","赛斯举起空白提示牌直视取款人",("赛斯：您的账户涉嫌洗钱。",),anchor="SHOT-017"),
    p("SHOT-017",3,"取款人反打近景","固定机位","dialogue",("取款人",),("C03",),"取款人嫌赛斯不专业","取款人夹住信封并不耐烦挥手",("取款人：流程我懂，别背了。",)),
    p("SHOT-017",2,"赛斯无言反应特写","轻微推近","reaction",("赛斯",),("C01",),"赛斯第一次感到台词接不上","赛斯举牌的手停住，猫耳缓慢竖直"),
    p("SHOT-018",4,"赛斯脸部近景","固定机位","dialogue",("赛斯",),(),"赛斯摘下一点墨镜补充防骗规则","赛斯露出紫色眼睛并严肃提醒",("赛斯：治安官不会要求转账。",),anchor="SHOT-018"),
    p("SHOT-018",4,"取款人脸部反打近景","固定机位","dialogue",("取款人",),("C03",),"取款人无意承认自己不是受害者","取款人抱信封翻白眼，语气不耐烦",("取款人：废话，我又不是受害者。",)),
    p("SHOT-019",2,"朱鸢切入动作中景","快速前推后停","action_contact",("朱鸢","取款人","赛斯"),("C03",),"朱鸢从摄影灯后切入按住手腕","朱鸢左手精准扣住取款人伸出的手腕",sfx=("手腕被按住声",),anchor="SHOT-019"),
    p("SHOT-019",2,"朱鸢近景","固定机位","dialogue",("朱鸢","取款人"),("C03",),"朱鸢按拍摄逻辑阻止拿走道具","朱鸢控制手腕并盯住信封",("朱鸢：道具不能带走。",)),
    p("SHOT-019",2,"取款人反打近景","固定机位","dialogue",("取款人",),("C03",),"取款人说出任务款真相","取款人另一只手抱紧信封，神情急躁",("取款人：什么道具？这是任务款。",)),
    p("SHOT-019",2,"取款人脸部特写","短促推近","punchline",("取款人",),("C03",),"取款人反问把误会彻底掀开","取款人瞪向朱鸢脱口反问",("取款人：不然我来反诈吗？",)),
    p("SHOT-020",2,"赛斯与青衣视线双人近景","焦点从赛斯转青衣","reaction",("赛斯","青衣"),("C06",),"赛斯震惊地向青衣求证","赛斯摘下墨镜回头，青衣把保温杯压向桌面",sfx=("保温杯轻压桌面声",),anchor="SHOT-020"),
    p("SHOT-020",3,"赛斯正面近景","固定机位","dialogue",("赛斯",),(),"赛斯终于亮明身份","赛斯完全摘下墨镜，猫耳竖起",("赛斯：我是治安局赛斯。",)),
    p("SHOT-020",2,"取款人僵住近景","固定机位","reaction",("取款人",),("C03",),"取款人意识到接头对象全是治安官","取款人抱着信封僵在原地",("取款人：你们不是接应？",)),
    p("SHOT-021",2,"摄影机红灯与取款人视线特写","快速拉焦","action_setup",("取款人",),("C05","C03"),"取款人看见正在录制的摄影机","焦点从红色录制灯切到取款人惊恐的眼睛",sfx=("急促脚步",)),
    p("SHOT-021",3,"追逐动作中景","向左短促横移","action_contact",("朱鸢","取款人"),("C03",),"朱鸢追上并亮证扣腕","取款人转身向画面左侧逃跑，朱鸢横移追上，左手扣住他的右腕，右手亮出无文字证件色块",("朱鸢：治安局。现在确认了。",)),
    p("SHOT-021",3,"沙发旁低机位中景","固定机位","action_result",("朱鸢","取款人"),("C03",),"朱鸢把取款人稳稳控制在道具沙发旁","朱鸢扣腕将取款人引向低矮沙发，无武器无过度暴力",sfx=("沙发受力声",),anchor="SHOT-021"),
    p("SHOT-022",3,"控制动作双人中景","固定机位","dialogue",("朱鸢","取款人"),("C03",),"朱鸢正式宣布调查","朱鸢维持规范控制姿势，取款人停止挣扎",("朱鸢：涉嫌诈骗，配合调查。",)),
    p("SHOT-022",2,"信封落地极近特写","缓慢下摇","action_result",(),("C03",),"信封落地露出废剧本","牛皮纸信封掉落，灰线占位纸张散开",sfx=("纸张散落声",),anchor="SHOT-022"),
    p("SHOT-022",3,"青衣反应近景","固定机位","punchline",("青衣",),("C06","C03"),"青衣端杯补上证物笑点","青衣低头看向散开的纸张，神情从容",("青衣：证物自己摊开了。",)),
    p("SHOT-023",2,"夜间监视器插入特写","固定机位","insert",(),("C05",),"夜间设备回放抓捕素材","宽屏监视器显示无文字抓捕色块，剪辑游标移动",sfx=("设备低鸣",),anchor="SHOT-023"),
    p("SHOT-023",3,"监视器过肩中景","缓慢后拉","establishing",("宣传科人员","青衣","赛斯","朱鸢"),("C05","C06"),"朱鸢推门进入夜间回放区","宣传科坐在键盘前，青衣与赛斯分站两侧，朱鸢从远景进门",sfx=("门开启声",)),
    p("SHOT-023",2,"宣传科近景","固定机位","dialogue",("宣传科人员",),("C05",),"宣传科确认抓捕素材可以使用","宣传科人员盯着监视器轻轻点头",("宣传科人员：这条能用。",)),
    p("SHOT-024",2,"身份条界面插入特写","固定机位","insert",(),("C05",),"片尾三条空白身份栏出现","监视器显示三条无文字身份栏与抽象人物缩略图",sfx=("剪辑游标移动声",)),
    p("SHOT-024",2,"赛斯反应近景","固定机位","dialogue",("赛斯",),("C05",),"赛斯发现自己没有扮演者身份","赛斯摘下墨镜指向屏幕，表情委屈",("赛斯：为什么我没有扮演者？",),anchor="SHOT-024"),
    p("SHOT-024",3,"青衣反打近景","固定机位","punchline",("青衣",),("C06","C05"),"青衣指出只有赛斯亲口认过身份","青衣喝一口水，平静看向赛斯",("青衣：亲口认过的，只有你。",)),
    p("SHOT-025",2,"赛斯正面近景","短促推近","dialogue",("赛斯",),("C05",),"赛斯对着监视器抗议","赛斯指向屏幕提高音量",("赛斯：那是台词！",)),
    p("SHOT-025",2,"键盘与屏幕插入特写","固定机位","insert",("宣传科人员",),("C05",),"宣传科追加最终身份条","宣传科人员按下回车，屏幕新增一条宽空白字幕栏",sfx=("键盘回车声",)),
    p("SHOT-025",3,"赛斯喜剧定格近景","缓慢拉焦","punchline",("赛斯","青衣","宣传科人员"),("C05","C06"),"赛斯无言定格结束全片","焦点从屏幕转到赛斯僵住的表情，青衣在后景喝水",sfx=("导出提示音",),anchor="SHOT-025"),
]


def scene_ref(scene: str) -> str:
    return "B02" if scene == "场1-4" else "B01"


def parse_dialogue_cues(item: dict) -> list[dict]:
    cues: list[dict] = []
    for line in item["dialogue"]:
        if "：" not in line:
            continue
        speaker, text = line.split("：", 1)
        visible = speaker in item["chars"]
        source = "现场人物" if visible else ("手机免提" if speaker == "电话男声" else "画外音")
        cues.append({"speaker": speaker, "text": text, "source": source, "visible": visible})
    return cues


def seedance_inputs(item: dict, shot_id: str) -> list[dict]:
    inputs = [{
        "slot": "图片1",
        "source_type": "shot_keyframe",
        "source_id": shot_id,
        "role": "本镜首帧；锁定构图、机位、人物站位、动作起点、光线与空间方向",
        "is_first_frame": True,
    }]
    context = "；".join([item["beat"], item["action"], *item["dialogue"], *item["sfx"]])
    relevant_props = [
        asset_id for asset_id in item["refs"]
        if any(keyword in context for keyword in ASSET_KEYWORDS.get(asset_id, ()))
    ]
    asset_ids = [CHAR_REFS[name] for name in item["chars"]] + relevant_props
    for asset_id in dict.fromkeys(asset_ids):
        if len(inputs) >= 5:
            break
        inputs.append({
            "slot": f"图片{len(inputs) + 1}",
            "source_type": "asset",
            "source_id": asset_id,
            "role": f"只锁定{ASSET_ROLE[asset_id]}，不改变图片1的姿势、构图与站位",
            "is_first_frame": False,
        })
    return inputs


def stability_clause(item: dict, cues: list[dict]) -> str:
    characters = item["chars"]
    role = item["role"]
    invisible = [cue for cue in cues if not cue["visible"]]
    visible_speakers = [cue["speaker"] for cue in cues if cue["visible"]]
    clauses: list[str] = []
    if not characters:
        clauses.append("保持道具数量、结构、运动轨迹、最终落点和场景固定物稳定")
    elif role in {"action_contact", "action_result"}:
        clauses.append("保持人物左右站位、接触手、受力方向、双手结构和道具归属稳定")
    elif role in {"insert", "action_setup"}:
        clauses.append("保持双手与道具的接触关系、道具数量、结构和空间位置稳定")
    elif role in {"reaction", "performance_key", "punchline"}:
        clauses.append("保持人物脸部、服装、视线对象和微表情变化稳定")
    elif visible_speakers:
        clauses.append(f"口型只属于{'、'.join(visible_speakers)}，保持脸部、双手、服装和视线方向稳定")
    else:
        clauses.append("保持人物脸部、服装、人物数量和空间方向稳定")
    if invisible and characters:
        clauses.append(f"画面内{'、'.join(characters)}全程闭口，只做倾听或反应")
    elif visible_speakers:
        listeners = [name for name in characters if name not in visible_speakers]
        if listeners:
            clauses.append(f"{'、'.join(listeners)}闭口并保持对说话人的自然反应")
    return "；".join(clauses)


def video_prompt_for(item: dict, inputs: list[dict], cues: list[dict]) -> str:
    material_parts = []
    for input_item in inputs:
        slot = input_item["slot"]
        if input_item["is_first_frame"]:
            material_parts.append(f"{slot}作为本镜首帧，保持构图、机位、人物站位、动作起点、光线与空间方向")
        else:
            material_parts.append(f"{slot}{input_item['role']}")
    timing = f"0-{item['duration']:g}秒，从图片1的状态开始，{item['action']}，动作结束后自然停在结果姿态"
    dialogue_parts = []
    for cue in cues:
        if cue["visible"]:
            dialogue_parts.append(f"{cue['speaker']}用普通话说{{{cue['text']}}}")
        elif cue["source"] == "手机免提":
            dialogue_parts.append(f"手机免提中传出成年男性声音，{cue['speaker']}用普通话说{{{cue['text']}}}")
        else:
            dialogue_parts.append(f"{cue['source']}传来声音，{cue['speaker']}用普通话说{{{cue['text']}}}")
    sound_parts = [f"<{value}>" for value in item["sfx"]]
    sound = "；".join(dialogue_parts + sound_parts)
    sound_clause = f"。声音：{sound}" if sound else ""
    return (
        f"素材职责：{'；'.join(material_parts)}。横屏都市科幻赛璐璐动画。"
        f"{timing}。镜头只做{item['camera']}，本镜不切镜{sound_clause}。"
        f"稳定性：{stability_clause(item, cues)}。"
        "无水印无logo无文字无字幕无背景音乐。"
    )


def prompt_for(item: dict, shot_id: str, scene: str) -> tuple[str, str, list[str], list[dict], list[dict]]:
    refs = [CHAR_REFS[name] for name in item["chars"]] + [scene_ref(scene)] + item["refs"]
    refs = list(dict.fromkeys(refs))
    people = "；".join(CHAR_DESC[name] for name in item["chars"]) if item["chars"] else "画面不出现人物"
    objects = "；".join(REF_DESC[ref] for ref in [scene_ref(scene), *item["refs"]])
    image = (
        f"用途：{shot_id}动画表演关键帧。横屏16:9，都市科幻二次元赛璐璐动画，纤细干净线稿、柔和数字上色。"
        f"场景与道具：{objects}。人物：{people}。可见动作：{item['action']}。"
        f"景别与机位：{item['framing']}，画面只表达“{item['beat']}”这一叙事拍；人物视线、轮廓和前后景层次清楚。"
        "脸部、双手、服装、猫耳尾巴、道具数量和人物身份准确；所有屏幕、牌面和纸张不生成可读文字。"
        "无重复人物、无额外肢体、无武器、无血腥、无字幕、无水印、无logo。"
    )
    cues = parse_dialogue_cues(item)
    inputs = seedance_inputs(item, shot_id)
    video = video_prompt_for(item, inputs, cues)
    return image, video, refs, cues, inputs


source = json.loads(SOURCE.read_text(encoding="utf-8"))
old_scene = {shot["id"]: shot["scene"] for shot in source["shots"]}
binding_data = json.loads(BINDINGS.read_text(encoding="utf-8-sig"))
asset_paths = {item["id"]: item["path"] for item in binding_data["assets"]}
shot_paths = {item["id"]: item["path"] for item in binding_data["shots"]}
shots = []
anchors = []
for index, item in enumerate(PLAN, start=1):
    shot_id = f"SHOT-{index:03d}"
    scene = old_scene[item["source"]]
    image_prompt, video_prompt, refs, dialogue_cues, inputs = prompt_for(item, shot_id, scene)
    for input_item in inputs:
        source_map = shot_paths if input_item["source_type"] == "shot_keyframe" else asset_paths
        input_item["path"] = source_map[input_item["source_id"]]
    row = {
        "id": shot_id,
        "scene": scene,
        "duration_seconds": item["duration"],
        "framing": item["framing"],
        "camera": item["camera"],
        "edit_role": item["role"],
        "characters": item["chars"],
        "references": refs,
        "beat": item["beat"],
        "dialogue": item["dialogue"],
        "dialogue_cues": dialogue_cues,
        "sfx": item["sfx"],
        "seedance_inputs": inputs,
        "source_lines": f"{item['source']} 动画密度拆分：{item['beat']}",
        "image_prompt": image_prompt,
        "video_prompt": video_prompt,
    }
    if item["anchor"]:
        row["legacy_anchor"] = item["anchor"]
        anchors.append({"new_shot": shot_id, "legacy_shot": item["anchor"], "status": "reuse_candidate"})
    shots.append(row)

assert len(shots) == 69, len(shots)
assert sum(shot["duration_seconds"] for shot in shots) == 180
assert len(anchors) == 25, len(anchors)

spec = dict(source["spec"])
spec["max_shot_seconds"] = 5
spec["animation_pacing"] = {
    "profile": "dialogue-animation",
    "target_shots_per_minute": 20,
    "max_average_shot_seconds": 3.5,
    "max_hold_seconds": 5,
    "max_dialogue_lines_per_shot": 1,
    "require_edit_role": True,
    "allow_long_shots": [],
    "allow_multi_dialogue_shots": [],
}
payload = {
    "schema_version": 3,
    "title": source["title"],
    "source": source["source"],
    "revision": "seedance-prompt-v3-2026-12-02",
    "spec": spec,
    "assets": source["assets"],
    "shots": shots,
}
TARGET.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
ANCHORS.write_text(json.dumps({"schema_version": 1, "anchors": anchors}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
EXECUTION.write_text(json.dumps({
    "schema_version": 1,
    "title": source["title"],
    "video_model": spec["video_model"],
    "input_order_rule": "图片1为本镜正式关键帧和首帧；其余图片按登记顺序只承担人物身份或动态核心道具职责",
    "shots": [
        {
            "id": shot["id"],
            "inputs": shot["seedance_inputs"],
            "dialogue_cues": shot["dialogue_cues"],
            "video_prompt": shot["video_prompt"],
        }
        for shot in shots
    ],
}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
DESIGN.write_text(
    """# 动画节奏与表演关键姿态契约 · v3

## 目标

- 成片：180 秒横屏对话喜剧；剧情、台词和人物关系不改。
- 目标密度：不少于 20 镜/分钟；本版 69 镜，平均约 2.61 秒。
- 单画面停留：默认不超过 5 秒；一镜最多一个对白轮次。
- 旧版 25 张关键帧只作为连续性和构图候选，不冒充 69 镜完整交付。

## 剪辑语法

1. 对话使用说话人近景、听者反应和必要的双人关系镜头，不用一个三人中景承载多轮台词。
2. 道具信息单独使用插入镜头：提示牌、手机、三盆番茄、信封、摄影机红灯、监视器身份条。
3. 动作按预备、接触、结果拆分：举牌被压、进门取信封、朱鸢切入、追逐扣腕、信封落地。
4. 笑点在反应或定格镜头上落地；高潮段提高切镜频率，夜间尾声用插入与反打收束。

## 验收硬门

- `tools/storyboard_motion_audit.py` 必须通过。
- 每镜填写 `edit_role`，用于人工检查建立、对白、反应、插入、动作阶段与笑点覆盖。
- 关键帧总览除连续性外，另按时间顺序检查相邻构图、表情和姿态是否产生可见变化。

## Seedance 执行契约

- 每镜正式关键帧作为 `图片1` 和首帧；其余参考图只补充人物身份或发生状态变化的核心道具，不覆盖 `图片1` 的构图与动作。
- 最终视频提示词只使用 `图片N` 等实际提交编号，不出现 `@A01`、`@B01` 或 `@SHOT-001` 等内部资产引用。
- `dialogue_cues` 保留说话人、台词、声音来源与是否出镜。电话男声来自手机免提，画面内听者必须闭口。
- 稳定性限制按镜头类型编写：对白看口型和听者，反应看视线和微表情，接触看左右站位与受力，道具镜看数量、结构、轨迹和落点。
- `seedance-execution.json` 是逐镜素材提交顺序、相对路径和最终视频提示词的事实源。
""",
    encoding="utf-8",
)
print(f"WROTE {TARGET} and {EXECUTION} shots={len(shots)} total=180 anchors={len(anchors)}")
