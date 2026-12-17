"""V3.8 isolated key, first+end and intermediate pose retakes, local GPU."""
import sys,os,json
from pathlib import Path
A=Path(__file__).resolve().parents[1]
R=A.parent/'t-20261217-165543-d3a82dd2'
P=A.parent/'t-20261217-193406-f97c435d'
sys.path.insert(0,str(P/'drafts'))
import keys_test as kt, motion_test as mt
K=A/'inputs/keys'
OUT=A/'results/retake'
kt.T=mt.T=A
kt.K=K
kt.OUT=mt.OUT=OUT
kt.tests={
 'kiss_end':('turn','B1',883206,'图<image1>是日系赛璐璐动画滑行中远景，请画同一镜头下一张关键姿势。参考<image2>中同一位成年女精灵飞吻前的手势、脸部五官和刘海。主体大小、构图、座椅、光线和衣着严格跟图一。她一直倒坐在向画面右侧滑动的小圆木凳上，躯干、下半身和双膝一直偏向画面左边，双脚并排抬起离地。上半身自然微微前倾，转头向镜头歪头，睁着两只翠绿色眼睛狡黠微笑，脸边的白手套移到嘴唇下方，手掌心朝上准备送飞吻，另一只手扶着凳子。长金发被风吹得高高飘向画面左方，薄翼轻扬。保留图一的全身景别，头顶到凳脚完整，不要特写，不要分格。')}
kt.tests['look_back']=('turn','B0',882623,'<image1>是这位成年精灵乘凳子倒滑的动画镜头。只把她的头扭向画面左边，低下巴用侧脸看向左边地面，脸朝向自己双脚的方向。闭嘴带浅笑，长尖耳和一只眼睛清晰。把图一脸旁的白手套放回大腿上，双手放在膝上。双腿朝画面左边，保持并拢，稍微抬起鞋尖，两只鞋都离地一点。保持图一的座位位置、镜头、躯干朝向、人物大小、服装、翅膀、金色长发飘向左边、背景速度线、色彩和全身构图，凳子稳稳贴地。<image2>只参考脸部侧面轮廓和鞋子。')
def plan(tag):
 params={
 'seat':('teapot',None,39,246880,"Fixed camera, medium frontal anime acting shot. A seated adult elf with long golden hair keeps both knees together and her hips firmly on the wood stool. She leans in with an inquisitive gentle tilt to screen right, glancing down at her seat and back up to a friend on screen right. Both pointing index fingers dip toward her seat at once. Her open eyes sparkle. She asks one short Mandarin question, 坐在这张凳子上？ With a small smile her mouth articulates the question then closes as she waits. Natural hair follow-through. Her hands keep pointing down. The tall porcelain teapot, cup, sugar and table stay still. Locked composition."),
 'turn_pair':('turn','kiss_end',39,875325,"Side tracking with a blonde adult elf riding BACKWARDS, travelling rapidly to the right through a sunlit arcade. Her waist, knees and toes remain turned to screen LEFT with her hips seated on the round stool for the WHOLE shot. Feet lift together. She turns just her head toward us with a mischievous smile. The gloved hand sweeps to her lips, ready to blow a kiss. Ponytail ripples in big waves streaming to screen left, her wings beat, skirt and ribbons lift in the wind. The windows streak past to the LEFT. Keep tracking the moving stool, no camera cuts.") }
 params['turn_back']=('look_back','turn',39,875325,params['turn_pair'][-1])
 a,b,n,seed,desc=params[tag]
 def img(name):return (OUT if name in kt.tests else K)/(name+'.png')
 files={'first.png':img(a)}
 if b:files['last.png']=img(b)
 pre=f'How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the {n/24:.2f}-second mark of the target video.' if b else 'For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.'
 prompt=pre+'\n\nintegrated_multimodal_description: [Shot 1] One uninterrupted high-end hand-drawn Japanese 2D cel anime cut. Precise thin colored linework, stable costumes, sharp clean eyes. Bright warm palace gallery in winter. '+desc+' No subtitles or text. Single continuous shot.\noverall_soundscape: Light cloth and air movement, soft interior ambience.\nnon_diegetic_music: N/A'
 job=dict(first='first.png',last='last.png' if b else None,prompt=prompt,frames=n,width=1344,height=768,seed=seed,**mt.h3.profile('FL2VA','standard',20))
 return files,job,mt.h3.build_graph(**job)
mt.plan=plan
if __name__=='__main__':
 tag=sys.argv[1]
 if tag=='look_back':
  main,ref,seed,prompt=kt.tests[tag]
  dest=OUT/(tag+'.png')
  rec=kt.ink.generate(K/(main+'.png'),dest,'qwen',prompt,1024,576,seed,references=[K/(ref+'.png')])
  dest.with_suffix('.json').write_text(json.dumps(rec,indent=2,ensure_ascii=False),encoding='utf8')
 elif tag in kt.tests:kt.run(tag)
 else:mt.shoot(tag)
