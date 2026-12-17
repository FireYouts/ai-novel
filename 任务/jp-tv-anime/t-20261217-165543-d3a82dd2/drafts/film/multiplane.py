"""Multiplane passes at master layout resolution. All mattes use source pixels."""
from pathlib import Path
from functools import lru_cache
import json
import math

import cv2 as cv
import numpy as np

A = Path(__file__).resolve().parents[2] / 'inputs'
W, H = 1344, 756
S = W / 1024  # scale from the original stage layout to 16:9 HD
MATTE = A / 'mattes'


def px(distance):
    return round(distance * S)


def kernel(size):
    return px(size) | 1


def read(path, flag=cv.IMREAD_COLOR):
    image = cv.imdecode(np.fromfile(path, np.uint8), flag)
    if image is None:
        raise ValueError(f'Invalid image: {path}')
    return image


@lru_cache(maxsize=1)
def garden():
    bg = read(A / 'keys/gallery.png')
    bg = cv.resize(bg, (px(1420), px(600)), interpolation=cv.INTER_AREA)
    return cv.boxFilter(bg, -1, (kernel(23), kernel(3)))


@lru_cache(maxsize=1)
def footholds():
    points = json.loads((MATTE / 'run/feet.json').read_text(encoding='utf8'))
    assert len(points) == 56 and all(0 <= x < 1344 and 0 <= y < 768 for x, y in points)
    return points


def _pass_cel(im, x, y, w, h, side, amount):
    # Opening and closure follow the tilted feature. Restrict the side
    # view to the interior of the cheek, with a narrower leading edge.
    half = 12 if side else 20
    out = im.copy()
    patch = out[y-half:y+half+1, x-half:x+half+1]
    dy, dx = np.mgrid[-half:half+1, -half:half+1].astype(np.float32)
    if side:
        u, v = (.965*dx+.26*dy+1.2)/w, -.26*dx+.965*dy
        skin = np.median(patch[4:21, :4],axis=(0,1))
        soft = np.clip(1 - ((dx+1.8)/9.5)**2 - (dy/7.5)**2,0,1)
        support = np.clip((5.5-dx-.48*dy)/1.8,0,1)
    else:
        u, v = (.84*dx-.543*dy)/w, .543*dx+.84*dy
        skin = np.median(patch[8:33, :5],axis=(0,1))
        soft = np.clip(1 - (dx/13)**2 - (dy/12)**2,0,1)
        support = np.ones_like(dx)
    edge = np.sqrt(np.maximum(0, 1-u*u))
    if side:
        top = -.78*h*edge - .6*u*u
        bottom = 1.08*h*edge - .6*u*u
    else:
        top = -.8*h*edge + .45*u*u
        bottom = 1.05*h*edge + .45*u*u
    def ramp(z):
        return np.clip(.5+z/1.35,0,1)
    def paint(a, color):
        opacity = a[:,:,None]
        new[:] = new*(1-opacity) + np.float32(color)*opacity
    new = patch.astype(np.float32)
    paint(np.minimum(1.,soft*2.7),skin)
    lip = ramp(w*(1-np.abs(u)))*ramp(v-top)*ramp(bottom-v)
    paint(lip,(101,86,160) if side else (76,50,120))
    inner = lip*ramp(w*(1-np.abs(u))-1)*ramp(v-top-1.2)*ramp(bottom-v-.6)
    paint(inner,(124,117,215) if side else (104,80,185))
    paint(inner*ramp(v-h*(.06+.52*u*u)), (162,158,240))
    patch[:] = np.rint(patch + (new-patch)*(support*amount)[:,:,None])
    return out


def _first_pass(still, idx, n):
    # idx follows the profile, n follows the two vowel onsets in 亲——爱——.
    if not 16 <= n < 45 or not 13 <= idx <= 37:
        return still
    x = round(np.interp(idx,[13,17,18,19,24,27,30,33,36,37],[716,715,713,712,712,710,709,708,705,705]))
    y = round(np.interp(idx,[13,17,18,25,26,29,31,37],[193,195,197,197,199,199,198,198]))
    t = [16,18,19,20,21,22,24,27,29,30,33,34,35,36,38,39,40,42,44]
    w = np.interp(n,t,[4,4,4,5,5,5,5,4,4,4,4,5,6,6,6,6,6,5,4])
    h = np.interp(n,t,[1,1,1.5,3.5,4,4,3,2,1,1,1,2,4.5,5.5,5.5,5,4,3,2])
    amount = np.interp(n,[16,18,42,45],[.3,1,1,0])
    return _pass_cel(still,x,y,w,h,True,amount)


def _second_pass(img, i):
    # F484–501: sustain 的, then the native pucker and hand motion resume.
    if i >= 18:
        return img
    x = round(np.interp(i,[0,4,5,8,12,13,17],[854,857,861,863,866,868,868]))
    y = round(np.interp(i,[0,4,5,11,17],[367,369,370,371,372]))
    t = [0,1,2,4,7,10,11,12,13,14,15,16,17]
    w = np.interp(i,t,[8,10,12,13,14,13,13,12,11,10,10,9,8])
    h = np.interp(i,t,[5,8,11,12,12,12,11,9,7,6,6,5,4])
    amount = np.interp(i,[0,1,15,18],[.7,1,1,0])
    return _pass_cel(img,x,y,w,h,False,amount)


def track(still, idx, n):
    reverse = idx < 0
    if reverse:
        mask = read(MATTE / 'reverse.png', cv.IMREAD_GRAYSCALE)
        assert still.shape[:2] == (458, 824)
        sx = S * 1.05
        cx = -.48 + 1.14 * (1 - (1 - min(n / 13, 1)) ** 2)
        ix, iy = 485, 435
    else:
        mask = read(MATTE / 'run' / f'{idx:03}.png', cv.IMREAD_GRAYSCALE)
        assert still.shape[:2] == (768, 1344)
        still = _first_pass(still, idx, n)
        p = n / 67
        sx = S * 480 / still.shape[0] * (1.04 + .12 * math.sin(math.pi * p))
        cx = .463 + .16*p - .94*max(0, 1-n/15)**2 + 1.16*max(0, 1-(67-n)/16)**2
        ix, iy = footholds()[idx]
    assert mask.shape == still.shape[:2], (idx, mask.shape, still.shape)
    u = min(n, 13)
    phase = px(n*32 - (13-u)*u*.65)
    tile = garden()
    shift = (np.arange(W)+phase) % (tile.shape[1]*2)
    shift = np.where(shift >= tile.shape[1], 2*tile.shape[1]-shift-1, shift)
    bg = tile[px(10):px(10)+H, shift].copy()
    foot = px(505+3*math.sin(.42*n))
    x = round(cx*W)
    shadow = np.zeros((H,W), np.uint8)
    cv.ellipse(shadow, (x, foot+px(1)), (px(133), px(14)), 0, 0, 360, 98, -1, cv.LINE_AA)
    shadow = cv.GaussianBlur(shadow, (kernel(35), kernel(35)), 10*S)
    bg = cv.subtract(bg, cv.merge([shadow]*3)).astype(np.float32)

    # Premultiply before transforming and smearing. Nearby window pixels should
    # not be carried along with the front edges of shoes, hair or the stool.
    m = np.float32([[sx, 0, x-sx*ix], [0, sx, foot-sx*iy]])
    alpha = mask.astype(np.float32)/255
    fg = cv.warpAffine(still*alpha[:,:,None], m, (W,H), flags=cv.INTER_CUBIC)
    alpha = cv.warpAffine(alpha, m, (W,H), flags=cv.INTER_CUBIC).clip(0, 1)
    np.clip(fg, 0, alpha[:,:,None]*255, out=fg)
    if n < 9:
        blur = kernel(19-2*n)
    elif not reverse and n >= 57:
        blur = kernel(1+2*(n-56))
    else:
        blur = 1
    if blur > 1:
        fg = cv.blur(fg, (blur, 1))
        alpha = cv.blur(alpha, (blur, 1))

    # Reflection under the stool, with the same premultiplied filter and fade.
    d = H - foot
    fade = np.linspace(.24, 0, d, dtype=np.float32)[:,None,None]
    row = slice(foot-1, foot-d-1, -1)
    window = (kernel(23), kernel(5))
    reflected_alpha = cv.blur(alpha[row], window)[:,:,None]
    reflected = cv.blur(fg[row], window)
    bg[foot:] += fade * (reflected - bg[foot:] * reflected_alpha)
    merged = bg*(1-alpha[:,:,None]) + fg
    for center in ([1,14] if reverse else [3,25,54]):
        cx = px(512+(center-n)*203)
        if -px(200) < cx < W+px(200):
            gaussian = np.exp(-.5*((np.arange(W,dtype=np.float32)-cx)/(73*S))**2)
            mix = gaussian[None,:,None] * (.48 if center in (3,1) else .16)
            merged += (np.float32([191,237,255])-merged) * mix
    return merged.clip(0,255).astype(np.uint8)


def syllable(img, f, ix):
    # The C take's closed-mouth ink stays within x969..983 and y308..313.
    # One frame of anticipation, stressed vowel at F739–740, settled at F744.
    if not 736 <= f < 744:
        return img
    assert 45 <= ix <= 55
    w, h = [(8,3), (9,5), (11,9), (12,11), (12,12), (11,8), (9,5), (8,3)][f-736]
    out = img.copy()
    cv.ellipse(out, (976,310), (w,h), 5, 0,360, (71,55,95), -1, cv.LINE_AA)
    if h >= 5:
        cv.ellipse(out, (976,311), (w-2,h-3), 5, 0,360, (99,91,181), -1, cv.LINE_AA)
    if h >= 8:
        cv.ellipse(out, (976,310+h//2), (w-5,h//4), 5, 0,360, (151,161,242), -1, cv.LINE_AA)
    return out


# First question. Width and opening are in source pixels, timed to v1.wav.
# n tracks the face in the new take, f tracks the unchanged soundtrack.
VOWELS = [
    (160,7,3), (161,7,1), (162,7,2), (163,8,6), (164,9,7),  # 坐
    (165,8,3), (166,12,8), (167,11,6),                       # 在
    (168,7,2), (169,8,5),                                    # 这
    (170,8,3), (171,11,7), (172,12,8), (173,10,5),           # 张
    (174,8,2), (175,10,6), (176,11,8), (177,11,7), (178,9,4), # 凳
    (179,9,2), (180,10,3),                                   # 子
    (181,8,2), (182,8,2), (183,10,6), (184,12,8), (185,11,7),
    (186,10,5), (187,9,3), (188,8,1),                        # 上
]


def question(frame, n, f):
    if f < 160 or n < 6:
        return frame
    _, w, h = VOWELS[min(f - 160, len(VOWELS)-1)]
    x = 726 if n <= 7 else 727
    y = round(np.interp(n, [6,7,8,9,10,11,12,15,16], [287,289,291,295,297,298,299,299,300]))
    out = frame.copy()
    patch = out[y-16:y+17, x-16:x+17]
    dy, dx = np.mgrid[-16:17,-16:17].astype(np.float32)
    # Replace the persistent small open vowel using skin sampled on the
    # same cel. The support ends above the chin and before the hairline.
    blend = np.clip((15-np.hypot(dx,dy))/4,0,1)[:,:,None]
    t = (dy[:,:,None]+16)/32
    skin = (1-t)*patch[:1] + t*patch[-1:]
    patch[:] = np.rint(patch*(1-blend) + skin*blend)
    # Tilt with the jaw. A shallow upper arc and lower tongue line stay
    # inside the opening as the width changes between narrow and wide vowels.
    u = (.875*dx-.485*dy)/w
    v = .485*dx+.875*dy
    edge = np.sqrt(np.maximum(0, 1-u*u))
    top = -.78*h*edge - .35*u*u
    bottom = 1.08*h*edge - .35*u*u
    def paint(alpha, bgr):
        a = alpha[:,:,None]
        patch[:] = np.rint(patch*(1-a) + np.float32(bgr)*a)
    def ramp(z):
        return np.clip(.5 + z/1.35, 0, 1)
    side = w*(1-np.abs(u))
    lip = ramp(side)*ramp(v-top)*ramp(bottom-v)
    paint(lip, (93,69,135))
    if h > 1:
        inner = lip*ramp(side-1)*ramp(v-top-1.45)*ramp(bottom-v-.6)
        paint(inner, (119,105,205))
        paint(inner*ramp(v-h*(.04+.52*u*u)), (158,154,242))
    return out


# The smile is drawn in the local basis of the two mouth corners (source
# coordinates). During the lean the distance, roll and depth all change.
_GRIN_ANCHORS = {
    3: (763,611,840,587,11), 4: (763,611,840,587,11),
    5: (764,610,841,586,11), 6: (764,610,841,586,11),
    7: (764,610,841,586,11), 8: (764,610,841,586,11),
    9: (763,611,840,587,11), 10: (763,612,840,588,11),
    11: (763,613,840,589,11), 12: (763,613,841,589,11),
    13: (764,614,841,590,11), 14: (765,617,844,593,12),
    15: (766,618,844,594,12), 17: (766,618,845,593,12),
    20: (763,649,851,618,15), 21: (782,653,873,627,15),
    24: (819,647,909,626,15), 26: (823,634,919,611,15),
    27: (816,633,907,613,14), 28: (814,634,909,613,14),
    30: (818,639,909,618,15), 31: (821,639,913,618,15),
    32: (821,640,914,618,15), 34: (828,643,920,622,15),
    35: (828,645,920,624,15)
}

# Global exposure -> (span relative to smile, opening in pixels, visible teeth)
_GRIN_VOICE = {
    206: (.95,4,2), 207: (.95,10,4), 208: (.97,17,5), 209: (.9,13,4),  # 屁
    210: (.78,10,1), 211: (.57,16,0),                               # 股
    212: (.66,0,0), 213: (.56,14,0), 214: (.71,13,0),                               # 不
    215: (.89,14,4), 216: (.97,16,5), 217: (.93,7,3),               # 离
    218: (.94,19,4), 219: (.94,32,5), 220: (.94,27,6),             # 开
    221: (.86,11,5), 222: (.78,20,2), 223: (.64,16,0),             # 就
    224: (.81,10,4), 225: (.93,9,5), 226: (.96,19,6),              # 行
    227: (.98,24,6), 228: (.98,20,5), 229: (.98,12,5), 230: (.99,5,2)
}


def grin(im, idx, f):
    if f not in _GRIN_VOICE:
        return im
    span, h, teeth = _GRIN_VOICE[f]
    left, top, right, bottom, bow = _GRIN_ANCHORS[idx]
    w = np.hypot(right-left, bottom-top)
    c, s = (right-left)/w, (bottom-top)/w
    cx, cy = (right+left)/2, (bottom+top)/2
    x, y = round(cx), round(cy)
    out = im.copy()
    patch = out[y-42:y+64, x-66:x+66]
    yy, xx = np.mgrid[-42:64, -66:66].astype(np.float32)
    dx, dy = xx+x-cx, yy+y-cy
    u = (c*dx+s*dy)*2/w
    v = -s*dx+c*dy
    base = bow*np.maximum(0,1-u*u)*(1+.23*u)
    flat = v-base
    def ramp(z):
        return np.clip(.5+z/2,0,1)
    rgb = patch.astype(np.float32)
    def ink(a, color):
        k = a[:,:,None]
        rgb[:] = rgb*(1-k) + np.float32(color)*k
    # Replace only the closed smile line and gloss, using this frame's skin.
    use = np.clip((15-np.abs(flat-1))/6,0,1)*np.clip((1.2-np.abs(u))/.1,0,1)
    def sample(offset):
        return cv.remap(patch,xx+66+(flat-offset)*s,yy+42-(flat-offset)*c,
                        cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    t = np.clip((flat+16)/34,0,1)[:,:,None]
    ink(use,sample(-16)*(1-t)+sample(18)*t)

    clean = rgb.copy()
    # Keep higher corners on long vowels. Round the lips for 股、不 and 就.
    q = u/span
    rounded = np.clip((.87-span)/.32,0,1)
    arch = span*(1-.6*rounded)
    arc = np.maximum(0,1-q*q)
    center = bow*((1-arch)+arch*arc*(1+.22*q))
    upper = center - (.25+.18*rounded)*h*arc**(.76-.26*rounded)
    lower = center + (.78-.18*rounded)*h*arc**(.8-.28*rounded)
    end = (1-np.abs(q))*w*span/2
    gap = np.minimum(np.minimum(v-upper,lower-v),end)
    ink(ramp(gap+1.3), (92,60,131))
    ink(ramp(gap-.6), (97,72,158))
    tongue = ramp(v-center-h*(.23+.45*(q-.08)**2))
    ink(tongue*ramp(gap-.5), (148,138,231))
    ink(tongue*ramp(gap-2)*ramp(v-center-h*.42), (158,153,244))
    if teeth:
        ink(ramp(gap-1)*ramp(upper+teeth*arc**.62-v), (236,242,255))
    glow = np.exp(-((q-.35)/.085)**2-((v-lower-4)/1.1)**2)
    ink(.83*glow, (243,251,255))
    # Soften the stroke as the lips meet.
    k = .69 + .31*np.clip(h/11,0,1)
    patch[:] = np.rint(rgb*k + (1-k)*clean)
    return out


def lip_release(im, take, f):
    """Re-use mouth poses from the same take, leaving the head and hands live."""
    if 67 <= f < 75:
        # 薇斯纳: narrow the vowel, then hold the original closed line.
        # The chin stays down; place the cel relative to its current position.
        src, sx, sy, ty = [
            (22,704,554,556), (15,709,540,555), (13,712,532,554),
            (11,715,526,554)
        ][min(f-67,3)]
        tx, rx, ry = 703, 44, 33
    elif 271 <= f < 277:
        # 等一下: reopen on 下. Anchor by the upper lip as the jaw releases.
        src = [6,3,2,4,7,10][f-271]
        sx, sy = 779, 458
        tx, ty, rx, ry = 776, 457, 51, 46
    else:
        return im
    out = im.copy()
    old = out[ty-ry:ty+ry,tx-rx:tx+rx]
    new = take[src][sy-ry:sy+ry,sx-rx:sx+rx]
    dy, dx = np.mgrid[-ry:ry,-rx:rx].astype(np.float32)
    # Feather only in surrounding skin, away from line work and chin.
    a = np.clip(np.minimum(rx-np.abs(dx),ry-np.abs(dy))/10,0,1)
    old[:] = np.rint(old+(new.astype(np.float32)-old)*a[:,:,None])
    return out


def kissTint(im, i):
    im = _second_pass(im, i)
    if i < 9:
        return im
    # The new shot develops a strong yellow-green cast on the lower left
    # translucent wings. Keep the gold ribs, moving highlights and teal sleeve.
    patch = im[320:, :540]
    hsv = cv.cvtColor(patch, cv.COLOR_BGR2HSV)
    h, s, v = cv.split(hsv.astype(np.float32))
    y = np.arange(320,768)
    bound = np.interp(y, [320,370,432,480,560,615,640,768],
                          [370,411,450,470,523,536,509,480]).astype(np.float32)
    support = np.clip((bound[:,None]-np.arange(540,dtype=np.float32))/12, 0, 1)
    k = (np.clip((h-26)/9, 0, 1) * np.clip((84-h)/10, 0, 1)
         * np.clip((s-7)/20, 0, 1) * np.clip((v-168)/42, 0, 1))
    k = cv.GaussianBlur(k, (5,5), .9) * support
    hsv[:,:,0] = np.clip(174-(h-50)*.15, 169, 177)
    hsv[:,:,1] = np.clip(.56*s+5,0,88)
    rose = cv.cvtColor(hsv,cv.COLOR_HSV2BGR)
    out = im.copy()
    out[320:,:540] = np.rint(patch*(1-k[:,:,None])+rose*k[:,:,None])
    return out
