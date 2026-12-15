"""Extract one clean take of each line, shorten pauses without altering pitch."""
from pathlib import Path
import sys,numpy as np,soundfile as sf
from scipy.signal import resample_poly
snips={
 '青衣':([(7.70,8.71),(11.47,11.81),(12.09,13.60)],'有差事吗？哼，容我喝一口水先。'),
 '赛斯':([(6.10,7.87),(9.04,9.74),(10.14,10.81)],'需要帮忙的话，随时叫我！有任务？带上我吧！'),
 '朱鸢':([(0.70,1.86),(2.54,3.30),(3.87,5.02),(5.90,7.92),(8.63,9.9)],'敌方增援已抵达，不可大意！敌方有强力增援。危机尚未解除，再战一次。已准备好再次战斗。')}
if __name__=='__main__':
 for who,(spans,_) in snips.items():
    x,sr=sf.read(Path(sys.argv[1])/(who+'.wav'),always_2d=True)
    y=np.concatenate([x[int(a*sr):round(b*sr)].mean(axis=1) for a,b in spans])
    z=resample_poly(y,24000,sr)
    sf.write(f'inputs/voice-ref/{who}.wav',z*.88/np.max(abs(z)),24000)
