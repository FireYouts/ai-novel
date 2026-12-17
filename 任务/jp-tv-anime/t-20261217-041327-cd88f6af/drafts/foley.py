from tools.tv_anime_sound import *
from sys import argv
rng = np.random.default_rng(1209)
n=124*SPF
t=np.arange(n)/SR
x=(ambience(t,rng)+foley(n,dict(turn=21,reach=39,handoff=55,returning=101),rng))*env(t,0,.12,n/SR-.42,.3)[:,None]
wavfile.write(argv[1],SR,np.rint(np.clip(x,-.97,.97)*32767).astype('<i2'))
