"""Generate takes locally. Input is v007 and three trimmed references. Requires Qwen3-TTS-12Hz-0.6B-Base."""
import os,sys,json,time,random
from pathlib import Path
if os.environ.get('VOICE_LIB'):sys.path.insert(0,os.environ['VOICE_LIB'])
import numpy as np, torch,soundfile as sf
from qwen_tts import Qwen3TTSModel
from reference import snips
cache=Path(os.environ['VOICE_CACHE']);cache.mkdir(parents=True,exist_ok=True)
cues={c['id']:c for c in json.loads(Path('results/cut.json').read_text('utf8'))['cues']}
torch.set_num_threads(4)
torch.backends.cuda.matmul.allow_tf32=True
model=Qwen3TTSModel.from_pretrained(os.environ['VOICE_MODEL'],device_map='cuda:0',dtype=torch.bfloat16,attn_implementation='sdpa')
prompts={}
for role,(_,text) in snips.items():
 p=model.create_voice_clone_prompt(ref_audio=f'inputs/voice-ref/{role}.wav',ref_text=text)
 prompts[role]=p[0]
 print('ready',role,flush=True)
# Punctuation guides the reading. Keep subtitle wording from the original script.
direction={3:'别给！治安官，不收钱！',5:'我是诈骗犯！',6:'还得骗三十天啊？',11:'门口三盆番茄，我咋认人呀？',16:'我是治安官！',17:'她不信！我都骗十八回了！',19:'您替我，行吗？',22:'治安局。',24:'别给！治安官不收钱！',29:'我！',30:'我作证，他请了。',36:'去搬一盆。',42:'我的替补。',45:'少了仨字，扮演者！',47:'我还教大家防骗了呢！'}
groups=[[3,14,41,1,2,15],[5,6,13,16,17,19,22,24],[7,23,28,32,36,49,33,30],[9,11,29,40,42,44,45,47]]
def record(ids,n):
 seed=7350+100*n+ids[0]
 torch.manual_seed(seed);random.seed(seed);np.random.seed(seed)
 start=time.time()
 texts=[direction.get(i,cues[i]['text']) if n%2==0 else cues[i]['text'].lstrip('…') for i in ids]
 print('rec',ids,texts,flush=True)
 x,sr=model.generate_voice_clone(text=texts,language=['Chinese']*len(ids),voice_clone_prompt=[prompts[cues[i]['role']] for i in ids],non_streaming_mode=n%2==1,temperature=.78 if n==0 else .86,subtalker_temperature=.8,top_k=35,top_p=.96,max_new_tokens=78)
 for i,z in zip(ids,x):
    sf.write(str(cache/f'{i:02}-{n}.wav'),z,sr)
    print(i,round(len(z)/sr,2),end=' ',flush=True)
 print('time',round(time.time()-start,1),flush=True)
if 'extra' in sys.argv or 'cast' in sys.argv:
 direction.update({1:'我是，治安官。',5:'我是，诈骗犯！',6:'还得骗，三十天啊？',7:'先找人，替你。',9:'钱在我闺女那儿……她不信。',11:'门口三盆番茄……我咋认人呀？',13:'来替我的？',16:'我是治安官！',17:'她不信！我都骗，十八回了！',22:'治安局！',28:'谁，请你演的？',32:'还有个人，没到。',36:'去，搬一盆。',41:'谁，来收钱？',42:'我的，替补。',45:'少了仨字！扮演者！',49:'上午，谁替你？'})
 if 'extra' in sys.argv:record([1,5,6,7,13,16,17,22],2)
 if 'extra' in sys.argv:record([9,11,28,32,36,41,42,45,49],2)
 for ids in [[18,20,27],[4,48],[8,10]]:
    xs=[sf.read('inputs/voice/%02d.wav'%i)[0] for i in ids]
    role=cues[ids[0]]['role']
    prompts[role]=model.create_voice_clone_prompt(ref_audio=(np.concatenate([np.r_[x,np.zeros(2800)] for x in xs]),24000),ref_text=''.join(cues[i]['text'] for i in ids))[0]
 if 'cast' in sys.argv:
    direction.update({4:'你演的，谁？！',25:'对！他不收，我收！',26:'咔！',27:'导演！我这条，能用吗？',31:'走错了？',37:'门口，是有三盆……',38:'现在，两盆？',39:'兄弟！再帮我做个证！',43:'不是，禁止说实话吗？！',48:'好！补上。'})
    record([4,25,26,27,31,37,38,39,43,48],4)
    sys.exit()
 for group in [[4,8,10,12,18,20,21,25,26],[27,31,34,35,37,38,39,43,48]]:
    record(group,2)
elif len(sys.argv)>1:
 record(list(map(int,sys.argv[2:])),int(sys.argv[1]))
else:
 for n in range(2):
    for group in groups:record(group,n)
