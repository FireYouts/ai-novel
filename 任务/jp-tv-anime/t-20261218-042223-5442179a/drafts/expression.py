"""S04/S07. Draw the acting on separate cels at the 1344 x 768 source scale."""
from math import sin,pi
import skia as sk
import film as a
from film import d,line,grad,push,pop,ease,oval,paint
def glaze(x,y,w,h,fill,blur):
    p=paint(fill)
    p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.BlurStyle.kNormal_BlurStyle,blur))
    a.c.drawOval(sk.Rect.MakeXYWH(x-w,y-h,w*2,h*2),p)

def eyes(s,f):
    if s==4:
        high=ease(8,13,f)-.12*ease(13,19,f)-.88*ease(34,39,f)+.96*ease(54,59,f)
        shift=-.21*ease(39,42,f)+.21*ease(52,56,f)
        smile=0
    else:
        # The newly arrived blue fold first, then meet the other person's eyes.
        high=.08+.92*ease(18,24,f)-.06*ease(25,31,f)
        shift=-.30+.66*ease(3,11,f)-.36*ease(17,23,f)
        smile=ease(26,43,f)
    for j,(x,y,w,h,dx,dy) in enumerate([(207,238,27.6,40,-12,19),(361,194,19,41,-5,14)]):
        push(176,126)
        if j==0:
            p=d('M136 254 Q144 217 191 204 Q209 197 221 204 Q240 225 237 256 Q236 265 224 272 Q164 299 136 254 Z',grad(204,273,'afa0b4','f9f2f6','fffdf8'),None)
        else:
            p=d('M333 190 Q334 161 353 153 Q376 146 385 197 Q384 233 363 235 Q333 235 333 190 Z',grad(151,237,'a08b8c','fff8f6','fff6df'),None)
        a.c.clipPath(p,doAntiAlias=True)
        xx=x+dx*(1-high)+14*shift*(.65 if j else 1)
        yy=y+dy*(1-high)-.65*sin(f*.17)
        push(xx,yy,1,-16 if not j else -9)
        oval(0,0,w,h,grad(-39,39,'391328','7d2836','da6e21','ffcf44','fff391'),'642938',2.2)
        oval(0,-5,5.1,15,'c26621','572331',1.8)
        oval(0,25,w*.68,14,'fff589')
        oval(-1,-26,7.6 if j else 8.8,9.3,'fffefb')
        oval(10,-17,2.6,3.2,'fff3e0')
        oval(-w+2,12,3.4,3.7,'fffadf')
        oval(w-2,9,2.4,2.7,'fffadf')
        if smile>0:
            oval(w*.38,9,2+smile*2,2+smile*2,'fffff5')
        pop()
        if j==0:d('M128 259 Q143 214 185 204 L227 192 L236 211 Q178 196 128 259','4d391630',None)
        else:d('M327 194 L321 143 L390 141 L390 190 Q359 124 327 194','4d391630',None)
        pop()
    if s==7:
        # A small open mouth resolves to a smile. All dimensions in source space.
        glaze(501,478,30,13,'ffdec0',2.6)
        open_mouth=ease(5,13,f)*(1-ease(21,30,f))
        push(501,478,1,-16)
        if open_mouth>.07:
            u=open_mouth;w=6+6*u
            d(f'M{-w} 0 Q0 {-5*u} {w} -1 Q0 {1+14*u} {-w} 0Z','a65e5b','b05c51',1.7)
            oval(0,3*u,5,2*u,'ffae91')
        else:
            w=13+12*smile
            bend=1+smile*10
            line(f'M{-w} {-3*smile} Q0 {bend} {w} {-2-smile*3}','9a4943',1.8)
            line(f'M{-w-1} {1-smile*3} L{-w+4} {-smile*2}','aa5a51',1.6)
        pop()
        if smile>.05:
            for x,y in [(348,435),(548,385)]:
                glaze(x,y,38,9,f'{int(62*smile):02x}f57e70',9)
