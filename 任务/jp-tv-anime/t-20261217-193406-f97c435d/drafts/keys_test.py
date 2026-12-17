"""Local Qwen 2.1 reference editing experiment, one GPU job per process."""
from pathlib import Path
import os, sys, asyncio, time, json, shutil, hashlib, tempfile
from PIL import Image
T=Path(__file__).resolve().parents[1]
K=T.parent/'t-20261217-165543-d3a82dd2/inputs/keys'
sys.path.insert(0,str(T.parents[2]))
from tools import tv_anime_ink as ink
OUT=T/'results/keys'
tests={
 'turn':('E1','B0',87051,'编辑图<image1>，修复唯一这位金发精灵的坐姿，保持她的五官、笑容、发色、飞扬向左的长马尾、白色手套、窗景光线与细腻日式赛璐璐画风。参考<image2>中同一角色自然的腰背长度和裙子与凳面接触关系。保持图一的倒坐滑行和双腿朝画面左下。重画肩部至膝盖的姿态为自然的向左前方侧坐，双肩打开，衣服正中的宝石和腰带正面、并拢的双膝均朝向画面左前方，观众能看到上衣的正面和腹部。臀部稳稳落在一张小圆木凳正中，两条大腿平行，膝盖和鞋尖向画面左方伸出。只有头稍微向镜头转，微笑看观众，一手抬到下巴旁。画面只有一个人物，一张凳子，完整头脚及凳脚都在画内。保留图一的横向构图和速度感。'),
 'seat':('C1','C0',87052,'修改<image1>金发精灵的坐姿为自然正面端坐，镜头稍微拉远至膝盖以下。保持图一表情、五官、耳朵、头饰、发型、衣服、手套和双手向下指的动作。肩、胸、腰、骨盆和膝盖都朝向镜头，腰腹自然伸展，腰带下有完整自然的蓬松深绿色裙摆，双膝并拢朝前，两条小腿并排垂下。臀部稳稳落在一张深胡桃木圆凳中央，露出凳面前缘，两手食指向下指着凳子两侧。右侧茶桌仍在手肘高度。将图一桌上的壶换成<image2>左下角那只同款高身金边白瓷茶壶。仅参考图二的壶，不出现其他角色。保留图一明亮色调、窗景与日式赛璐璐画风。')}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(tag):
 a,b,seed,prompt=tests[tag]
 OUT.mkdir(exist_ok=True)
 dest=OUT/(tag+'.png')
 if dest.is_file():raise FileExistsError(dest)
 status=ink.doctor('qwen')
 assert status['ok'],status
 job=dict(model='qwen',prompt=prompt,width=1024,height=576,seed=seed)
 orig=ink.graph
 def graph(**kw):
  nodes=orig(**kw)
  nodes['50']=dict(class_type='LoadImage',inputs={'image':'ref.png'})
  enc=next(z for z in nodes.values() if z['class_type']=='TextEncodeQwenImage21')
  enc['inputs']['images.image_2']=['50',0]
  return nodes
 ink.graph=graph
 os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
 os.chdir(status['comfy'])
 started=time.monotonic()
 with ink._exclusive(),tempfile.TemporaryDirectory(prefix='model-sheet-') as w:
  work=Path(w)
  for fn,code in [('guide',a),('ref',b)]:
   shutil.copyfile(K/(code+'.png'),work/(fn+'.png'))
  (work/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf8')
  asyncio.run(ink._worker(work))
  out,=work.glob('ink_*.png')
  with Image.open(out) as im:im.load();size=im.size
  shutil.copyfile(out,dest)
  meta=dict(input_keys={k:sha(K/(k+'.png')) for k in [a,b]},size=size,seconds=round(time.monotonic()-started,2),sha256=sha(out),graph=graph(**job))
  dest.with_suffix('.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
  print(tag, size,meta['seconds'])
if __name__=='__main__':run(sys.argv[1])
