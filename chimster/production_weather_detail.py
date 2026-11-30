"""Original procedural damage masks for architectural surfaces."""
from random import Random
from PIL import Image,ImageDraw,ImageChops,ImageFilter,ImageOps

def crack_mask(size,seed,amount):
    mask=Image.new("L",(size,size),0)
    if amount<=0:return mask
    rng=Random(seed^0x3AF7);draw=ImageDraw.Draw(mask)
    count=max(1,round(12*amount));width=max(1,size//256)
    # Tile-wrapped branching strokes; the same path is drawn in adjacent periods.
    def stroke(points,weight):
        for ox in (-size,0,size):
            for oy in (-size,0,size):
                draw.line([(x+ox,y+oy) for x,y in points],fill=weight,width=width)
    for i in range(count):
        x,y=rng.randrange(size),rng.randrange(size);points=[(x,y)]
        dx,dy=rng.uniform(-1,1),rng.uniform(-1,1)
        for j in range(rng.randint(5,12)):
            step=size*rng.uniform(.018,.045)
            x+=step*(dx+rng.uniform(-.45,.45));y+=step*(dy+rng.uniform(-.45,.45))
            points.append((round(x),round(y)))
        stroke(points,rng.randint(120,220))
        x,y=points[len(points)//2]
        branch=[(x,y)]
        for j in range(3):
            x+=size*rng.uniform(-.04,.04);y+=size*rng.uniform(.015,.04)
            branch.append((round(x),round(y)))
        stroke(branch,110)
    return mask

def refine(preset,size,seed,weather,diffuse,height):
    """Color/height detail; preserve the same cracks in both maps."""
    if preset not in ("weathered_stucco","concrete") or weather<=0:
        return diffuse,height
    mask=crack_mask(size,seed,weather)
    # A shallow broad cavity surrounds each thin crack.
    cavity=mask.filter(ImageFilter.MaxFilter(3))
    color=Image.frombytes("RGB",(size,size),bytes(diffuse))
    shadow=ImageChops.multiply(color,Image.new("RGB",(size,size),(120,108,91)))
    color=Image.composite(shadow,color,mask)
    surface=Image.frombytes("L",(size,size),bytes(height))
    depth=cavity.point(lambda v:round(v*.16))
    surface=ImageChops.subtract(surface,depth)
    return color.tobytes(),surface.tobytes()
