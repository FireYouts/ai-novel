"""本机试音。在仓库外使用先前《锚刃旋游》分离的四份角色声样，选音后仅将选中素材交付到本任务。"""
from pathlib import Path
import sys,json,argparse
task=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(task.parents[2]/'tools'))
import tv_anime_voxcpm as vox
refdir=Path('E:/AI/AnimeVoiceLocal/QA/t-20261217-142948-ecf08dae')
cache=refdir.parent/task.name
story=json.loads((task/'revisions/plan/v004/plan.json').read_text(encoding='utf-8-sig'))
refs={
 'd':('达妮卡',[[51.78,54.10]],'怎么会呢？我相信你能躲开。'),
 'dl':('达妮卡',[[51.78,54.10],[61.38,62.44]],'怎么会呢？我相信你能躲开。到此为止了。'),
 'vl':('薇斯纳',[[138.86,141.385],[141.74,142.77]],'能从维修厂偷零件组装出这家伙，倒也有点本事。'),
 'vh':('薇斯纳',[[88.33,91.15]],'怎么说扔就扔啊？你还有基本的良心吗？')}
directions=[
'边安竿边随口立规矩，走字收平。','不责怪，先指出抄网，才说自己被硌。','故意抱怨，向同伴讨一声惊叫。','茶咽完，平静补交一声。','已经过了时机，快又脆地顶回。','假装猜到心意，自信地连问。','把关心说成嫌弃，落在油。','哈欠收住，盯住右肩才放软。','把对方白等一天看得更重。','话没说完，自己也想到了那个办法。','向水面痛快邀战。','替鱼代答，像在报告。','与喝茶后的平声重合，这回卡准鱼尾。','弦断后脱口而出，着重这时候。','稳稳落脚，反问里有一丝得意。','向俯冲中的同伴发出短指令。','手去够绳，话一口抢完。','停过一拍再点名，让她意识到自己的姿势。','正经报账，半字落准。','前半句坚持算术，停一下再试探借饵。','先听见盒响，轻声把问题抛回去。','洋洋得意，抬起都字。','先借对方的平调，再用飞字反击。','答得短，第二声鞋跟随后才到。','被拖着追问，名字和追问间有一口气。','回扣清晨那五个字，落到还你。','画外抢喊，叫停和命令倒鱼之间换半口气。']
alts={1:'钓一条，就走。',2:'抄网挪挪，硌着我了。',3:'好歹叫声“哎呀”嘛！',4:'哎呀。',5:'晚了。',6:'还等我吃完，怕我噎着呀？',7:'怕你把油蹭上去。',8:'又疼啦？收竿吧……',9:'可你都等了一天了。',10:'你不也，',11:'再来一回！',12:'它同意了。',14:'偏挑这时候！',15:'这回，晚了吗？',16:'扯红的！',17:'我能不认识吗？',18:'薇斯纳。',19:'那条算一人半条。',20:'还差半条，借我点饵？',21:'你的呢。',22:'特意挑的。一条鱼都没有！',23:'哎呀。忘了我会飞啦？',24:'没忘。',25:'达妮卡！什么时候还我？',26:'钓一条，就还你。',27:'别撕了，连签儿一块儿倒！'}
def takes(key):
 items=[]
 for i,row in enumerate(story['speech'],1):
  if row['speaker']!=refs[key][0] or i==13: continue
  if key=='dl' and i not in (1,2,4,12,15,16,18,19,21,24,26):continue
  if key=='vh' and i not in (3,5,11,14,17,22,23,25,27):continue
  for j,seed in enumerate(([1536,1071] if key=='vl' else [1071,122]) if key in ('d','vl') else [1071,1536] if i in (16,17,27) else [1071]):
   items.append(dict(id='D%02d%s'%(i,'ab'[j]),seed=seed,intent=directions[i-1],text=alts[i] if j else row['text']))
 return items
def batch(key,rows,folder,check=False):
 name,pieces,words=refs[key]
 dest=cache/folder
 if not check and dest.exists():
  if all((dest/(r['id']+'.wav')).exists() for r in rows): return
  raise FileExistsError(dest)
 print(folder, 'check' if check else 'start',len(rows),flush=True)
 result=vox.run(prompt_wav=refdir/f'ref_{key}.wav',prompt_text=words,takes=rows,out_dir=dest,
     check=check,source=f'作者提供的《锚刃旋游》预告。{name}，分离人声取 {pieces} 秒。')
 if not check:print(folder, 'done',len(rows),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('--check',action='store_true')
 p.add_argument('--only',default='d,vl,dl,vh')
 args=p.parse_args()
 cache.mkdir(exist_ok=True,parents=True)
 for key in args.only.split(','):batch(key,takes(key),key,args.check)
