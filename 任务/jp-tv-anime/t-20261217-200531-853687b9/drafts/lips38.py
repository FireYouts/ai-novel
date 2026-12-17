"""Re-expose the retake's own lip cels on the approved Mandarin dialogue."""
import cv2 as cv
import numpy as np
import multiplane as fx
# Centers of the 37 drawings. Top lip + a small offset on O and A cels.
X=[656,655,655,655,655,656,656,657,657,656,657,657,657,657,657,658,658,658,657,657,657,657,658,658,658,658,657,657,657,657,658,658,658,658,657,657,657]
Y=[210,213,215,217,218,222,223,225,227,231,233,234,235,238,239,240,240,240,242,242,242,242,243,242,242,242,243,243,243,243,242,242,242,242,243,243,243]
def question(frames,n,f):
 # Retime lip artwork only. Never shift eyes, jaw, hands or head to match a syllable.
 if f>=188:return frames[n]
 width,height=(11,1) if f<160 else fx.VOWELS[f-160][1:]
 donor=22 if height<=1 else 18 if height<=3 else 14 if height<=5 else 3 if height<=7 else 11
 if 162<=f<=167 and height>=7:donor=n
 src=frames[donor]
 out=frames[n].copy()
 y,x=Y[n],X[n]
 sy,sx=Y[donor],X[donor]
 a=src[sy-14:sy+18,sx-21:sx+22].astype(np.float32)
 roi=out[y-14:y+18,x-21:x+22]
 dy,dx=np.mgrid[-14:18,-21:22].astype(np.float32)
 # Fade entirely into local skin before the chin at +22. Very shallow cells
 # only need the rows above +8; continue the cheek shade across the old vowel.
 if donor in (18,22):
  stripe=(a[5:21,1:4].mean((0,1)) + a[5:21,-4:-1].mean((0,1)))*.5
  k=np.clip((dy-7)/4,0,1)[:,:,None]
  a=a*(1-k)+k*stripe
 mask=np.clip((19-np.abs(dx))/4,0,1)*np.clip((14+dy)/6,0,1)*np.clip((18-dy)/4,0,1)
 roi[:]=np.rint(roi*(1-mask[:,:,None])+a*mask[:,:,None])
 return out
