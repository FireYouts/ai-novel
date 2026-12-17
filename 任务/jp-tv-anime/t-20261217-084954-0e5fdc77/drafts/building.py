"""An original seaside station for testing shape preservation on a moving plate.

Run with py -3 drafts/building.py inside this task. Geometry uses panel pixels.
Render one overscanned plate before integer cuts so exposure drift is measurable.
"""
from __future__ import annotations

import json
from math import cos, pi, sin
import os
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


OUT = Path(__file__).resolve().parents[1] / "inputs/building"
W, H, S = 640, 512, 4
SHIFTS = (0, -6, -12, -18)
CUTS = (0, 4, 11, 16, 20)
WIDTH = W - min(SHIFTS)
HORIZON = 285
INK, SHADE = "#303957", "#405072"
FONT = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/YuGothB.ttc"


def project(u, v, y):
    """Front spans u=0..1. The right wall runs along v at u=1."""
    a, b = (1-u)*282/1804, v*140/360
    return ((386 - a*1700 + b*886)/(1+a+b), HORIZON+(y-HORIZON)/(1+a+b))


def points(path):
    return [(round(x*S), round(y*S)) for x, y in path]


def background():
    rng = np.random.default_rng(3412)
    stops = [0, 90, 210, 284, 285, 308, 350, 390, 512]
    colors = [[40,128,216], [79,177,239], [171,223,253], [255,246,221],
              [43,144,205], [26,161,212], [53,194,204], [105,212,212], [251,235,197]]
    sky = np.stack([np.interp(np.arange(H), stops, c) for c in np.array(colors).T], axis=1)
    field = np.repeat(sky[:, None, :], WIDTH, axis=1)
    y, x = np.mgrid[:H, :WIDTH]
    # Warm upper-left light and broken streaks of a calm sea.
    field += np.exp(-((x+80)**2+(y-120)**2)/50000)[:, :, None]*[41, 15, 2]
    field[285:390] += rng.normal(0, 2.1, (105, 1, 1))
    return Image.fromarray(np.clip(field, 0, 255).astype("uint8")).resize(
        (WIDTH*S, H*S), Image.Resampling.BICUBIC)


def render():
    rng = random.Random(1009)
    im = background()
    mask = Image.new("L", im.size)
    stamp = ImageDraw.Draw(mask)
    pen = ImageDraw.Draw(im)

    def stroke(path, color, weight=1):
        pen.line(points(path), fill=color, width=max(1, round(S*weight)), joint="curve")

    def poly(path, fill, edge=None, weight=1):
        pen.polygon(points(path), fill)
        if edge:
            stroke([*path, path[0]], edge, weight)

    def oval(x, y, rx, ry, fill, outline=None, width=1):
        pen.ellipse(points([(x-rx, y-ry), (x+rx, y+ry)]), fill, outline, width=round(width*S))

    def cloud(cx, cy, size):
        # Overlapping lobes, with flattened undersides and small sunlit wisps.
        for j in range(8):
            a = cx+rng.uniform(-size, size)
            b = cy-rng.random()*size*.17
            oval(a, b, size*rng.uniform(.16, .45), size*rng.uniform(.01, .042), "#E7F7FF")
        lobes = [(i/20, rng.uniform(.07, .19)) for i in range(-20, 21)]
        peak = rng.uniform(-.41, .19)
        tall = rng.uniform(.32, .59)
        for k, color in enumerate(("#D7E8FD", "#EAF5FF", "#FFFEF7")):
            for dx, r in lobes:
                t = max(0., 1-abs(dx-peak))
                height = (.07+tall*t*t+.11*sin(14*dx)*t+r*.13)*size
                oval(cx+size*dx-k*2, cy-height*.7-k*height*.08,
                     size*r, height*(.7-k*.11), color)

    for c in [(45, 207, 133), (586, 152, 154), (429, 169, 80),
              (163, 234, 108), (629, 223, 120), (119, 100, 53), (381, 83, 54)]:
        cloud(*c)
    for k in range(2):
        ridge = [(x, 270+10*k+6*sin(x*.034)+3*sin(.05*x+k)
                  + 3*sin(.1*x)+rng.uniform(-1.4, 1.4)) for x in range(-3, WIDTH+7, 6)]
        poly([(-5, 285), *ridge, (WIDTH+5, 285)], ("#A5C6DE", "#84B5CB")[k])
    stroke([(0, 285), (WIDTH, 285)], "#D0F4F7", .8)
    for _ in range(960):
        x, y = rng.uniform(-12, WIDTH), rng.uniform(286, 357)
        if 100 < x < 500:
            continue
        length = rng.uniform(2, 18)*(y-243)/95
        c = rng.choice(("#68CFE9", "#45B8D6", "#228DC4", "#A9EBEF", "#E2FAF5"))
        stroke([(x, y), (x+length, y-.35)], c, rng.uniform(.25, 1.15))
    for x, y, w in [(84, 57, 9), (119, 42, 5), (469, 99, 6)]:
        stroke([(x-w, y-2), (x-w*.45, y-1.7), (x, y+1.5), (x+w*.34, y-2),
                (x+w, y-4)], "#EBFAFF", 1.25)
    # Distant dinghy and painted safety rail beyond the platform.
    stroke([(54, 266), (54, 308)], "#577C91", .8)
    poly([(53, 267), (36, 302), (53, 300)], "#FFFDEF")
    poly([(56, 275), (65, 301), (56, 300)], "#FFDBC3")
    poly([(33, 303), (69, 303), (62, 308), (39, 308)], "#497998")
    stroke([(33, 303), (68, 303)], "#FDFAE5", 1.3)
    stroke([(29, 311), (79, 311)], "#DAFCF7", .8)
    for x in range(-1, WIDTH+30, 43):
        stroke([(x, 328), (x, 372)], "#668C9D", 3)
        stroke([(x-1, 328), (x-1, 370)], "#FFF5D7", 1)
    for y in (329, 340, 351):
        stroke([(0, y), (WIDTH, y)], "#5985A0", 3)
        stroke([(0, y-1), (WIDTH, y-1)], "#FFFDE5", 1)
    # Concrete platform, joint lines and cast shadows.
    poly([(0, 363), (WIDTH, 345), (WIDTH, H), (0, H)], "#F2DAAB")
    for y in (360, 389, 437, 502):
        stroke([(0, y), (WIDTH, y+(y-285)*.19)], "#CFB992", 1)
    for x in range(-600, 1030, 119):
        stroke([(x, 512), (x+(886-x)*.71, 351)], "#D9BC91", 1)
    poly([(291, 406), (546, 335), (WIDTH, 349), (WIDTH, 485)], "#92A7C1")
    poly([(0, 478), (480, 512), (0, 512)], "#BCA79C")
    stroke([(0, 479), (480, 512)], "#FFF4CA", 2)
    for x in range(-10, WIDTH, 27):
        y = 468+x*.069
        poly([(x, y), (x+21, y+1.45), (x+27, y-3.8), (x+6, y-5.25)], "#F1B858")
    # One pole with drooping wires well behind the building.
    poly([(591, 61), (599, 61), (606, 391), (594, 392)], "#73829A", SHADE)
    stroke([(592, 62), (595, 391)], "#EAD6AF", 2.5)
    for y, size in [(80, 35), (120, 27)]:
        stroke([(594-size, y-2), (594+size, y+2)], INK, 4)
        stroke([(594-size, y-4), (594+size, y)], "#97AEBA", .9)
        for x in (598-size, 590+size):
            stroke([(x, y-1), (x, y-11)], SHADE, 2.5)
            for j in range(3):
                oval(x, y-j*2.25-5, 3, 1.45, "#DCE4E7", SHADE, .5)
    for i, (xe, ye) in enumerate(((564, 70), (624, 72), (570, 110))):
        wire = [(xe-j*5, ye+j*.53-(j/6.2)**2) for j in range(100)]
        stroke([*wire[::-1], (710, ye+11+i*7)], "#536A8D", 1.05)
    for y in (140, 148, 176, 315, 322):
        stroke([(592, y), (602, y+.9)], INK, 2.1)
    oval(610, 218, 15, 15, "#F07452", INK, 1.5)
    oval(610, 218, 12, 12, "#FDECC9")
    stroke([(600, 224), (619, 212)], "#ED7754", 2.8)

    def face(side, a, b, top, bottom, fill, edge=None, weight=1, *, paint=False):
        def p(t, y):
            return project(1, t, y) if side else project(t, 0, y)
        shape = [p(a, top), p(b, top), p(b, bottom), p(a, bottom)]
        if paint:
            stamp.polygon(points(shape), 255)
        else:
            poly(shape, fill, edge, weight)

    def panel(side, a, b, t, u, panes):
        def p(x, y):
            return project(1, x, y) if side else project(x, 0, y)
        face(side, a, b, t, u, "#715449", INK, 1.8)
        face(side, a+.01, b-.01, t+4, u-5, "#315568", "#F8DFAD" if not side else "#95ADA9", 1.8)
        for i in range(panes):
            l = a+.018+i*(b-a-.019)/panes
            r = a+.0005+(i+1)*(b-a-.019)/panes
            for y0, y1 in [(t+8, t+31), (t+37, u-9)]:
                face(side, l, r, y0, y1, "#416482" if side else "#5387A1", "#1B425A", .75)
                # Bands of reflected sky and railing, then slim glazing highlights.
                mid = (y0+y1)*.5
                poly([p(l, mid), p(r, mid-4), p(r, y1), p(l, y1)], "#5B8BA2" if side else "#81BBC6")
                poly([p(l, mid+2), p(r, mid-2), p(r, mid+4), p(l, mid+6)], "#84B3C3" if side else "#AFDBD7")
                frac = (r-l)*.4
                poly([p(l+frac, y0), p(r, y0), p(l+frac, y1), p(l, y1)], "#638FA6" if side else "#A3D2D4")
                stroke([p(l, y0+3), p(l, y1)], "#ADD2D6", .85)
                if y1-y0 > 30:
                    face(side, l+.011, r-.011, y0+4, y1-4, None, paint=True)
            face(side, l, r, u-19, u-17, "#3A6882")
        face(side, a-.014, b+.014, u, u+7, "#7A6056", INK)
        face(side, a-.018, b+.012, u-2, u+.7, "#FCE3AE" if not side else "#8CA6B9")

    # Horizontal weatherboarding on two perspective planes.
    for side in (False, True):
        face(side, 0, 1, 178, 400, "#FFE8BF" if not side else "#98B5BF", INK, 1.6)
        for y in range(194, 398, 13):
            face(side, .005, .995, y, y+1.1, "#D9B490" if not side else "#7590A6")
            face(side, .005, .995, y+1.3, y+2.5, "#FFF1CE" if not side else "#A7C6C8")
        face(side, 0, 1, 359, 396, "#648380" if not side else "#4E727D", INK)
        for i in range(1, 26):
            face(side, i/26, i/26+.005, 360, 397, "#3E5F6A")
        face(side, 0, 1, 353, 359, "#977157" if not side else "#53707D", INK)
        face(side, 0, 1, 392, 400, "#48556A", INK)
        face(side, 0, 1, 192, 227, "#CCA98A" if not side else "#526884")
        face(side, 0, 1, 219, 224, "#82584E" if not side else "#42546B", INK)
        for a, b in ((0, .032), (.971, 1)):
            face(side, a, b, 184, 397, "#6C4E49" if not side else "#45506B", INK, 1.5)
    for a in (.065, .70):
        panel(False, a, a+.232, 242, 332, 2)
    for a in (.07, .54):
        panel(True, a, a+.38, 240, 331, 2)
    # Recessed entrance, glazed twin doors and brass pull handles.
    face(False, .331, .668, 220, 399, "#362F44", INK, 2)
    for a in (.347, .495):
        face(False, a, a+.149, 232, 391, "#40636A", "#B18A67", 1.7)
        face(False, a+.019, a+.129, 239, 345, "#28546A", INK)
        face(False, a+.019, a+.129, 280, 345, "#588893")
        face(False, a+.019, a+.129, 287, 296, "#8ABFBB")
        face(False, a+.019, a+.129, 315, 318, "#366070")
        face(False, a+.04, a+.11, 249, 307, None, paint=True)
        for i in range(5):
            face(False, a+.024+i*.02, a+.029+i*.02, 351, 384, "#264454")
    for a in (.474, .509):
        stroke([project(a, 0, 310), project(a, 0, 340)], INK, 4)
        stroke([project(a, 0, 310), project(a, 0, 340)], "#F6C479", 2.2)
    for k in (2, 1, 0):
        a, b, y = .277-k*.021, .72+k*.021, 389+k*9
        top = [project(a, 0, y), project(b, 0, y), project(b, -.073, y), project(a, -.073, y)]
        poly([top[3], top[2], project(b, -.073, y+8), project(a, -.073, y+8)], "#807B80", SHADE)
        poly(top, "#E6C89E", SHADE, 1)
    # Gable wall, shaded soffit, bargeboards and right-hand standing seam roof.
    def roof(u, v):
        return project(u, v, 60+236*abs(u-.5))
    near, far, east = -.065, 1.13, 1.065
    a, b, c, d = roof(.5, near), roof(.5, far), roof(east, far), roof(east, near)
    left = roof(-.065, near)
    poly([left, a, d, (d[0], d[1]+10), project(1, 0, 193), project(0, 0, 193),
          (left[0], left[1]+10)], "#945F4B", INK)
    for i in range(1, 7):
        x = -.065+i*.082
        stroke([roof(x, near), project(max(0, x), 0, 72+236*abs(.5-max(0, x)))], "#663F41", 3)
    apex = project(.5, 0, 72)
    poly([project(0, 0, 190), apex, project(1, 0, 190)], "#FDE1AF", INK)
    for i in range(1, 26):
        u = i/26
        stroke([project(u, 0, 72+236*abs(.5-u)), project(u, 0, 190)], "#DDB28A", 1)
    face(False, 0, 1, 183, 193, "#79544B", INK, 1.2)
    face(False, 0, 1, 192, 194, "#FFEDC6")
    poly([d, c, (c[0], c[1]+11), (d[0], d[1]+15)], "#624450", INK, 1.6)
    poly([a, b, c, d], "#C56450", INK, 1.7)
    for i in range(18):
        v = near+(far-near)*i/18
        stroke([roof(.5, v), roof(east, v)], "#984950", 2.3)
        stroke([roof(.5, v+.009), roof(east, v+.009)], "#F19467", 1.7)
    for u in (.64, .77, .905, 1.045):
        stroke([roof(u, near), roof(u, far)], "#A5514D", .75)
    stroke([a, b], INK, 9)
    stroke([a, b], "#B75946", 7)
    stroke([(a[0], a[1]-2), (b[0], b[1]-2)], "#FFC58B", 2)
    for rise, weight, tint in ((5, 17, INK), (5, 14, "#905044"), (0, 5, "#E68054"),
                                (-2, 2, "#FFCD86"), (9, 2, "#F4B27D")):
        stroke([(x, y+rise) for x, y in (left, a, d)], tint, weight)
    # Glazed station clock, painted name board.
    x, y = project(.5, -.008, 147)
    oval(x+2, y+3, 27, 27, "#A07C69")
    oval(x, y, 27, 27, "#31556B", INK, 1.5)
    oval(x, y, 23, 23, "#FFF5CF", "#7DB0AF")
    for i in range(12):
        dx, dy = sin(i*pi/6), -cos(i*pi/6)
        r = 16 if i % 3 == 0 else 19
        stroke([(x+dx*r, y+dy*r), (x+dx*21, y+dy*21)], INK, 1.3)
    stroke([(x+10, y+4), (x, y), (x-9, y-14)], INK, 2.1)
    oval(x, y, 2.4, 2.4, "#DF7851")
    face(False, .281, .709, 190, 228, "#EFE4BD", INK, 1.6)
    face(False, .292, .698, 193, 225, "#25576A", INK)
    sign = Image.new("RGBA", (120*S, 34*S))
    ImageDraw.Draw(sign).text((60*S, 17*S), "汐 凪 駅", fill="#FFF5D2",
                              font=ImageFont.truetype(str(FONT), 21*S), anchor="mm")
    sx, sy = project(.495, 0, 208)
    sign = sign.rotate(2.2, resample=Image.Resampling.BICUBIC)
    im.paste(sign, (round((sx-60)*S), round((sy-17)*S)), sign)
    # Sea grass, small flowerbeds and sunlit weeds.
    for cx, cy, w in [(15, 386, 66), (586, 372, 37), (655, 377, 52),
                      (132, 389, 33), (352, 398, 34), (515, 366, 29)]:
        oval(cx, cy+3, w*1.2, 6, "#7A8783")
        for j in range(150):
            z = rng.uniform(-1, 1)
            xx = cx+z*w
            yy = cy-rng.uniform(0, max(1, (1-z*z)*26))
            shade = ("#264E5F", "#356963", "#53905C") if j < 75 else ("#63934F", "#91B756", "#D1D759")
            stroke([(xx, yy+2), (xx+rng.uniform(-6, 6), yy-rng.uniform(1, 6))], rng.choice(shade), rng.uniform(1, 3.8))
            if j > 121:
                oval(xx, yy-3, 1.9, 1.8, rng.choice(("#FFCCA3", "#F27759", "#FFEFAD", "#FFFCF2")))
    # Small tonal grain belongs to the moving plate, never to individual poses.
    plate = np.asarray(im.resize((WIDTH, H), Image.Resampling.LANCZOS), dtype=float)
    plate += np.random.default_rng(833).normal(0, .76, (H, WIDTH, 1))
    return Image.fromarray(np.clip(np.rint(plate), 0, 255).astype("uint8")), mask.resize(
        (WIDTH, H), Image.Resampling.NEAREST)


def wall_edges(panel, y):
    # Outer signed derivative. Restrict the left and right searches to the outside of the posts.
    luminance = panel[y-3:y+4].mean(axis=0) @ np.array([.2126, .7152, .0722])
    gradient = np.diff(luminance)
    return [int(99+np.argmin(gradient[99:107]))+.5, int(524+np.argmax(gradient[524:531]))+.5]


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    clean, mask = render()
    guide = clean.filter(ImageFilter.GaussianBlur(.92))
    files = {"clean": clean, "guide": guide, "mask": mask}
    cells = []
    wall_rows = (257, 297, 316)
    edges = [wall_edges(np.asarray(clean), y) for y in wall_rows]
    assert [wall_edges(np.asarray(guide), y) for y in wall_rows] == edges
    assert set(np.unique(mask)) == {0, 255}
    assert not np.any(np.asarray(mask)[:, :114]) and not np.any(np.asarray(mask)[:, 517:])
    assert not np.any(np.asarray(mask)[:222])
    for i, dx in enumerate(SHIFTS):
        lines = [dict(y=y, left_x=104+dx, right_x=526+dx, corner_x=386+dx,
                      gradient_x=[a+dx, b+dx]) for y, (a, b) in zip(wall_rows, edges)]
        cells.append(dict(slot=i, origin=[(i%2)*W, (i//2)*H], span=list(CUTS[i:i+2]),
                          dx=dx, dy=0, left_x=104+dx, right_x=526+dx, width=422, lines=lines))
    truth = dict(scene="汐凪駅", fps=24, canvas=[W, H], sheet=[2*W, 2*H], cells=cells,
                 method="每格左上角为原点，坐标单位为像素。span 含起帧不含止帧。宽度为右墙线减左墙线。",
                 motion="静态建筑和海景在同一底片上向左匀移，每换一格左移 6 像素，格内停留不动。",
                 measurement="left_x 和 right_x 为结构线中心。gradient_x 为像素边缘实测值，含轮廓线宽。"
                             "每行取 y±3 像素亮度均值，在左右墙柱外沿找由亮转暗、由暗转亮的相邻像素中点。"
                             "与同格 clean 比较三个高度的水平位移中位数，宽度变化为右移量减左移量。",
                 guide={"blur": "Gaussian", "radius": .92},
                 mask="白色仅允许玻璃内部变化，屋檐、墙面、门窗边框、时钟、站名、天空与站台受保护。")
    for name, image in files.items():
        sheet = Image.new(image.mode, (2*W, 2*H))
        previous = None
        for cell in cells:
            x = -cell["dx"]
            tile = image.crop((x, 0, x+W, H))
            if previous is not None:
                assert np.array_equal(np.asarray(previous)[:, 6:], np.asarray(tile)[:, :-6])
            sheet.paste(tile, tuple(cell["origin"]))
            previous = tile
        sheet.save(OUT/f"{name}.png")
    (OUT/"truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print(OUT)


if __name__ == "__main__":
    build()
