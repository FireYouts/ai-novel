"""Check high-contrast edges and temporal deltas against the unscaled master, no optical alignment."""
import cv2 as cv, numpy as np, sys,json
from pathlib import Path
cv.setNumThreads(3)
root=Path(__file__).resolve().parents[2]
ref=cv.VideoCapture(sys.argv[1])
dst=cv.VideoCapture(str(root/'exports/v001/film.mp4'))
starts=set(json.loads((root/'results/finish.json').read_text(encoding='utf8'))['history_reset'])
rows=[]
def grey(x):
    return cv.cvtColor(x,cv.COLOR_BGR2GRAY)
def unpaired(a,b):
    margin=cv.dilate(b,cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5)))
    return round(100*cv.countNonZero(cv.bitwise_and(a,cv.bitwise_not(margin)))/max(cv.countNonZero(a),1),4)
def edges(x):
    return cv.Canny(cv.GaussianBlur(x,(3,3),.78),88,168,L2gradient=True)
for n in range(768):
    ok,a=ref.read()
    done,b=dst.read()
    assert ok and done and a.shape[:2]==(576,1024) and b.shape[:2]==(1152,2048)
    a=grey(a)
    b=grey(cv.resize(b,(1024,576),interpolation=cv.INTER_AREA))
    ea,eb=edges(a),edges(b)
    residual=cv.absdiff(a,b)
    delta=None
    if n not in starts:
        delta=round(float(abs(cv.absdiff(a,old_a).mean()-cv.absdiff(b,old_b).mean())),4)
    old_a,old_b=a,b
    rows.append([n,unpaired(ea,eb),unpaired(eb,ea),round(residual.mean(),4),delta])
assert not ref.read()[0] and not dst.read()[0]
ref.release()
dst.release()
result=dict(unit='Y comparison at 1024x576. Canny edge loss and gain in %, within 2 px treated as matching. Cuts excluded from temporal delta only.',columns=['frame0','unpaired_src','unpaired_dst','mean_abs_luma_error','abs_change_in_mean_motion'],scores=rows)
for i,key in enumerate(result['columns'][1:],1):
    pairs=[(row[i],row[0]) for row in rows if row[i] is not None]
    data=[p[0] for p in pairs]
    result[key]=dict(median=round(float(np.median(data)),4),p95=round(float(np.percentile(data,95)),4),worst=sorted(pairs,reverse=True)[:6])
    print(key,result[key])
(root/'results/frame-comparison.json').write_text(json.dumps(result,ensure_ascii=False)+'\n',encoding='utf8')
