"""Two animated spherical irises under the eyelids of the H3 take.
Pixel calibration is specific to this camera and this take, in source frame numbers.
"""
import numpy as np

# Eye openings measured in the decoded source. The last two columns are iris centres.
# Top edge follows the INSIDE of the lashes. The lower edge masks the lower arc.
LIDS = [
(0,166,239,143,215,201,178),(28,166,239,142,215,201,178),
(30,176,238,156,213,202,179),(32,238,238,212,212,204,180),
(55,237,237,211,211,201,175),(56,225,236,199,209,201,175),
(58,213,236,188,209,201,175),(60,206,235,182,209,201,175),
(62,202,235,180,209,201,175),(64,198,235,177,209,201,175),
(68,196,235,171,209,201,175),(72,194,233,168,208,200,174),
(76,192,232,165,205,199,172),(80,192,230,165,205,198,171),
(84,188,229,164,205,197,170),(92,188,229,164,205,197,170),
(96,185,227,161,203,195,168),(100,182,224,158,200,192,165),
(104,176,220,154,196,188,161),(108,172,216,148,193,184,157),
(112,171,215,146,192,183,156),(116,170,214,145,191,182,156),
(123,170,214,145,191,182,156)]
# Paired gaze offsets (degrees). Each shift has an acceleration, fixation and a small settling beat.
TRACK = [
(0,-2,0),(4,-2,.15),(5,2,-2),(6,5,-4),(8,4,-3),(16,3.8,-3),
(20,3,-2.7),(23,2,-1),(27,-2,1),(30,-5,4),(32,-10,7),
(56,-12,8),(64,-12,8),(68,-13.5,9),(73,-13.5,9),(74,-12,8),
(75,-5,5),(76,1,1),(77,4,-2),(79,3,-1),(87,3,-1),
(90,2,.1),(96,1,.6),(100,1,.5),(104,3,-1),(106,3,-1),
(111,2,-.4),(123,2,-.3)]


def sample(keys, n):
    arr=np.array(keys).T
    return [np.interp(n,arr[0],v) for v in arr[1:]]


def smooth(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)


def iris(frame,n,right,retouch):
    # No exposure through closed lids.
    if 32 <= n < 56:
        return
    upper,lower,up2,low2,cy,cy2=sample(LIDS,n)
    q=smooth((n-28)/32)
    if right:
        upper,lower,cy=up2,low2,cy2
    cx=(713-3*q if right else 468-2*q)-3*smooth((n-95)/17)
    # Calibrated eye aperture, with a moving slant and partial lower-lid occlusion.
    xs,xe=(655,758) if right else (386,522)
    ys,ye=(119,229) if right else (143,256)
    patch=frame[ys:ye,xs:xe]
    y,x=np.mgrid[ys:ye,xs:xe]
    u=x-cx
    if right:
        top=upper+(.014-.006*q)*u**2-(.12-.06*q)*u
        bottom=lower-.012*u**2-.085*u
        side=smooth((u+50)/9)*smooth((36-u)/7)
    else:
        top=upper+(.0065-.0047*q)*u**2-(.03+.13*q)*u
        bottom=lower-(.0045-.0025*q)*u**2-(.155+.01*q)*u
        side=smooth((u+64)/8)*smooth((44-u)/8)
    if retouch and right:
        # The nasal corner is asymmetric. A parabola pinched off the iris at the inner canthus.
        top=upper+(.011-.006*q)*u**2-.078*u-1.2
        bottom=lower-(.008-.0043*q)*u**2-.03*u
        side=smooth((u+47)/7)*smooth((38-u)/6)
    if retouch and not right:
        top-=1
    # Use the ink and skin of the actual frame as the foreground holdout.
    r,g,b=patch.astype(float).transpose(2,0,1)
    ocular=smooth((b-r+47)/15)*smooth((g-r+56)/12)
    dark=smooth((b-r-5)/13)
    allowed=np.maximum(dark, ocular*smooth((r-52)/68))
    aperture=smooth((y-top+2)/3)*smooth((bottom-y+2)/3)*side
    interior=smooth((y-top-1)/3)*smooth((bottom-y-2)/3)
    cover=aperture*np.maximum(allowed,interior)
    if retouch:
        # Smooth cel ink just below the old upper lash and above the lower line.
        cover=aperture
    # Draw only inside the eye. Sclera has a soft lilac lash shadow.
    light=smooth((y-top-9)/5)
    white=np.array([178,145,160])+(np.array([254,229,226])-np.array([178,145,160]))*light[...,None]
    # Orthographic projection of the iris disc, tilted on the globe. Outer annulus,
    # pupil and two specular lights have separate depth and light responses.
    az,el=np.radians(sample(TRACK,n))
    radius=65 if right else 78
    dx=radius*np.sin(az)*np.cos(el)
    dy=radius*np.sin(el)
    rx=(26.5 if right else 33.8)*np.cos(az+.11)
    ry=(38.5 if right else 40)*np.cos(el)
    X=(u-dx)/rx
    Y=(y-cy-dy+.04*(u-dx))/ry
    D=np.hypot(X,Y)
    stops=[-1,-.45,-.1,.23,.57,.88,1]
    cols=np.array([[18,19,61],[17,37,90],[24,69,124],[25,150,181],[71,200,194],
                   [184,236,190],[227,255,206]])
    color=np.stack([np.interp(Y,stops,z) for z in cols.T],axis=-1)
    rays=(np.sin(23*np.arctan2(X,Y))+np.sin(43*np.arctan2(X,Y)))*4*smooth((Y-.1)*4)
    color+=rays[...,None]
    def ink(w,rgb):
        nonlocal color
        color+=w[...,None]*(np.array(rgb)-color)
    ink(smooth((D-.89)/.09),(25,26,57))
    ink(.34*smooth((.75-D)/.06)*smooth((Y-.36)/.12),(181,224,163))
    pupil=np.hypot((X-.02)/.34,(Y+.01)/.43)
    ink(smooth((1.12-pupil)/.22),(14,15,42))
    ink(.62*smooth((1-np.hypot((X-.02)/.235,(Y-.21)/.16))/.34),(24,49,73))
    ink(.38*smooth((top+10-y)/9),(22,15,47))
    hx=cx+dx*.7-rx*.53
    hy=cy+dy*.56-10+q*9
    glint=np.hypot((x-hx)/8.0,(y-hy)/8.6)
    ink(.6*smooth((1.52-glint)/.65),(170,171,245))
    ink(smooth((1.04-glint)/.23),(255,254,254))
    ink(.8*smooth((1-np.hypot((X-.44)/.086,(Y+.44)/.08))/.47),(198,228,255))
    iris_alpha=smooth((1.02-D)/.05)[...,None]
    painted=white+iris_alpha*(color-white)
    if retouch:
        edge=smooth((top+2.4-y)/2.3)
        liner=np.array([44,21,42])
        painted+=edge[...,None]*(liner-painted)
        low=smooth((y-bottom+1.35)/1.65)*.78
        painted+=low[...,None]*(np.array([99,49,57])-painted)
    alpha=cover[...,None]
    patch[:]=np.clip(np.rint(patch+alpha*(painted-patch)),0,255).astype('uint8')


def draw(frame,n,retouch=True):
    for right in (False,True):
        iris(frame,n,right,retouch)
