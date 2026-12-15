"""Shot sheet, dialogue edit and subtitle export, in seconds on the 24 fps grid."""
import json, soundfile as sf
from voice import lines,script
import os
from pathlib import Path
v2=os.environ.get('EP001_DUB')=='2'
suffix='-v2' if v2 else ''
def take(i):
 candidate=Path(f'inputs/voice-v2/{i:02}.wav')
 if v2:
    assert candidate.exists(),candidate
    return candidate
 return Path(f'inputs/voice/{i:02}.wav')
FPS=24
cut="""0 slate 第十八条落板|Clap take eighteen
1.35 A1 捋链摆架势|Straighten the chain
2.54 N1 摊手自报身份|Ask for money
4.1 A2 冷眼索证|Demand ID
5.34 K1 递证|Present wallet
6.17 N2 验证|Check the badge
7.25 K2 拦住信封|Block envelope
8.08 A3 破功喊停|Break character
10.18 A4 片场追问|Call him out
11.93 B1 立正认领|Salute
14.1 rule 场记板翻面|Flip the slate
16.43 B2 扶额|Despair
18.7 board 偷移名签|Slide the magnet
21.28 G3 拦下换班|Veto the request
23.33 ring 来电|Phone rings
25 B3 接通免提|Listen on speaker
26.89 C1 挡嘴|Block the interruption
27.94 B4 装作老妪|Play the grandmother
31.37 B3 侧耳听|Listen closely
33.7 L1 切空门口|Empty doorstep
35.63 B4 试探接头方式|Probe for contact
37.98 C4 杯盖一指|Point with the lid
39.58 C2 抱出三盆|Carry three pots
42.12 B3 挂断揭底|Hang up
44.11 C4 派活|Give the cue
46.11 C3 交换眼色|Check the phone
47.37 N3 物证背签|Reveal evidence tag
49 time 二十分钟后|Twenty minutes later
50 pots 数三盆|Count pots
51.23 D1 抬手|Raise fist
51.94 knock 敲门|Knock twice
52.75 D3 听到身份|Freeze
54.2 M3 掉头被叫住|Turn to flee
55.22 E1 追出解释|Plead
57.45 M4 门后偷听|Eavesdrop
58.13 E2 追问钱款|Ask about cash
60.34 D2 拜托顶班|Beg
62.13 D3 索证|Ask for badge
64.25 E3 递证|Offer badge
65.22 D4 检查证件|Examine ID
67.61 E3 老实交代|Confess
69.13 E4 替他正链|Fix his chain
70.87 N2 验完还证|Give it back
72.55 K2 再拦一回|Stop payment
73.15 A3 又破功|Break again
74.95 F1 抢信封|Snatch cash
77 seal 发现道具|See stamp
78.19 K4 发现镜头|Spot lens
78.83 F2 瞳孔骤缩|Panic
79.6 F3 喊卡|Cut
80.7 F4 冒充演员|Play innocent
83.16 G3 质问|Challenge him
85.24 G1 抢答|Volunteer
86.3 G2 作证|Vouch
88.48 wrap 收工落板|Clap out
89.15 G4 交链|Hand off chain
90.86 shut 关门|Shut door
91.47 P2 自疑|Look back
92.93 peel 想摘签|Peel tag
93.65 A2 还有一人|One to go
95.64 N4 留花絮|Keep rolling
97.26 call 遮镜接听|Answer under cover
98.39 live 老人视角|Call begins
100.9 H1 追问地址|Check address
103.43 I2 耳语|Whisper
105 live3 再数盆|Count again
107 move 搬走一盆|Remove a pot
108.1 H2 搬走特写|Carry it away
109.12 live2 剩两盆|Only two now
111 H3 交换手机和盆|Exchange
113.37 return 放回一盆|Replace pot
114.45 H4 切前摄作证|Selfie witness
117.12 I1 亮证追问|Show badge
119.09 P1 金链露馅|Expose chain
120.24 P2 镜头抬起|Tilt to face
121.93 I3 伸手挡脸|Block lens
124.31 P3 诚恳回答|Remind him
126.2 P4 搭肩|Escort
127 I4 被带走|Walk away
128 J1 夜间剪辑|Night edit
129.25 Q3 放回金链|Return the chain
130.1 replay 回放抓捕|Replay arrest
131.18 credits 错误署名|False credit
132.99 J2 抗议|Protest
135.3 Q1 点回放|Select take
136.24 tape 第十八条回放|Play confession
138.19 Q2 申辩|Argue
140.46 J3 答应补字|Agree
141.87 fix 修改署名|Revise credit
144.83 hold 偷揭名签被按|Catch the finger
145.78 J4 反问|Who covers
147.55 month 三十天双班|Reveal thirty days"""
starts=[0,2.55,4.25,7.69,10.4,12.16,16.61,21.53,25.15,27.97,31.4,33.96,37.94,40.58,42.31,44.27,52.66,55.01,57.83,60.54,62.24,65.35,67.79,71.02,72.65,75.05,79.67,80.91,83.35,85.31,86.42,91.67,93.79,95.92,98.63,101.02,103.5,105.1,109.3,111.15,114.63,117.41,120.52,122.04,124.44,133.13,136.4,138.3,140.64,145.96]
def fr(t):return round(float(t)*FPS)
shots=[]
for row in cut.splitlines():
 t,key,label=row.split(' ',2);cn,en=label.split('|')
 shots.append(dict(id='S%03d'%(len(shots)+1),start=fr(t),key=key,zh=cn,en=en))
for i,s in enumerate(shots):s['end']=shots[i+1]['start'] if i<len(shots)-1 else 3600
cues=[]
for i,(role,state,words) in enumerate(lines[1:],1):
 f=fr(starts[i]);end=f+int(sf.info(take(i)).duration*FPS+.95)
 if v2:end=max(end,f+fr(sf.info(f'inputs/voice/{i:02}.wav').duration))
 if i+1<len(starts):assert end<fr(starts[i+1]),(i,end)
 cues.append(dict(id=i,role=role,state=state,text=words,start=f,end=end))
def tc(f):
 ms=round(f*1000/FPS)
 return f"00:{ms//60000:02}:{ms//1000%60:02},{ms%1000:03}"
if __name__=='__main__':
 from pathlib import Path
 assert len(cues)==49
 Path(f'exports/EP001{suffix}.srt').write_text(''.join(f"{i['id']}\n{tc(i['start'])} --> {tc(i['end']+2)}\n{i['text']}\n\n" for i in cues).rstrip()+chr(10),encoding='utf-8-sig')
 Path(f'results/cut{suffix}.json').write_text(json.dumps(dict(script=str(script),version='v007',fps=24,width=1280,height=720,method='新绘日式赛璐璐有限动画、程序摄影、分轨混音',shots=shots,cues=cues),ensure_ascii=False,indent=2),encoding='utf8')
 print(len(shots),len(cues))
