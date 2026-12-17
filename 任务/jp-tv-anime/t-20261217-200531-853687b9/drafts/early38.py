"""独立先审已经渲染的镜头。完整母版就绪后 assemble38.sync 逐帧逐样本复核。"""
import sys,shutil,subprocess as sp
from assemble38 import ROOT,BASE,tv,FF,MIX,FPS,SPF,check,shoot,pcm,pictures,CANVAS
from pathlib import Path
D=Path('E:/AI/AnimeVoiceLocal/QA')/ROOT.name/'gops'
SYNC=ROOT/'inputs/sync'
def early():
 SYNC.mkdir(exist_ok=True)
 target=D/'first448.mp4'
 (D/'first448.txt').write_text('file old0.mp4\nfile new75.mp4\nfile new154.mp4\nfile old3.mp4\n')
 if not target.exists():
  sp.run([*FF,'-f','concat','-safe','1','-i',str(D/'first448.txt'),'-an','-c:v','copy',
          '-bsf:v','setts=pts=N*512:dts=N*512:duration=512','-video_track_timescale','12288',target],check=True)
 pcm0=pcm(ROOT/MIX)
 expected=pictures(target)
 assert len(expected)==448
 for sid,a,b in [('S03',154,259),('S02',52,154)]:
  dest=SYNC/(sid+'.mov')
  if not dest.exists():
   sp.run([*FF,'-ss',f'{a/FPS:.9f}','-i',target,'-i',ROOT/MIX,'-map','0:v:0','-map','1:a:0',
   '-af',f'atrim=start_sample={a*SPF}:end_sample={b*SPF},asetpts=N/SR/TB','-c:a','pcm_s16le','-c:v','copy','-t',
   f'{(b-a)/FPS:.9f}','-movflags','+faststart',dest],check=True)
  tv.external_source(dest,CANVAS,b-a)
  tv.require(pictures(dest)==expected[a:b] and pcm(dest)==pcm0[a*SPF*4:b*SPF*4],sid)
 for sid in ['S01','S04','S05','S07','S08']:
  dest=SYNC/(sid+'.mov')
  source=BASE/'inputs/sync'/dest.name
  if not dest.exists():shutil.copyfile(source,dest)
  tv.require(tv.digest(dest)==tv.digest(source),sid)
if __name__=='__main__':
 board,shots=check()
 if sys.argv[1]=='pilot':
  early()
  print('S03',shoot(board,shots['S03']))
 elif sys.argv[1]=='other':
  row=tv.selection(ROOT,board,shots['S03'],'v001')
  tv.WRITE(ROOT/'results/S03/selected.json',row)
  for sid in ['S01','S02','S04','S05','S07','S08']:
   print(sid,shoot(board,shots[sid]),flush=True)
 else:raise ValueError('expected pilot or other')
