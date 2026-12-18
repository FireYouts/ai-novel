from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
def save(f,d): (root/f).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
cuts=[0,72,156,240,312,396,504,588,648,720]
beats=[
('先听海','冬港全景，灯塔居右','海面反光闪烁，海鸥掠过太阳。','镜头落向旅馆窗内。','浪声和高音琴键'),
('给餐巾找个新用途','桌面，左侧来手','孩子推着小船溜进桌面，指尖撤开。','第一艘小船停住，身边传来脚步。','布料滑动与两下脚步'),
('外婆发现小船','外婆近景，脸向左','外婆朝左下移眼，低头从眼镜上方看。','外婆盯着桌面。','低音应答后停顿'),
('以为要挨训','孩子近景，脸向右','女孩抬眼、合眼，缩到桌边。','孩子只敢从桌沿偷看。','短促木琴与衣料声'),
('大人也会玩','外婆特写，左下为孙女','眉眼放松，外婆微笑，垂头。','外婆在桌边弯下腰。','旋律轻轻回来，餐巾窸窣'),
('陪她出海','桌面同轴，左小右大','外婆的手从右推入第二艘船，撤手，两只船相伴。','第二艘船停在第一艘旁边。','摩擦声随船向左，亮音落在停船处'),
('这回不怕了','孩子近景，维持右向','女孩探出头，看船，再看外婆，笑开。','孩子的笑引向双人镜。','高声部答句'),
('祖孙同框','窗前中景，女孩左外婆右','两人俯向餐巾船，笑着相互靠近。','以两船为接点，进入想象。','双音与渐强的潮声'),
('抵达想象中的海','水面全景，回到开头的灯塔','两条船随浪摇晃，片名在天际出现。','在余晖中结束。','长音落入浪声')]
board=dict(schema='tv-cel/2',style='现代日系 TV 动画赛璐璐',canvas=[2048,1152],pilot='S06',edit_frames=720,
 look=dict(model='旅馆外婆盘发金丝眼镜，女孩栗色短发。',line='暖褐面线，发梢收尖',palette='铜橙与松绿',shadow='颌下和发际一层硬影',light='左上夕阳与海蓝反光'),shots=[],animatic_audio=[dict(file='inputs/music.wav',frames=[0,720],gain_db=0)],mix=dict(mode='replace',file='inputs/music.wav',source='原创琴曲与海风、布料拟音合成',gain_db=0))
start='日落，旅馆外。'
for j,(p,l,a,e,s) in enumerate(beats):
 sid='S%02d'%(j+1)
 n=cuts[j+1]-cuts[j]
 board['shots'].append(dict(id=sid,engine=dict(mode='External'),source='inputs/'+sid+'.mp4',animatic=dict(method='逐帧绘制预演',file='drafts/'+sid+'.mp4'),frames=n,use=[0,n],keys_ok=False,lines=[],purpose=p,layout=l,start=start,action=a,end=e,description=l+'。'+a,soundscape=s,refs={'space':dict(file='inputs/harbour.png',use='灯塔居右，夕照向左，沿同一海平线取景。'),'action':dict(use=a)}))
 start=e
if __name__=='__main__':
 save('drafts/board.json',board)
 save('drafts/acting.json',dict(gaze=[dict(range=[a,b],intent=s) for a,b,s in [(156,240,'外婆看向左下的小船'),(240,312,'孩子从船向右上偷看'),(312,396,'外婆眉梢放松，视线落向自己手边'),(504,588,'女孩惊喜抬眼看向右上'),(588,648,'两人相视后向小船低头')]]))
