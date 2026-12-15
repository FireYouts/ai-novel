"""Recheck the audio edition and the two lossless stems without remuxing any media."""
import hashlib
import json
import re
from fractions import Fraction

import numpy as np
from scipy.signal import correlate

from verify import FFMPEG, FPS, OUT, ROOT, SOURCE, run
from verify_flat import digest, loudness

EXPORT = ROOT / "exports"
OLD = EXPORT / "挽昼-余晖-横屏.mp4"
MOVIE = EXPORT / "挽昼-余晖-音效版.mp4"
MASTER = EXPORT / "余晖-混音.flac"
FX = EXPORT / "余晖-音效.flac"
MUSIC = EXPORT / "余晖-配乐.flac"
REPORT = OUT / "余晖音效核验.json"
RATE, FRAMES = 48000, 2395
SAMPLES = FRAMES * RATE // FPS
START = 3178000  # continuous source playback from 66.208333333 seconds at 48 kHz


def video(path):
    fields = ("stream=codec_name,width,height,avg_frame_rate,time_base,duration_ts,"
              "extradata_hash,sample_aspect_ratio,pix_fmt,color_range,color_space,"
              "color_transfer,color_primaries:packet=pts,dts,duration,size,flags,data_hash")
    probe = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v:0",
                           "-show_packets", "-show_entries", fields, "-show_data_hash",
                           "sha256", "-of", "json", path).stdout)
    stream, packets = probe["streams"][0], probe["packets"]
    payload = [(p["data_hash"], p["size"], p["flags"]) for p in packets]
    clock = [(p["pts"], p["dts"], p["duration"]) for p in packets]
    return stream, payload, clock


def hash_table(table):
    return hashlib.sha256(json.dumps(table, separators=(",", ":")).encode("ascii")).hexdigest()


def check_video(checks):
    previous, old_data, old_clock = video(OLD)
    stream, data, clock = video(MOVIE)
    tb = Fraction(stream["time_base"])
    # Packet PTS may be out of order because H.264 reorders B-frames.
    tick = 1 / (tb * FPS)
    proc = run(*FFMPEG, "-v", "error", "-err_detect", "explode", "-i", MOVIE,
               "-map", "0:v:0", "-fps_mode", "passthrough", "-progress", "pipe:1",
               "-f", "null", "-")
    count = int(re.findall(rb"(?m)^frame=(\d+)", proc.stdout)[-1])
    prior = json.loads((OUT / "余晖核验.json").read_text(encoding="utf-8-sig"))
    old_sha = digest(OLD)
    checks.update({
        "第六版符合原核验记录": old_sha == prior["sha256"] and prior["通过"],
        "视频编码参数及头数据一致": previous == stream and bool(stream["extradata_hash"]),
        "逐包SHA256与大小及标记一致": old_data == data and len(data) == FRAMES,
        "逐包PTS与DTS及时长一致": old_clock == clock and previous["time_base"] == stream["time_base"],
        "画幅帧率正确": (stream["width"], stream["height"], Fraction(stream["avg_frame_rate"]))
                       == (1920, 1080, FPS),
        "显示帧号连续且时长准确": sorted(p for p, _, _ in clock) == [n*tick for n in range(FRAMES)]
                            and all(d == tick for _, _, d in clock)
                            and stream["duration_ts"] == FRAMES*tick,
        "全部视频帧解码无错误": count == FRAMES and not proc.stderr.strip(),
    })
    return {"对照成片": OLD.name, "对照成片sha256": old_sha, "完整解码帧数": count,
            "参数": stream, "时间基秒": float(tb), "时长秒": float(tb*stream["duration_ts"]),
            "包数量": len(data), "视频包哈希表sha256": hash_table(data),
            "原版包哈希表sha256": hash_table(old_data), "时间戳表sha256": hash_table(clock),
            "原版时间戳表sha256": hash_table(old_clock)}


def pcm(path, start=0):
    graph = f"aresample={RATE},atrim=start_sample={start}:end_sample={start+SAMPLES}"
    data = run(*FFMPEG, "-v", "error", "-i", path, "-map", "0:a:0", "-af", graph,
               "-ac", "2", "-f", "f32le", "pipe:1").stdout
    samples = np.frombuffer(data, dtype="<f4").reshape(-1,2)
    if not np.isfinite(samples).all() or not samples.size:
        raise ValueError(f"{path.name} 缺失有效音频数据")
    return samples


def inspect_track(path, samples):
    stream, = json.loads(run("ffprobe", "-v", "error", "-select_streams", "a",
                            "-show_streams", "-of", "json", path).stdout)["streams"]
    return {"文件": path.name, "sha256": digest(path), "编码": stream["codec_name"],
            "位深": int(stream.get("bits_per_raw_sample", 0)) or None,
            "采样率": int(stream["sample_rate"]), "声道数": stream["channels"],
            "音轨起点秒": float(stream.get("start_time",0)),
            "容器样本数_每声道": round(stream["duration_ts"]*Fraction(stream["time_base"])*RATE),
            "解码样本数_截去编码填充后": len(samples), **loudness(path)}


def alignment(track, ref):
    # Positive lag means the inspected track is later than the reference.
    cross = correlate(track.mean(axis=1), ref.mean(axis=1), mode="full", method="fft")
    lag = int(np.argmax(cross)) - (len(ref)-1)
    left, right = track[max(lag,0):], ref[max(-lag,0):]
    n = min(len(left),len(right))
    corr = []
    for k in (0,1):
        u,v = left[:n,k],right[:n,k]
        score = float(np.corrcoef(u,v)[0,1]) if min(u.std(),v.std())>0 else 0.
        corr.append(round(score,6))
    return {"偏移样本": lag, "偏移毫秒": round(1000*lag/RATE,5), "重合样本数": n, "左右相关系数": corr}


def rms_db(x):
    return round(float(10*np.log10(max(1.e-14,np.mean(np.square(x),dtype=np.float64)))),2)


def fx_detail(fx, master, music):
    # Project out local music gain before comparing the quieter sound design.
    # A separate fit per 50 ms tolerates intentional ducking in the mix.
    n = min(len(fx),len(master),len(music)) // 2400 * 2400
    m = music[:n].reshape(-1,4800)
    power = np.sum(m*m,axis=1,keepdims=True)+1.e-12
    def remove_music(x):
        a = x[:n].reshape(m.shape)
        return (a-m*np.sum(a*m,axis=1,keepdims=True)/power).reshape(-1,2)
    residual = alignment(remove_music(master),remove_music(fx))
    slices = []
    for title, a, b in [
            ("开门",3.50,4.45), ("近景掠过",9.6,10.45), ("飞鸟入画",772/60,13.6),
            ("滑翔",13.6,14.0), ("飞鸟掠过塔顶",14.0,878/60),
            ("红影",15.8,16.8), ("提步",18.30,18.60), ("落地",18.60,1124/60),
            ("蓝光",1124/60,19.45), ("黑白冲击",23.35,23.95), ("突围",28.0,28.65),
            ("最后爆发",32.8,34.15), ("同伴",35.15,37.18), ("微笑",37.18,FRAMES/FPS)]:
        first = round(a*RATE)
        section = fx[first:round(b*RATE)]
        peak = first + int(np.abs(section).argmax())//2
        slices.append({"画面": title, "区间秒": [round(a,5),round(b,5)],
                       "音效左右RMS_dBFS": [rms_db(ch) for ch in section.T],
                       "音效绝对峰值时刻秒": round(peak/RATE,5)})
    return {"分轨RMS_dBFS": rms_db(fx), "左右之差RMS_dBFS": rms_db(fx[:,0]-fx[:,1]),
            "分轨核对方法": "每50毫秒从混音和效果中分别扣除原曲线性分量，比较两路残余信号。区间峰值仅用于定位试听。",
            "混音残余相对分轨": residual, "试听窗口": slices}


def main():
    checks = {}
    video_report = check_video(checks)
    song, mix, fx, aac = pcm(SOURCE,START), pcm(MASTER), pcm(FX), pcm(MOVIE)
    m, f, a = [inspect_track(path,x) for path,x in [(MASTER,mix),(FX,fx),(MOVIE,aac)]]
    encoded, music = alignment(aac,mix), alignment(aac,song)
    detail = fx_detail(fx,mix,song)
    bed = pcm(MUSIC)
    music_stem = inspect_track(MUSIC,bed)
    error = float(np.max(np.abs(mix.astype(float)-bed-fx)))
    fold = (rms_db(mix.mean(axis=1))-rms_db(mix))
    detail.update({"配乐加音效复原混音的最大误差":error,"混音折叠单声道相对电平dB":round(fold,3)})
    checks["配乐分轨匹配且叠加还原混音"] = (
        music_stem["编码"]=="flac" and music_stem["位深"]==24 and
        music_stem["声道数"]==2 and music_stem["采样率"]==RATE and
        music_stem["容器样本数_每声道"]==len(bed)==SAMPLES and error <= 2**-22)
    checks["混音折叠单声道无明显电平损失"] = fold > -3
    residual = detail["混音残余相对分轨"]
    checks.update({
        "全部轨道为48kHz立体声": all(t["采样率"] == RATE and t["声道数"] == 2 for t in (a,m,f)),
        "无损混音和独立音效": all(t["编码"] == "flac" and t["位深"] == 24
                           and t["容器样本数_每声道"] == t["解码样本数_截去编码填充后"] == SAMPLES for t in (m,f)),
        "成片AAC时长与起点": a["编码"] == "aac" and a["音轨起点秒"] == 0
                        and abs(a["容器样本数_每声道"]-SAMPLES) <= 1 and len(aac) == SAMPLES,
        "成片与混音真峰值不高于负1dBTP": max(m["真峰值dBTP"],a["真峰值dBTP"]) <= -1,
        "成片吻合无损混音": abs(encoded["偏移样本"]) <= 1 and min(encoded["左右相关系数"]) > .98,
        "配乐同步原曲": abs(music["偏移样本"]) <= 2 and min(music["左右相关系数"]) > .85
                    and music["重合样本数"] > SAMPLES-RATE//20,
        "实际混入独立音效": abs(residual["偏移样本"]) <= 2 and min(residual["左右相关系数"]) > .50,
    })
    report = {"通过": all(checks.values()), "检查": checks, "视频": video_report, "成片": a,
              "混音": m, "配乐分轨":music_stem, "音效": {**f,**detail}, "成片相对混音": encoded,
              "原曲": SOURCE.name, "原曲起点秒": START/RATE, "成片相对原曲": music,
              "时基说明": "音频在48kHz下互相关，正偏移代表待测音频较晚。只比较原曲实际存在的采样。"}
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("余晖音效", [k for k,v in checks.items() if not v] or "通过", a, encoded, music, residual)
    return int(not report["通过"])


if __name__ == "__main__":
    raise SystemExit(main())
