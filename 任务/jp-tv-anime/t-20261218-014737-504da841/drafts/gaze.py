"""Eye cels registered to the near-static first pose of S41. World units are source pixels."""
from film import d,line,paint,grad,oval,ease,push,pop
import film
def track(frame,f):
 # Down to the napkin, dart to grandmother, hesitate and glance back down.
 c=film.c
 u=ease(10,15,f)-.13*ease(15,20,f)-.87*ease(42,48,f)+.99*ease(60,66,f)
 v=ease(10,14,f)-.07*ease(14,18,f)-.93*ease(43,47,f)+.98*ease(60,65,f)
 for j,(x,y,w,h,dx,dy) in enumerate([(207,238,27,39,-13,17),(361,194,19,41,-6,16)]):
  push(176,126)
  if j==0:
   p=d('M136 254 Q144 217 191 204 Q209 197 221 204 Q240 225 237 256 Q236 265 224 272 Q164 299 136 254 Z',grad(204,273,'b3a2ac','f8eff4','fffdf3'),None)
  else:
   p=d('M333 190 Q334 161 353 153 Q376 146 385 197 Q384 233 363 235 Q333 235 333 190 Z',grad(151,237,'a08b8c','fff7f1','fff6df'),None)
  c.clipPath(p,doAntiAlias=True)
  z=1-u;xx=x+dx*z;yy=y+dy*(1-v)
  push(xx,yy,1,-16 if not j else -9)
  oval(0,0,w,h,grad(-39,39,'48172b','862837','d97220','ffdc51','fff694'),'53243a',2.5)
  oval(0,-4,5.2,14,'b65c21','502035',1.25)
  oval(0,25,w*.64,13,'fff695')
  oval(-2,-26,7 if j else 8.6,9.7,'fffffa')
  oval(10,-17,2.6,3.2,'fff3e0')
  oval(-w+2,12,3.4,3.7,'fffadf');oval(w-2,9,2.4,2.7,'fffadf')
  pop()
  if j==0:d('M128 259 Q143 214 185 204 L227 192 L236 211 Q178 196 128 259','4d391630',None)
  else:d('M327 194 L321 143 L390 141 L390 190 Q359 124 327 194','4d391630',None)
  pop()
