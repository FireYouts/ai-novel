"""Verify the plain letterbox, retained picture and original AAC of cut eight."""
import json
from fractions import Fraction
import av
import numpy as np

from afterglow import CLEAN, SOUND, LENGTH, OUT
from verify import FPS, run
from verify_flat import digest


def packets(path):
    fields = ("stream=codec_name,time_base,duration_ts,channels,sample_rate,extradata_hash:"
              "packet=pts,dts,duration,size,data_hash")
    return json.loads(run("ffprobe","-v","error","-select_streams","a:0",
        "-show_packets","-show_streams","-show_entries",fields,"-show_data_hash","sha256",
        "-of","json",path).stdout)


def pictures(path):
    with av.open(str(path)) as src:
        v = src.streams.video[0]
        v.thread_type, v.thread_count = "AUTO", 4
        assert (v.width,v.height,v.average_rate)==(1920,1080,FPS)
        for i, f in enumerate(src.decode(v)):
            assert f.pts*f.time_base == Fraction(i,FPS) and f.format.name=='yuv420p'
            plane = f.planes[0]
            y = np.frombuffer(plane,np.uint8).reshape(-1,plane.line_size)[:1080,:1920]
            yield y


def main():
    old = json.loads((OUT/'余晖音效核验.json').read_text(encoding='utf8'))
    a,b=packets(SOUND),packets(CLEAN)
    peaks,errors=[],[]
    for left,right in zip(pictures(SOUND),pictures(CLEAN),strict=True):
        peaks.append((left[:112].max(),right[:112].max(),right[968:].max(),
                      right[36:98,1616:1884].max()))
        delta=np.subtract(left[119:961:4,::4],right[119:961:4,::4],dtype=np.int16)
        errors.append(float(np.mean(np.abs(delta))))
    before,top,bottom,region=map(int,np.max(peaks,axis=0))
    checks = {
        '音效版与上次核验一致': old['通过'] and digest(SOUND)==old['成片']['sha256'],
        '视频时序与帧数一致': len(peaks)==LENGTH,
        '核对原水印及上下边亮度': before>100 and max(top,bottom,region)<=22,
        '各帧有效画面一致': max(errors)<4.,
        'AAC数据及时间戳一致': a==b and len(b['packets'])>0,
    }
    data = {'通过':all(checks.values()),'检查':checks,'文件':CLEAN.name,'sha256':digest(CLEAN),
            '画幅':[1920,1080],'帧率':FPS,'帧数':len(peaks),'时长秒':len(peaks)/FPS,
            '原上边峰值Y':before,'净版上边峰值Y':top,'净版下边峰值Y':bottom,
            '原角标范围净版峰值Y':region,'有效区最大单帧平均灰阶差':round(max(errors),5),
            '有效区平均灰阶差':round(float(np.mean(errors)),5),'AAC包数':len(b['packets']),
            '方法':'逐帧检查上下各112行和右上角水印区，视频黑色亮度值为16。有效区从第119行起，高842行，每四行四列取样，与第七版比较。逐包核对AAC散列、起止时间与配置。'}
    (OUT/'余晖无水印核验.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(data)
    return int(not data['通过'])


if __name__=='__main__':
    raise SystemExit(main())
