"""Footwear holdout for the turn_back shot. Inputs are BGR source frames."""
import numpy as np

# F29 is the nearest clean shoe pose. Measure translations against the ankle
# and heel, never against the moving blue foreground. Keep the plate outside
# the area covered by the matching shoe matte.
DELTA={
    7:(-11,-4),8:(-11,-4),9:(-5,-1),10:(-5,-1),11:(-3,0),12:(-3,0),
    13:(-1,0),14:(-1,0),20:(1,0),21:(1,0)
}

def clean_shoe(bgr,index,source29):
    """Apply only before matting, on original 1344x768 BGR frames."""
    if not 7<=index<=27:
        return bgr
    assert bgr.shape==source29.shape==(768,1344,3)
    dx,dy=DELTA.get(index,(0,0))
    result=bgr.copy()
    y,x=np.ogrid[620:768,350:622]
    # Feather the transition over the upper ankle. The matched matte cuts
    # away everything below the sole and beside the heel.
    blend=np.clip((y-641-dy)/31.,0,1)*np.clip((620+dx-x)/23.,0,1)
    donor=source29[np.minimum(y-dy,767),x-dx]
    patch=result[620:,350:622]
    patch[:]=np.rint(blend[...,None]*donor+(1.-blend[...,None])*patch).astype(np.uint8)
    return result
