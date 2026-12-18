from plan import board,save,root
import subprocess,sys
def expose(name,num,n,review,prompt):
 target='inputs/'+name+'-C.png'
 subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(root/('inputs/'+name+'.png')),'-vf','crop=trunc(min(iw/7\\,ih/4))*7:trunc(min(iw/7\\,ih/4))*4,format=rgb24',str(root/target)],check=True)
 shot=board['shots'][{31:2,41:3,81:7}[num]].copy()
 shot.pop('source');shot.pop('animatic')
 sid='S'+str(num)
 shot.update(id=sid,first=target,frames=n,use=[0,n],seed=8328+num,engine=dict(mode='FL2VA',sampler='standard',steps=20),keys_ok=True,key_review=review,description='Locked camera single continuous shot. Hand-drawn Japanese TV anime, precise 2D cel shading. '+prompt,soundscape='A distant soft sea breeze in the quiet room. No voices, no music.')
 new=dict(board,shots=[shot],pilot=sid,canvas=[1344,768],edit_frames=n)
 del new['mix'],new['animatic_audio']
 save('drafts/'+sid+'.json',new)
if sys.argv[1]=='31':
 expose('matron',31,90,'外婆右侧三分面，细金镜架，耳坠与盘发有光，眉心收紧，左侧窗帘留有视线空间。','An elegant elderly woman with gold reading glasses, lavender grey hair in a pinned braided bun and green dress stands by a sunlit window. She moves her eyes down towards the lower left, tilts her chin down to peer over her glasses with a strict frown and holds the look. Then her eyebrows relax, the corners of her closed mouth lift into a tender smile, and she closes both eyes gently, tipping her head slightly to one side with affection. Her pearl earrings sway a little and the loose curls settle. The window and lighting stay still. Closed lips, silent acting throughout.')
elif sys.argv[1]=='41':
 expose('child',41,90,'女孩朝右仰视，嘴角收紧，眼下雀斑、蜂蜜色围巾、两枚发夹，桌面在最下方。','A little girl with short auburn hair wearing a yellow scarf is sitting in a sunlit dining room at a table. She anxiously glances up to her right, then slowly ducks her head down, squeezing her eyes closed as she hunches in embarrassment. She stays low briefly. Suddenly her eyes pop open in surprise at something low in front of her, she straightens up and looks up to screen right with a delighted joyful wide smile, eyes curving into happy arcs. Hair tips bounce softly and settle. Keep the lighting warm and background still, silent reaction, no speaking. No other people or objects appear.')
elif sys.argv[1]=='81':
 expose('pair',81,73,'左侧小女孩抬眼，右侧外婆回望，桌面完整，留足下方两船位置。','An elderly woman with beautiful gold spectacles and her little granddaughter exchange an affectionate look. Together they tilt their heads forward and look down at the center of the empty wooden tabletop. They both smile with a shared secret and close their eyes happily, leaning a little closer to each other. A curl of hair and the pearl earrings swing gently. Closed lips, no speaking. The table remains empty. No hands visible. Absolutely stationary framing.')


