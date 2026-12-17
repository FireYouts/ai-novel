"""Rebuild the two motion experiments from the Qwen trials. All frame numbers start at 0."""
from trial import ROOT, FILM, BASE, OLD, STATION, GROUP, PAGE, tv, finish, geo
from tools import tv_anime_patch as patch
from pathlib import Path
import argparse
import subprocess as sp

import numpy as np
from PIL import Image
from scipy import ndimage as nd

FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]
OUT = ROOT/"exports"
RESULTS = ROOT/"results"
TRUTH = tv.READ(STATION/"truth.json")
TIMES = [c["span"][0] for c in GROUP["cells"]] + [20]
PICK = {"face": "B", "building": "B"}


def eye_matte(path):
    # One feathered shape per pose, each enclosing the entire iris and both lids.
    # Coordinates are local to the 624×592 crops. No painted face contour or jaw.
    centers = [(194, 277), (187, 286), (175, 292), (167, 300)]
    y, x = np.mgrid[:592, :624]
    result = Image.new("L", (1248, 1184))
    for i, (cx, cy) in enumerate(centers):
        xx = (x-cx)/89
        yy = (y-cy+.18*(x-cx))/68
        edge = np.clip((1-xx**4-yy**4)*1.6, 0, 1)
        alpha = (255*(edge**2)*(3-2*edge)).round().astype("uint8")
        result.paste(Image.fromarray(alpha), (i%2*624, i//2*592))
    result.save(path)


def eyelid_matte(path, controlled=False):
    """Trace the four visible eye shapes in the existing clean-up; exclude the nose and bangs."""
    from PIL import ImageDraw, ImageFilter
    drawing = Image.new("L", (1248, 1184))
    polygons = [
        [(79,63),(105,52),(177,46),(222,52),(274,73),(238,117),(176,194),(120,190),(116,134),(78,120)],
        [(70,69),(106,62),(170,58),(211,62),(264,82),(230,121),(166,199),(128,198),(107,139),(68,127)],
        [(49,91),(78,75),(144,69),(181,73),(245,104),(199,143),(143,223),(105,214),(97,157),(50,143)],
        [(43,104),(70,88),(117,77),(172,80),(231,103),(218,129),(118,225),(91,219),(75,170),(43,154)],
    ]
    if controlled:
        polygons = [
            [(67,72),(115,40),(203,35),(269,67),(286,96),(205,181),(129,208),(90,145),(65,135)],
            [(45,89),(88,61),(167,46),(209,50),(259,90),(194,167),(146,217),(99,205),(81,168),(44,158)],
            [(44,107),(82,75),(173,50),(232,83),(254,108),(169,205),(127,230),(83,184),(36,158)],
            [(32,111),(63,85),(152,65),(204,82),(234,113),(179,201),(131,236),(83,235),(66,183),(27,165)],
        ]
    for j, polygon in enumerate(polygons):
        points = [(624*(j%2)+80+round(x/1.5), 592*(j//2)+200+round(y/1.5)) for x,y in polygon]
        ImageDraw.Draw(drawing).polygon(points, fill=255)
    drawing.filter(ImageFilter.GaussianBlur(3.5)).save(path)


def prep(scene):
    path = ROOT/"revisions"/scene
    path.mkdir(exist_ok=True, parents=True)
    base = path/"plate.mp4"
    if scene == "face":
        # Decode losslessly to a 1 s excerpt. Do not trim B frames on packet boundaries.
        for src, dest in [(BASE, base), (FILM, path/"A.mp4")]:
            if not dest.exists():
                sp.run([*FF, "-i", src, "-t", "1", "-c:v", "libx264", "-crf", "0", "-preset", "fast",
                        "-c:a", "copy", "-movflags", "+faststart", dest], check=True)
                finish.timing(dest, 24)
        holds = [i for i in tv.READ(OLD/"exports/v004/composite.json")["holds"] if i < 24]
        group = GROUP.copy()
        offsets = group.pop("offsets")
        return path, base, group, offsets, holds, 24, [2048, 1152], PAGE/"guide.png"

    cells = [dict(frame=c["span"][0], span=c["span"], eyes="keep") for c in TRUTH["cells"]]
    group = dict(crop=[640, 512, 0, 0], cells=cells, track=0)
    holds = [i for i in range(20) if i not in TIMES]
    guide = STATION/"guide.png"
    if not base.exists():
        # Source contains four discrete exposures, each with the exact authored camera translation.
        streams = []
        for i, cell in enumerate(cells):
            a, b = cell["span"]
            streams.append(f"[p{i}]crop=640:512:{i%2*640}:{i//2*512},loop=loop={b-a-1}:size=1:start=0,"
                           f"setpts=N/24/TB[c{i}]")
        graph = ("[0:v]split=4[p0][p1][p2][p3];"+";".join(streams)+";"
                 "[c0][c1][c2][c3]concat=n=4:v=1:a=0,settb=1/24,setpts=N,"
                 "scale=iw:ih:out_color_matrix=bt709:out_range=tv,format=yuv420p[out]")
        sp.run([*FF, "-framerate", "24", "-i", guide, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                "-filter_complex", graph, "-map", "[out]", "-map", "1:a", "-t", "0.833333333",
                "-r", "24", "-colorspace", "bt709", "-color_range", "tv", "-c:v", "libx264", "-crf", "0",
                "-c:a", "aac", base], check=True)
        finish.timing(base, 20)
    return path, base, group, [[0, 0]]*20, holds, 20, [640, 512], guide


def measure_face(im):
    """Nose and outer ear from the same two luma components on the original HD canvas."""
    mark = nd.label(im[372:503, :260] > 125)[0]
    region = mark == mark[73, 221]
    x = int(np.where(region)[1].min()) + 500
    ear = nd.binary_opening(im[223:448, 452:642] > 125, iterations=2)
    labels = nd.label(ear)[0]
    u = int(np.where(labels == np.bincount(labels.ravel())[1:].argmax()+1)[1].max()) + 952
    return [x, u, u-x]


def measure_walls(im, n):
    """Median edge displacement at three facade scanlines. Includes ink stroke width."""
    cell = next(c for c in TRUTH["cells"] if c["span"][0] <= n < c["span"][1])
    edges = []
    for line in cell["lines"]:
        y = line["y"]
        dif = np.diff(im[y-3:y+4].mean(0))
        row = []
        for u, sign in zip(line["gradient_x"], (-1, 1)):
            # Find the outer wall. Interior window bars may be darker than the wall.
            from scipy.signal import find_peaks
            left = int(u)-30
            peaks, _ = find_peaks(sign*dif[left:left+61], height=18, distance=4)
            if not len(peaks):
                raise ValueError(f"Unresolved exterior edge at {n=} {y=} {u=}")
            row.append(left+int(peaks[0 if sign < 0 else -1])+.5)
        edges.append(row)
    a, b = np.median(edges, axis=0)
    return [float(a), float(b), float(b-a)]


def landmarks(scene, movie, wh, count):
    vals = []
    for n, frame in enumerate(patch._luma(movie, *wh, count)):
        vals.append(measure_face(frame[100:800, 500:1180]) if scene == "face" else measure_walls(frame, n))
    return vals


def evaluate(scene, variant):
    path, base, group, offsets, holds, frames, wh, guide = prep(scene)
    canvas = dict(frames=frames, canvas=wh, cuts=[], holds=holds, groups=[dict(group, guard=True)])
    movie = path/(variant+".mp4")
    ink = path/(variant+".png")
    if variant == "A" and scene == "face":
        ink = PAGE/"ink.png"
    mattes = [None]
    if variant == "D":
        ink = path/(PICK[scene]+".png")
        mattes = [path/"mask.png" if scene == "face" else STATION/"mask.png"]
        if scene == "face" and not mattes[0].exists():
            eye_matte(mattes[0])
    if variant in ("R", "R2", "D2", "D3"):
        assert scene == "face"
        donor = "C" if variant.startswith("D") else "A"
        ink = path/"C.png" if donor == "C" else OLD/"inputs/tone5/ink1.png"
        mattes = [path/"mask.png"]
        if variant == "R2":
            mattes = [path/"eyelid.png"]
            if not mattes[0].exists():
                eyelid_matte(mattes[0])
        if variant == "D3":
            mattes = [path/"lineart-eyelid.png"]
            if not mattes[0].exists():
                eyelid_matte(mattes[0], controlled=True)
        frames_a, frames_ref = [list(patch._luma(p, *wh, 20)) for p in (path/(donor+".mp4"), base)]
        shifts = []
        for c, (cx, cy) in zip(group["cells"], [(194,277), (187,286), (175,292), (167,300)]):
            n = c["frame"]
            x, y = 538+cx-63, 124+cy-42
            target = frames_a[n][y:y+84, x:x+126].astype(float)
            shifts.append(patch._match(target, frames_ref[n], x, y, 26))
        offsets = finish.position(dict(group, shifts=shifts), offsets)
        tv.WRITE(path/(variant+".json"), dict(source=tv.digest(ink), shifts=shifts, offsets=offsets))
    if not movie.exists():
        patch.compose(base, base, movie, [group], [ink], [offsets], holds, mattes=mattes)
    finish.check_plate(movie, canvas, finish.audio_hash(base))
    if mattes[0]:
        finish.matte_tools().validate(mattes[0], group, wh, offsets)
    analysis = finish.audit_geometry(base, movie, canvas, [offsets], mattes)
    if scene == "face" and variant == "A":
        analysis["old_sheet_after_grading"] = geo.compare(guide, OLD/"inputs/tone5/ink1.png")
    analysis["drawing"] = geo.compare(guide, ink)
    ref = landmarks(scene, base, wh, frames)
    vals = landmarks(scene, movie, wh, frames)
    residual = np.array(vals)-ref
    a = np.diff(np.asarray(vals), axis=0)
    extra = np.diff(residual, axis=0)
    steps = [k for k in TIMES[1:] if k < frames]
    data = dict(movie=tv.digest(movie), drawing=tv.digest(ink), reference=tv.digest(base),
                matte=tv.digest(mattes[0]) if mattes[0] else None, fps=24, frames=frames,
                fps_audio_checked=True, columns=["left", "right", "width"], plate=ref, candidate=vals,
                joins=steps, width_changes=[int(a[k-1, 2]) for k in steps],
                excess_width_changes=[int(extra[k-1, 2]) for k in steps],
                peak_extra_width_px=float(np.max(abs(extra[:, 2]))),
                peak_width_error_px=float(np.max(abs(residual[:, 2]))),
                peak_edge_error_px=float(np.max(abs(residual[:, :2]))),
                drawing_ok=analysis["drawing"]["ok"], movie_ok=analysis["ok"])
    tv.WRITE(RESULTS/f"{scene}-{variant}.json", dict(measures=data, geometry=analysis))
    print(scene, variant, data["drawing_ok"], data["movie_ok"], data["width_changes"],
          data["excess_width_changes"], data["peak_edge_error_px"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scene", choices=["face", "building"])
    parser.add_argument("variants")
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)
    for v in ([args.variants] if args.variants[-1].isdigit() else args.variants):
        evaluate(args.scene, v)
