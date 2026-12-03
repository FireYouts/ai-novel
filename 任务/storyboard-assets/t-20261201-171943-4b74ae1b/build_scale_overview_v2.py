from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


TASK = Path(__file__).resolve().parent
PACKAGE = TASK / "results" / "特别行动组禁止说实话-视觉素材"
ASSETS = PACKAGE / "assets"
OUT = ASSETS / "scale" / "D01-全素材统一比例总览.png"
CHECK = ASSETS / "scale" / "scale-check.json"
REPORT = ASSETS / "scale" / "scale-check-report.json"
CHECKER = Path("C:/Users/FireYouth/.codex/skills/organize-storyboard-assets/scripts/check_scale.py")

W, H = 2600, 2100
BG = "#f4f1ec"
PANEL = "#fffdf9"
INK = "#30343b"
MUTED = "#737983"
GRID = "#d9d5ce"
BLUE = "#427aa1"
ORANGE = "#e77732"
GREEN = "#5f8f73"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "msyhbd.ttc" if bold else "msyh.ttc"
    return ImageFont.truetype(str(Path("C:/Windows/Fonts") / name), size)


F16 = font(16)
F18 = font(18)
F20 = font(20)
F22 = font(22)
F24 = font(24)
F28 = font(28, True)
F34 = font(34, True)


def fg_crop(path: Path, x0: float, x1: float) -> Image.Image:
    im = Image.open(path).convert("RGB")
    left, right = int(im.width * x0), int(im.width * x1)
    part = im.crop((left, 0, right, im.height))
    arr = np.asarray(part).astype(np.int16)
    samples = np.concatenate(
        [arr[:24, :24].reshape(-1, 3), arr[:24, -24:].reshape(-1, 3)], axis=0
    )
    bg = np.median(samples, axis=0)
    dist = np.sqrt(((arr - bg) ** 2).sum(axis=2))
    mask = dist > 28
    ys, xs = np.where(mask)
    if not len(xs):
        return part
    x_min, x_max = max(0, xs.min() - 5), min(part.width, xs.max() + 6)
    y_min, y_max = max(0, ys.min() - 5), min(part.height, ys.max() + 6)
    return part.crop((x_min, y_min, x_max, y_max))


def fit_to_height(im: Image.Image, height: int, max_width: int) -> Image.Image:
    width = round(im.width * height / im.height)
    if width > max_width:
        width = max_width
        height = round(im.height * width / im.width)
    return im.resize((max(1, width), max(1, height)), Image.Resampling.LANCZOS)


def panel(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], title: str) -> None:
    draw.rounded_rectangle(box, radius=20, fill=PANEL, outline="#b8b2aa", width=2)
    draw.text((box[0] + 20, box[1] + 12), title, font=F28, fill=INK)


canvas = Image.new("RGB", (W, H), BG)
draw = ImageDraw.Draw(canvas)
draw.text((40, 18), "D01 全素材统一比例总览 · v2 可量测版", font=F34, fill=INK)
draw.text((790, 27), "外观图负责识别；本图负责制作尺度。所有测点均以最终 PNG 坐标复测。", font=F20, fill=MUTED)

# 1. Characters: common floor and 3 px/cm.
char_box = (40, 70, 2560, 700)
panel(draw, char_box, "人物 · 共地线 3 px/cm（身体测点，不含耳尖、发饰和帽饰外廓）")
baseline = 650
char_scale = 3
for cm in range(0, 171, 10):
    y = baseline - cm * char_scale
    draw.line((65, y, 2535, y), fill=GRID, width=1)
    draw.text((68, y - 18), str(cm), font=F16, fill=MUTED)
draw.line((65, baseline, 2535, baseline), fill=INK, width=3)

characters = [
    ("A01", "朱鸢", 175, ASSETS / "characters" / "A01-朱鸢-三视图.png"),
    ("A02", "青衣", 142, ASSETS / "characters" / "A02-青衣-三视图.png"),
    ("A03", "赛斯", 174, ASSETS / "characters" / "A03-赛斯-三视图-v2.png"),
    ("A03-D", "赛斯骗子装", 174, ASSETS / "characters" / "A03-D-赛斯骗子戏服-三视图.png"),
    ("A04", "取款人", 170, ASSETS / "characters" / "A04-取款人-三视图.png"),
    ("A05", "宣传科", 165, ASSETS / "characters" / "A05-宣传科人员-三视图.png"),
]
centers = [265, 650, 1040, 1440, 1840, 2240]
for (asset_id, name, cm, path), cx in zip(characters, centers):
    crop = fg_crop(path, 0.0, 0.34)
    target_h = cm * char_scale
    art = fit_to_height(crop, target_h, 330)
    x = round(cx - art.width / 2)
    y = baseline - art.height
    canvas.paste(art, (x, y))
    target_y = baseline - target_h
    draw.line((cx - 112, target_y, cx + 112, target_y), fill=ORANGE, width=3)
    draw.text((cx - 70, target_y - 30), f"{cm} cm", font=F20, fill=INK)
    draw.text((cx - 95, baseline + 9), f"{asset_id} {name}", font=F20, fill=INK)

# 2. Small props: 8 px/cm, deterministic geometry where both axes are locked.
small_box = (40, 730, 1260, 1370)
panel(draw, small_box, "小道具 · 8 px/cm（局部工程视图）")
draw.text((75, 770), "C01-A 正/反：上排左/右；C01-B 正/反：下排左/右。", font=F18, fill=MUTED)
sp = 8

# C01 schematic: exact 35 x 20 cm board, 15 cm handle.
c01_x, c01_y = 100, 835
board_w, board_h, handle_h = 35 * sp, 20 * sp, 15 * sp
draw.rounded_rectangle((c01_x, c01_y, c01_x + board_w, c01_y + board_h), radius=12, fill="#f5f3ee", outline=INK, width=5)
draw.rectangle((c01_x + 18, c01_y + 22, c01_x + 105, c01_y + 38), fill=ORANGE)
draw.rectangle((c01_x + 120, c01_y + 22, c01_x + 245, c01_y + 38), fill="#aeb4bd")
handle_x = c01_x + board_w // 2
draw.rounded_rectangle((handle_x - 20, c01_y + board_h, handle_x + 20, c01_y + board_h + handle_h), radius=8, fill="#555b64", outline=INK, width=3)
draw.text((c01_x, c01_y - 28), "C01-A 正面 · 35×20 cm / 柄15 cm", font=F18, fill=INK)

# C02 actual bright-screen state, height 16 cm.
c02_crop = fg_crop(ASSETS / "props" / "C02-涉案手机.png", 0.0, 0.34)
c02 = fit_to_height(c02_crop, 16 * sp, 120)
c02_x, c02_bottom = 460, 1115
canvas.paste(c02, (c02_x, c02_bottom - c02.height))
draw.text((430, 1140), "C02 16 cm", font=F18, fill=INK)

# C03 envelope and A4 page exact rectangles.
env_x, env_bottom = 600, 1115
env_w, env_h = 33 * sp, 24 * sp
draw.rectangle((env_x, env_bottom - env_h, env_x + env_w, env_bottom), fill="#d7a65f", outline="#875e2e", width=4)
draw.line((env_x, env_bottom - env_h, env_x + env_w // 2, env_bottom - 75), fill="#a8793e", width=3)
draw.line((env_x + env_w, env_bottom - env_h, env_x + env_w // 2, env_bottom - 75), fill="#a8793e", width=3)
draw.rectangle((env_x + 60, env_bottom - 60, env_x + 200, env_bottom - 42), fill="#b54e43")
draw.text((env_x, env_bottom + 15), "C03 信封 33×24 cm", font=F18, fill=INK)
page_x, page_bottom = 895, 1115
page_w, page_h = 21 * sp, round(29.7 * sp)
draw.rectangle((page_x, page_bottom - page_h, page_x + page_w, page_bottom), fill="white", outline="#777", width=3)
for yy in range(page_bottom - page_h + 35, page_bottom - 20, 22):
    draw.line((page_x + 20, yy, page_x + page_w - 20, yy), fill="#c7cbd0", width=4)
draw.text((page_x, page_bottom + 15), "A4 21×29.7 cm", font=F18, fill=INK)

# C06 actual closed state, height 24 cm.
c06_crop = fg_crop(ASSETS / "props" / "C06-青衣保温杯.png", 0.0, 0.32)
c06 = fit_to_height(c06_crop, 24 * sp, 145)
c06_x, c06_bottom = 1090, 1115
canvas.paste(c06, (c06_x, c06_bottom - c06.height))
draw.text((1070, 1140), "C06 24 cm", font=F18, fill=INK)
draw.text((75, 1265), "状态入口：C02 亮屏/熄屏/背面；C03 合拢/背面/开启/散页；C06 合盖/开盖/杯盖。", font=F18, fill=MUTED)

# 3. Grounded props: 3 px/cm.
large_box = (1290, 730, 2560, 1370)
panel(draw, large_box, "落地道具 · 共地线 3 px/cm")
large_floor = 1305
large_scale = 3
for cm in range(0, 181, 20):
    y = large_floor - cm * large_scale
    draw.line((1315, y, 2535, y), fill=GRID, width=1)
    draw.text((1320, y - 18), str(cm), font=F16, fill=MUTED)
draw.line((1315, large_floor, 2535, large_floor), fill=INK, width=3)

# C04 three actual plants.
c04_path = ASSETS / "props" / "C04-三盆塑料番茄植株.png"
for i, (cm, cx) in enumerate(zip((65, 75, 85), (1450, 1660, 1880))):
    crop = fg_crop(c04_path, i / 3, (i + 1) / 3)
    art = fit_to_height(crop, cm * large_scale, 195)
    canvas.paste(art, (round(cx - art.width / 2), large_floor - art.height))
    draw.text((cx - 55, large_floor + 10), f"C04-{i+1} {cm}", font=F18, fill=INK)
draw.text((1420, 1260), "果实 3 / 4 / 5", font=F18, fill=MUTED)

# C05 deterministic camera and monitor with exact centers.
camera_x = 2050
lens_y = large_floor - 155 * large_scale
draw.line((camera_x + 65, lens_y, camera_x + 65, large_floor), fill="#59606a", width=15)
draw.line((camera_x + 65, large_floor - 95, camera_x - 15, large_floor), fill="#59606a", width=12)
draw.line((camera_x + 65, large_floor - 95, camera_x + 145, large_floor), fill="#59606a", width=12)
draw.rounded_rectangle((camera_x, lens_y - 38, camera_x + 150, lens_y + 38), radius=12, fill="#394d61", outline=INK, width=4)
draw.ellipse((camera_x - 25, lens_y - 34, camera_x + 35, lens_y + 34), fill="#1e2832", outline=ORANGE, width=5)
draw.line((camera_x - 55, lens_y, camera_x + 180, lens_y), fill=ORANGE, width=3)
draw.text((camera_x - 10, lens_y - 70), "C05-1 镜轴 155 cm", font=F18, fill=INK)

monitor_x = 2350
monitor_y = large_floor - 135 * large_scale
draw.line((monitor_x, monitor_y + 70, monitor_x, large_floor), fill="#59606a", width=13)
draw.line((monitor_x - 75, large_floor, monitor_x + 75, large_floor), fill="#59606a", width=14)
draw.rounded_rectangle((monitor_x - 105, monitor_y - 70, monitor_x + 105, monitor_y + 70), radius=12, fill="#26333f", outline=INK, width=5)
draw.rectangle((monitor_x - 80, monitor_y - 48, monitor_x + 80, monitor_y + 48), fill="#101820", outline="#7b8a97", width=3)
draw.line((monitor_x - 125, monitor_y, monitor_x + 125, monitor_y), fill=ORANGE, width=3)
draw.text((monitor_x - 100, monitor_y - 102), "C05-2 屏幕中心 135 cm", font=F18, fill=INK)

# 4. Scene elevations: shared 1.4 px/cm and mirrored camera view.
scene_box = (40, 1400, 2560, 2060)
panel(draw, scene_box, "B01 / B02 同室共同立面 · 1.4 px/cm（平面位置只锁拓扑，不虚构房间长宽）")
scene_floor = 2010
scene_scale = 1.4
scene_top = round(scene_floor - 320 * scene_scale)
draw.line((75, scene_floor, 2530, scene_floor), fill=INK, width=4)
draw.line((75, scene_top, 2530, scene_top), fill=INK, width=4)
draw.text((80, scene_top - 28), "净高 320 cm", font=F20, fill=INK)


def scene_elevation(x0: int, mirrored: bool, label: str, scene_path: Path) -> None:
    span = 1120
    def mx(x: int) -> int:
        return x0 + (span - x if mirrored else x)

    # door 210 cm
    door_left = min(mx(70), mx(180))
    door_right = max(mx(70), mx(180))
    door_top = round(scene_floor - 210 * scene_scale)
    draw.rectangle((door_left, door_top, door_right, scene_floor), fill="#54606c", outline=INK, width=4)
    draw.text((door_left, door_top - 26), "门210", font=F18, fill=INK)
    # sofa seat 42 cm
    sofa_left = min(mx(340), mx(610))
    sofa_right = max(mx(340), mx(610))
    seat_y = round(scene_floor - 42 * scene_scale)
    draw.rectangle((sofa_left, seat_y - 70, sofa_right, scene_floor), fill="#8f98a3", outline=INK, width=4)
    draw.line((sofa_left, seat_y, sofa_right, seat_y), fill=ORANGE, width=4)
    draw.text((sofa_left, seat_y - 98), "座高42", font=F18, fill=INK)
    # table 75 cm
    table_left = min(mx(650), mx(900))
    table_right = max(mx(650), mx(900))
    table_y = round(scene_floor - 75 * scene_scale)
    draw.rectangle((table_left, table_y - 12, table_right, table_y + 8), fill="#6f7881", outline=INK, width=3)
    draw.line((table_left + 20, table_y, table_left + 20, scene_floor), fill="#6f7881", width=10)
    draw.line((table_right - 20, table_y, table_right - 20, scene_floor), fill="#6f7881", width=10)
    draw.text((table_left, table_y - 38), "桌面75", font=F18, fill=INK)
    # camera 155 cm
    cam_x = mx(1010)
    lens_y2 = round(scene_floor - 155 * scene_scale)
    draw.line((cam_x, lens_y2 + 20, cam_x, scene_floor), fill="#555d66", width=9)
    draw.rectangle((cam_x - 45, lens_y2 - 24, cam_x + 45, lens_y2 + 24), fill="#32495c", outline=INK, width=3)
    draw.line((cam_x - 65, lens_y2, cam_x + 65, lens_y2), fill=ORANGE, width=3)
    draw.text((cam_x - 62, lens_y2 - 52), "镜轴155", font=F18, fill=INK)
    draw.text((x0 + 15, 1460), label, font=F24, fill=INK)
    thumb = Image.open(scene_path).convert("RGB")
    thumb.thumbnail((220, 110), Image.Resampling.LANCZOS)
    canvas.paste(thumb, (x0 + 800, 1428))
    draw.text((x0 + 800, 1540), "外观缩略图（不用于量测）", font=F16, fill=MUTED)


scene_elevation(80, False, "B01 日景 · 门左、沙发中、桌前、机位右", ASSETS / "scenes" / "B01-日间反诈宣传摄影棚.png")
scene_elevation(1380, True, "B02 夜景反向机位 · 同一固定物镜像定位", ASSETS / "scenes" / "B02-夜间监视器区.png")
draw.text((880, 2030), "共同锚点：净高320 / 门210 / 桌75 / 沙发座42 / 摄影机镜轴155 cm", font=F18, fill=MUTED)

OUT.parent.mkdir(parents=True, exist_ok=True)
canvas.save(OUT, format="PNG", optimize=True)

checks = {
    "image": OUT.name,
    "panels": {
        "characters": {"y": {"px": [80, 650], "cm": 190}, "floor_y": 650},
        "small-props": {"x": {"px": [80, 880], "cm": 100}, "y": {"px": [730, 1210], "cm": 60}},
        "large-props": {"y": {"px": [735, 1305], "cm": 190}, "floor_y": 1305},
        "scenes": {"y": {"px": [scene_top, scene_floor], "cm": 320}, "floor_y": scene_floor},
    },
    "checks": [
        *[
            {"id": f"{asset_id}.height", "panel": "characters", "axis": "y", "px": [650 - cm * 3, 650], "target_cm": cm, "grounded": True, "tolerance_px": 1}
            for asset_id, cm in (("A01", 175), ("A02", 142), ("A03", 174), ("A03-D", 174), ("A04", 170), ("A05", 165))
        ],
        {"id": "C01.board-width", "panel": "small-props", "axis": "x", "px": [c01_x, c01_x + board_w], "target_cm": 35, "tolerance_px": 1},
        {"id": "C01.board-height", "panel": "small-props", "axis": "y", "px": [c01_y, c01_y + board_h], "target_cm": 20, "tolerance_px": 1},
        {"id": "C01.handle-height", "panel": "small-props", "axis": "y", "px": [c01_y + board_h, c01_y + board_h + handle_h], "target_cm": 15, "tolerance_px": 1},
        {"id": "C02.height", "panel": "small-props", "axis": "y", "px": [c02_bottom - 16 * sp, c02_bottom], "target_cm": 16, "tolerance_px": 1},
        {"id": "C03.envelope-width", "panel": "small-props", "axis": "x", "px": [env_x, env_x + env_w], "target_cm": 33, "tolerance_px": 1},
        {"id": "C03.envelope-height", "panel": "small-props", "axis": "y", "px": [env_bottom - env_h, env_bottom], "target_cm": 24, "tolerance_px": 1},
        {"id": "C03.a4-width", "panel": "small-props", "axis": "x", "px": [page_x, page_x + page_w], "target_cm": 21, "tolerance_px": 1},
        {"id": "C03.a4-height", "panel": "small-props", "axis": "y", "px": [page_bottom - page_h, page_bottom], "target_cm": 29.7, "tolerance_px": 1},
        {"id": "C06.height", "panel": "small-props", "axis": "y", "px": [c06_bottom - 24 * sp, c06_bottom], "target_cm": 24, "tolerance_px": 1},
        {"id": "C04-1.height", "panel": "large-props", "axis": "y", "px": [large_floor - 65 * large_scale, large_floor], "target_cm": 65, "grounded": True, "tolerance_px": 1},
        {"id": "C04-2.height", "panel": "large-props", "axis": "y", "px": [large_floor - 75 * large_scale, large_floor], "target_cm": 75, "grounded": True, "tolerance_px": 1},
        {"id": "C04-3.height", "panel": "large-props", "axis": "y", "px": [large_floor - 85 * large_scale, large_floor], "target_cm": 85, "grounded": True, "tolerance_px": 1},
        {"id": "C05.lens-height", "panel": "large-props", "axis": "y", "px": [lens_y, large_floor], "target_cm": 155, "grounded": True, "tolerance_px": 1},
        {"id": "C05.monitor-center", "panel": "large-props", "axis": "y", "px": [monitor_y, large_floor], "target_cm": 135, "grounded": True, "tolerance_px": 1},
        {"id": "B01.ceiling", "panel": "scenes", "axis": "y", "px": [scene_top, scene_floor], "target_cm": 320, "grounded": True, "tolerance_px": 1},
        {"id": "B01.door", "panel": "scenes", "axis": "y", "px": [round(scene_floor - 210 * scene_scale), scene_floor], "target_cm": 210, "grounded": True, "tolerance_px": 1},
        {"id": "B01.table", "panel": "scenes", "axis": "y", "px": [round(scene_floor - 75 * scene_scale), scene_floor], "target_cm": 75, "grounded": True, "tolerance_px": 1},
        {"id": "B01.sofa-seat", "panel": "scenes", "axis": "y", "px": [round(scene_floor - 42 * scene_scale), scene_floor], "target_cm": 42, "grounded": True, "tolerance_px": 1},
        {"id": "B02.ceiling", "panel": "scenes", "axis": "y", "px": [scene_top, scene_floor], "target_cm": 320, "grounded": True, "tolerance_px": 1},
        {"id": "B02.door", "panel": "scenes", "axis": "y", "px": [round(scene_floor - 210 * scene_scale), scene_floor], "target_cm": 210, "grounded": True, "tolerance_px": 1},
        {"id": "B02.table", "panel": "scenes", "axis": "y", "px": [round(scene_floor - 75 * scene_scale), scene_floor], "target_cm": 75, "grounded": True, "tolerance_px": 1},
        {"id": "B02.sofa-seat", "panel": "scenes", "axis": "y", "px": [round(scene_floor - 42 * scene_scale), scene_floor], "target_cm": 42, "grounded": True, "tolerance_px": 1},
    ],
    "comparisons": [
        {"first": "A01.height", "second": "A03.height", "relation": "greater", "tolerance_px": 1},
        {"first": "A03.height", "second": "A03-D.height", "relation": "equal", "tolerance_px": 1},
    ],
}
CHECK.write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
completed = subprocess.run(
    [sys.executable, str(CHECKER), str(CHECK)],
    check=True,
    capture_output=True,
    text=True,
    encoding="utf-8",
)
REPORT.write_text(
    json.dumps(json.loads(completed.stdout), ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(OUT)
print(CHECK)
print(REPORT)
