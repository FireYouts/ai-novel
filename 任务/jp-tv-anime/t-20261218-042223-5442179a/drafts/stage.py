"""Assemble the board and the three on-model camera poses for the joint performance."""
from plan import root,cuts
import json,sys
old=root.parent/'t-20261218-014737-504da841'
def read(f):return json.loads(f.read_text(encoding='utf8'))
def save(f,v): (root/f).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
events=[
 ('看海港','海面亮纹向近处传播，海鸥经过。','视线随光带切回木桌。','潮声、钢片琴和鸥声。'),
 ('偷偷玩','孩子从左侧送出红船，船身先停，松指后收回手。','红船停在左侧，脚步逼近。','擦桌声随运动停下，脚步从右入。'),
 ('察觉','外婆先转眼、再略压下巴，低头看向左下，在等待中收住。','外婆严肃地看着左下。','低音落下，旋律变轻。'),
 ('担心','女孩从桌面望向外婆，怯怯移开眼睛，试探着再看她。','女孩等待右上方的回答。','琴音收短，移眼不配衣料声。'),
 ('松动','外婆的表情松弛，微笑垂眼，准备回应。','外婆笑着看向桌面。','和弦回来，袖子轻响。'),
 ('加入','蓝船从右入，停在红船旁，手指放开，镜头留在两船上。','两船并排，蓝船停在右侧。','摩擦声在高音附近停下。'),
 ('看懂','先看右下的新船，略停，抬眼向右上找外婆，嘴角微扬。','女孩睁眼看着右上方的外婆，头未垂下。','高音答句，留出看清的时间。'),
 ('回应','对视后外婆先向桌面俯身，孩子随后靠近，停在共同的笑容里。','两人俯身微笑，下方红左蓝右。','两次轻衣响，浪声提前进来。'),
 ('想象','两船沿着相同的透视向远方漂，片名浮现。','海面、远航与淡出。','琴音收束，海声淡去。')]
if __name__=='__main__':
 board=read(old/'drafts/board.json')
 board['pilot']='S08'
 prev='港口，夕照。'
 for i,s in enumerate(board['shots']):
  purpose,action,end,sound=events[i]
  n=cuts[i+1]-cuts[i]
  if i in [1,5]:s['layout']='同一张木桌，机位固定，红左蓝右。'
  s.update(frames=n,use=[0,n],keys_ok=False,purpose=purpose,start=prev,end=end,action=action,description=s['layout']+'。'+action,soundscape=sound)
  s.pop('key_review',None)
  s['refs']={'action':{'use':action},'continuity':{'use':prev+' '+end}}
  s['animatic']['method']='带声动态分镜，预演画面不入轨'
  prev=end
 board['mix']['source']='原琴曲主题与重新对位的脚步、桌面和衣料、港口声场'
 save('drafts/board.json',board)
 save('drafts/acting.json',dict(gaze=[dict(range=[cuts[i],cuts[i+1]],intent=events[i][1]) for i in (2,3,4,6,7)]))
 trial=read(old/'drafts/S81.json')
 trial['pilot']='S82'
 s=trial['shots'][0]
 s.update(id='S82',purpose='分开起动，保留最后的对视和一起靠近',start=events[6][2],end=events[7][2],action=events[7][1],
          key_review='起点两人对望，F36 中间姿势为女孩仍抬眼、外婆已先弯腰，终点笑容和耳坠在上方，预留桌面贴合两船。中图接缝限于参考，不入轨。',
          last='inputs/land.png',guides=[dict(frame=36,file='inputs/lead.png')],
          description='Single locked camera. Traditional hand-drawn Japanese 2D TV anime. Crisp colored outlines and clean cel shading. A quiet, affectionate exchange in three fluid beats. The girl on the left smiles up at the woman on the right. FIRST only the elderly woman gently leans forward and down in a smooth arc, smiling and closing her eyes, her gold oval spectacles stay firmly on the bridge of her nose. Her pearl earrings follow with a small delayed swing. The child keeps watching her. THEN the child imitates her with a little delighted dip, eyes curving into a closed smile as the short hair follows with a soft bounce. They settle together just above the edge of the table. Unhurried, gentle ease in and ease out, stable proportions. Closed lips throughout. Their hands stay below the table. Empty wooden table, steady lighting, motionless background.')
 s['refs']['action']['use']=s['action']
 save('drafts/S82.json',trial)
