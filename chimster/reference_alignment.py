"""Conservative translation-only registration of calibrated orthographic references."""
from statistics import median
from PIL import Image

def register(references, views, max_shift=.15, max_extent_error=.15):
    """Align shared-axis silhouette centres, without scaling or rotating artwork.

    Coordinates are normalized to the supplied calibrated frame. All image
    channels and masks receive the same integer pixel translation.
    """
    bounds={}; samples={i:[] for i in range(3)}
    for name,(rgb,mask) in references.items():
        if rgb.size!=mask.size:raise ValueError("Image and mask dimensions disagree")
        l,t,r,b=mask.getbbox() or (0,0,0,0)
        w,h=mask.size
        if not (0<l<r<w and 0<t<b<h):
            raise ValueError("Auto-alignment requires padding around every silhouette")
        _,_,a,sa,c,sc=views[name]
        centre=[(l+r)/(2*w),1-(t+b)/(2*h)]
        extent=[(r-l)/w,(b-t)/h]
        axes=[]
        for k,sign,value,span in ((a,sa,centre[0],extent[0]),(c,sc,centre[1],extent[1])):
            world=value if sign>0 else 1-value
            samples[k].append((world,span))
            axes.append((k,sign,world))
        bounds[name]=axes
    targets={}
    for k,values in samples.items():
        if not values:continue
        centres,spans=zip(*values)
        if max(spans)-min(spans)>max_extent_error:
            raise ValueError("Reference scale mismatch; recalibrate instead of auto-stretching")
        targets[k]=median(centres)
    result={}; report={}
    for name,(rgb,mask) in references.items():
        w,h=mask.size
        (a,sa,ca),(b,sb,cb)=bounds[name]
        dx=sa*(targets[a]-ca);dy=-sb*(targets[b]-cb)
        if max(abs(dx),abs(dy))>max_shift:
            raise ValueError("Reference offset exceeds safe translation budget")
        x,y=round(dx*w),round(dy*h)
        l,t,r,b=mask.getbbox()
        if not (0<=l+x<r+x<=w and 0<=t+y<b+y<=h):
            raise ValueError("Alignment would clip the reference")
        shifted=Image.new("RGB",(w,h),(128,128,128)); shifted.paste(rgb,(x,y))
        newmask=Image.new("L",(w,h),0);newmask.paste(mask,(x,y))
        result[name]=(shifted,newmask)
        report[name]={"pixel_shift":[x,y],"original_bbox":[l,t,r,b],
                      "aligned_bbox":list(newmask.getbbox())}
    return result,{"method":"shared-axis bounding-box median translation",
                   "views":report,"scale_or_rotation_changed":False}
