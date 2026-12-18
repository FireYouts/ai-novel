"""《借我十秒》道具原画 / 机械蝶，CPU Raster Skia。t 以秒计，角度顺时针。"""
from math import pi, sin, cos, degrees, atan2
from pathlib import Path
import skia as sk

TAU = 2 * pi
INK, COPPER, HONEY, LITE, WHITE = 0x53303A, 0xAD5728, 0xFFBA4B, 0xFFE997, 0xFFFEE1
CAB, AQUA, MINT = 0x123B50, 0x16848B, 0x81F9E8


def _sat(x):
    return max(0.0, min(1.0, x))


def _rgba(rgb, opacity=1.0):
    return (round(255 * _sat(opacity)) << 24) | rgb


def _paint(rgb, width=0, alpha=1):
    p = sk.Paint(AntiAlias=True)
    if isinstance(rgb, int):
        p.setColor(_rgba(rgb, alpha))
    else:
        p.setShader(rgb)
        p.setAlphaf(alpha)
    if width > 0:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(width)
        p.setStrokeCap(sk.Paint.kRound_Cap)
        p.setStrokeJoin(sk.Paint.kRound_Join)
    return p


def _disc(c, pt, r, rgb, alpha=1):
    c.drawCircle(*pt, r, _paint(rgb, alpha=alpha))


def _glow(c, pt, r, color, amount):
    if amount <= .001:
        return
    sh = sk.GradientShader.MakeRadial(pt, r, [_rgba(color, f * amount) for f in (1, .54, .19, .038, 0)],
                                      [0, .16, .4, .69, 1])
    _disc(c, pt, r, sh)


def _ramp(a, b, *colors):
    if abs(a[0] - b[0]) + abs(a[1] - b[1]) < .1:
        return colors[0]
    return sk.GradientShader.MakeLinear([a, b], [_rgba(rgb) for rgb in colors])


def _path(*rows, project=lambda x, y: (x, y)):
    p = sk.Path()
    p.moveTo(*project(*rows[0]))
    for row in rows[1:]:
        if not row:
            p.close()
            continue
        pts = [v for pair in zip(row[::2], row[1::2]) for v in project(*pair)]
        {2: p.lineTo, 4: p.quadTo, 6: p.cubicTo}[len(pts)](*pts)
    return p


def _star(c, pt, r, col=WHITE, alpha=1):
    x, y = pt
    a, b = .125 * r, .65 * r
    p = _path((x, y-r), (x+a, y-a, x+b, y), (x+a, y+a, x, y+r),
              (x-a, y+a, x-b, y), (x-a, y-a, x, y-r), ())
    c.drawPath(p, _paint(col, alpha=alpha))


def _gear(c, pt, r, teeth, phase):
    x, y = pt
    p = sk.Path()
    for i in range(teeth):
        for f, d in ((-.5, .76), (-.3, .76), (-.22, 1), (.22, 1), (.3, .76)):
            a = phase + (i+f) * TAU / teeth
            (p.moveTo if p.isEmpty() else p.lineTo)(x + cos(a)*r*d, y + sin(a)*r*d)
    p.close()
    p.addCircle(x, y, r*.55)
    p.setFillType(sk.PathFillType.kEvenOdd)
    c.drawPath(p, _paint(INK, 4))
    c.drawPath(p, _paint(_ramp((x-r, y-r), (x+r, y+r), LITE, WHITE, HONEY, COPPER, LITE)))
    for i in range(4):
        a = phase + i*pi/2
        c.drawLine(x, y, x+cos(a)*r*.65, y+sin(a)*r*.65, _paint(HONEY, r*.14))
    for f, color in ((.36, INK), (.29, LITE), (.16, COPPER)):
        _disc(c, pt, r*f, color)


# 机械关节绕纵轴开合，翼尖随弹片稍晚回弹。纵向弧度在收翅时仍有可读的侧面。
def _wing(c, side, rear, phase, opening, bank, glow, small):
    hinge = (27, 30 if rear else -28)
    tilt = bank*.87
    pitch = .29
    roll_cos, roll_sin = cos(tilt), sin(tilt)
    def flap(length):
        if opening is None:
            a = phase - (.34 if rear else 0) - .34 * length
            op = .54 + .43*cos(a) + .03*cos(2*a)
        else:
            op = opening
        return .06 + 1.29 * (1-op) + .05*length*length
    def project(x, y):
        length = (x-hinge[0]) / (345 if rear else 470)
        fold = flap(length)
        u, v = x-hinge[0], y - hinge[1]
        # Torsion and modest camber, zero displacement at both pins.
        camber = 24*sin(length*pi) + v*.085*length
        xx = side*(hinge[0] + cos(fold)*u - sin(fold)*camber)
        zz = sin(fold)*u + cos(fold)*camber
        xp = xx*roll_cos - zz*roll_sin
        depth = xx*roll_sin + zz*roll_cos
        scale = 1850/(1850 - depth)
        return (xp*scale, (y*cos(pitch) - depth*sin(pitch))*scale)
    def p(*rows):
        return _path(*rows, project=project)
    def fill(q, rgb, alpha=1):
        c.drawPath(q, _paint(rgb, alpha=alpha))
    def stroke(q, rgb, width, alpha=1):
        c.drawPath(q, _paint(rgb, width, alpha))
    brass = _ramp(project(32, 30), project(345, 210 if rear else -212), COPPER, LITE, HONEY, WHITE, HONEY)
    glass = _ramp(project(50, 10), project(297, 135 if rear else -179),
                  0xD77B31, 0xFFD977, 0xFFF6BE, 0xD2FFF4, 0x74DBD6)
    facing = abs(cos(flap(.65) + side*tilt))
    detail = _sat(facing * 4)
    def wire(q, w=8):
        w *= .42 + .58*detail
        stroke(q, INK, w+4)
        stroke(q, brass, w)
        stroke(q, WHITE, w*.22, .8)
    def rim(q):
        c.save()
        c.translate(0, 6)
        stroke(q, INK, 19 if small else 16)
        stroke(q, COPPER, 9)
        c.restore()
        stroke(q, INK, 17 if small else 14)
        stroke(q, brass, 10)
        stroke(q, LITE, 4)
    if rear:
        # Hindwing and pierced swallowtail.
        contour = p(hinge, (133,-42, 323,-89, 360,33),
                    (388,106, 332,101, 310,147), (258,254, 202,193, 190,255),
                    (182,298, 208,336, 179,391), (145,361, 168,308, 139,265),
                    (112,220, 43,233, 56,136), (60,101, 21,65, *hinge), ())
        fill(contour, 0x245363, .84)
        cell = p((37,32), (190,-4, 302,-34, 330,46), (343,87, 284,95, 259,141),
                 (214,210, 104,223, 77,144), (61,101, 64,56, 37,32), ())
        fill(cell, glass, .96)
        stroke(cell, LITE, 4)
        fill(p((39,32), (73,106, 159,113, 242,94), (146,141, 84,142, 39,32), ()), COPPER, .42)
        wire(p((40,32), (172,81, 267,55, 336,94)), 5)
        wire(p((42,30), (147,92, 272,81, 217,177), (188,219, 116,185, 147,145),
               (160,126, 191,141, 175,155)), 6)
        wire(p((123,80), (94,148, 188,190, 174,291)), 6)
        jewel = p((178,372), (150,328, 172,307, 178,278), (189,302, 200,337, 178,372), ())
        fill(jewel, AQUA)
        stroke(jewel, HONEY, 5)
        _disc(c, project(178,335), 8, MINT)
        _star(c, project(178,327), 12, WHITE, detail)
        for x, y, r in ((306,116,9), (281,147,7), (244,185,11), (214,201,5), (97,187,6), (87,165,4)):
            _disc(c, project(x,y), r, LITE, detail)
        rim(contour)
        _glow(c, project(178,329), 62, 0x75F3FF, .46*glow)
        return

    # Pictured negative space between the outer bow and upper filigree.
    rim_path = p(hinge, (118,-181, 299,-291, 492,-308), (460,-242, 515,-169, 421,-122),
                 (393,-110, 442,-40, 324,-10), (269,6, 229,98, 116,55),
                 (70,38, 51,15, *hinge), ())
    bow = p((39,-32), (144,-167, 331,-234, 465,-266),
            (447,-218, 481,-167, 408,-140), (348,-117, 415,-69, 324,-38),
            (269,-21, 241,69, 122,37), (77,25, 57,-5, 39,-32), ())
    fill(bow, 0x1A5064, .9)
    stroke(bow, brass, 9)
    cell = p((45,-29), (177,-156, 361,-220, 429,-226), (381,-96, 361,-79, 290,-59),
             (234,-43, 203,81, 45,-29), ())
    fill(cell, glass, .98)
    stroke(cell, LITE, 4)
    fill(p((50,-28), (187,-159, 365,-214, 427,-225),
           (280,-158, 194,-121, 50,-28), ()), WHITE, .79)
    fill(p((45,-31), (139,-10, 216,4, 287,-55), (195,64, 146,40, 45,-31), ()), COPPER, .39)
    wire(p((42,-28), (136,-67, 337,-62, 453,-253)), 7)
    wire(p((100,-47), (139,-49, 235,-95, 245,-189)), 5)
    wire(p((193,-113), (311,-108, 319,-243, 443,-277)), 5)
    wire(p((235,-75), (259,-33, 358,-41, 385,-131)), 5)
    wire(p((41,-28), (118,16, 198,25, 244,-25), (264,-52, 225,-80, 199,-57),
           (168,-30, 211,-2, 217,-29)), 6)
    # A sapphire in the outer crescent; fine cel highlights stay attached to each facet.
    jewel = p((461,-243), (448,-218, 441,-179, 404,-160), (394,-188, 440,-218, 461,-243), ())
    fill(jewel, AQUA)
    stroke(jewel, LITE, 4)
    fill(p((445,-219), (433,-190, 410,-170), (414,-188, 445,-219), ()), MINT)
    for x,y,r in ((370,-80,8), (343,-60,5), (336,-30,7), (286,-19,4),
                  (292,-83,8), (311,-95,5), (329,-108,3), (256,7,9), (231,22,6), (208,29,4)):
        _disc(c, project(x,y), r, LITE, detail)
    rim(rim_path)
    wire(p((35,-32), (103,-165, 345,-278, 492,-308)), 5)
    _glow(c, project(426,-195), 90, 0x73FFE9, glow*.49)
    _star(c, project(423,-190), 17, WHITE, .78*detail)
    _star(c, project(465,-297), 25, WHITE, .45+.4*cos(phase*.37+side))


def _antennae(c, bank, t, glow, phase):
    c.save()
    c.scale(.96 - .16*bank*bank, 1)
    for side in (-1,1):
        c.save()
        c.scale(side,1)
        wave = sin(4.7*t+side*.48)*5 + 2*sin(phase-.88)
        tip = (95 + wave, -204 + 6*cos(t*3.9+side))
        ant = _path((8,-93), (32,-170, 101+wave,-165, *tip))
        c.drawPath(ant, _paint(INK, 9))
        c.drawPath(ant, _paint(HONEY, 5))
        _disc(c, tip, 10, INK)
        _disc(c, tip, 7, LITE)
        _glow(c, tip, 57, HONEY, glow*.5)
        c.restore()
    c.restore()


def _body(c, bank, glow, phase):
    c.save()
    c.scale(.96 - .16*bank*bank, 1)
    # Convex brass abdomen with three separate telescoping rings.
    gold = _ramp((-29,0), (29,0), COPPER, HONEY, WHITE, HONEY, COPPER)
    tail = _path((-23,30), (-37,113, -14,180, 0,202), (14,180, 37,113, 23,30), ())
    c.drawPath(tail, _paint(gold))
    c.drawPath(tail, _paint(INK, 6))
    for y, r in ((95,25), (122,22), (149,16)):
        a = _path((-r,y), (0,y+22, r,y))
        c.drawPath(a, _paint(INK, 11))
        c.drawPath(a, _paint(LITE, 5))
    for pt, r, color in (((0,-88),34,INK), ((0,-88),29,gold), ((0,-91),19,CAB), ((0,-95),13,AQUA),
                         ((-4,-101),8,MINT), ((0,-18),51,INK), ((0,-18),46,gold), ((0,-18),39,CAB),
                         ((0,46),39,INK), ((0,46),34,gold), ((0,46),29,CAB)):
        _disc(c, pt, r, color)
    _gear(c, (0,-18), 39, 12, phase*.20)
    _gear(c, (0,46), 30, 9, -phase*.20*12/9 + pi/18)
    for x in (-39,39):
        for y in (-46, 12):
            for r, color in ((15,INK), (12,HONEY), (9,AQUA), (5,MINT)):
                _disc(c, (x,y), r, color)
    _glow(c, (0,-18), 74, 0xFFD16B, .48*glow)
    _star(c, (0,-18), 26, WHITE, glow)
    c.restore()


def draw(canvas,x,y,span,angle,t,bank=0,open_amount=None,glow=1.0):
    """以机芯为原点。span 为正视时的翼展。bank 正值向右侧翻转，右翅靠近镜头。"""
    if span < .25:
        return
    bank, glow = max(-1., min(1., bank)), _sat(glow)
    op = None if open_amount is None else _sat(open_amount)
    phase = TAU*2.34*t + .21*sin(TAU*.8*t)
    c = canvas
    c.save()
    try:
        c.translate(x,y)
        c.rotate(angle)
        c.scale(span/1000,span/1000)
        _glow(c, (0,0), 865, 0xFFAA37, .38*glow)
        _glow(c, (0,0), 425, LITE, .54*glow)
        _antennae(c, bank, t, glow, phase)
        near = 1 if bank > 0 else -1
        for side in (-near,near):
            if side == near:
                _body(c, bank, glow, phase)
                # The pins cover the wing roots. As the near wing rises above
                # the mechanism, expose the leading edge progressively.
                op_mid = .54 + .43*cos(phase-.25) + .03*cos(2*phase-.5) if op is None else op
                cover = _sat((1.74-(.06+1.29*(1-op_mid)+abs(bank)*.87))/.39)
                c.save()
                if cover > .001:
                    mask = sk.Path()
                    for ux,uy,ur in [(0,-88,34),(0,-18,51),(0,46,39)] + [
                            (x,y,15) for x in (-39,39) for y in (-46,12)]:
                        mask.addCircle(ux,uy,ur*cover)
                    mask.transform(sk.Matrix.Scale(.96 - .16*bank*bank, 1))
                    c.clipPath(mask, sk.ClipOp.kDifference, True)
            _wing(c, side, True, phase, op, bank, glow, span < 140)
            _wing(c, side, False, phase, op, bank, glow, span < 140)
            if side == near:
                c.restore()
        _glow(c, (0,0), 224, 0xFFBF52, glow*.13)
    finally:
        c.restore()


def trail(canvas, history, t, strength=1.0):
    """最近一秒 24fps 的路径，按原始发射时刻固定粒子，历史点从旧到新。"""
    amount = _sat(strength)
    if len(history) < 2 or not amount:
        return
    end = round(24*t)
    pts = list(history)[-25:]
    for i, ((x,y),(xx,yy)) in enumerate(zip(pts,pts[1:])):
        frame = end-len(pts)+1+i
        for j in range(3):
            seed = frame * 57.315 + j*37.51
            frac = (j+.31)/3
            age = (end-frame-frac)/24
            a = amount * (1-age)**1.7 * (.76 + .24*cos(seed+age*15))
            x1 = x + frac*(xx-x) + (5+29*age)*cos(seed*3.38) + 10*age
            y1 = y + frac*(yy-y) + (5+23*age)*sin(seed*1.54) + age*age*67
            r = (3.4+2*sin(seed*.81)) * (1-age*.78)
            if j == 0 and frame % 3 == 1:
                _glow(canvas, (x1,y1), 36, 0xFFCE54, .55*a)
                _star(canvas, (x1,y1), r*4, WHITE, a)
            else:
                _glow(canvas, (x1,y1), 5*r, HONEY, .54*a)
                _disc(canvas, (x1,y1), r, LITE if j else MINT, a)


def _paper(c):
    c.clear(0xFF061429)
    _glow(c,(809,430),1420,0x194C67,.91)
    _glow(c,(1316,934),1080,0x3A3D67,.38)
    for i in range(88):
        _disc(c,(960+949*sin(i*23.734),540+533*cos(i*3.842)),1.25+.6*cos(i),MINT,.21)


def _save(sheet, filename):
    sheet.makeImageSnapshot().save(str(filename), sk.kPNG)


def _study(directory):
    s = sk.Surface(1920,1080)
    c = s.getCanvas()
    _paper(c)
    draw(c,695,490,1220,0,.54,0,1)
    draw(c,1598,286,428,20,0,-.53,.55)
    draw(c,1612,645,393,-12,.2,.39,0)
    for i, size in enumerate((180,105,72,43)):
        draw(c,(1382,1560,1704,1823)[i],912,size,24,.4,-.2,1)
    _save(s, directory / "mechanism.png")
    _paper(c)
    for i in range(12):
        draw(c,240+480*(i%4),198+350*(i//4),335,12*sin(i*.47),i/24,.43*sin(.7*i))
    _save(s,directory / "wingbeat.png")


def _flight(directory):
    import subprocess
    def flight(t):
        return (279+338*t+70*sin(2.4*t),
                692-77*t + 148*sin(.9+2.85*t)+8*cos(TAU*2.34*t-.2))
    out = directory / "flight.mp4"
    args = ['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgra','-s','1920x1080',
            '-r','24','-i','-','-an','-vf','scale=1280:720:flags=lanczos','-c:v','libx264',
            '-threads','3','-preset','fast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(out)]
    s = sk.Surface(1920,1080)
    c = s.getCanvas()
    _paper(c)
    bg = s.makeImageSnapshot()
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        for frame in range(96):
            t = frame/24
            x,y = flight(t)
            c.drawImage(bg,0,0)
            trail(c,[flight(k/24) for k in range(frame-24,frame+1)],t,.89)
            vx = 338 + 168*cos(2.4*t)
            vy = -77 + 148*2.85*cos(.9+2.85*t)
            angle = .79*degrees(atan2(vx,-vy)) - 6
            draw(c,x,y,232+180*sin(.25*pi*t),angle,t,-.38*sin(.9+2.85*t))
            proc.stdin.write(s.makeImageSnapshot().toarray(colorType=sk.ColorType.kBGRA_8888_ColorType).tobytes())
    if proc.returncode:
        raise RuntimeError(proc.returncode)


if __name__ == "__main__":
    import sys
    dest = Path(__file__).resolve().parents[1] / "revisions" / "firefly"
    dest.mkdir(parents=True,exist_ok=True)
    _study(dest)
    if "--still" not in sys.argv:
        _flight(dest)
