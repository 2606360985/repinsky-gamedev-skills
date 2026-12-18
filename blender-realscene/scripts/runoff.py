"""Procedural facade material channels in metres. No input photographs."""
import numpy as np


def channels(width, height, *, sills=(), pipes=(), seed=0, ppm=48):
    """Return float32 RGB, bottom row first: sheltered dirt, moisture, rust.

    Each sill is (left, right, elevation). Pipes are x positions of rusting metal.
    UV (0,0) is the bottom left of the wall as seen from outside.
    """
    cols, rows = round(width*ppm), round(height*ppm)
    if min(width,height,ppm) <= 0 or min(cols,rows)<2 or max(cols,rows)>4096:
        raise ValueError("Choose positive dimensions and density giving 2..4096 pixels per side.")
    rng = np.random.default_rng(seed)
    x=(np.arange(cols,dtype=np.float32)+.5)/ppm
    z=(np.arange(rows,dtype=np.float32)+.5)/ppm
    dirt=np.zeros((rows,cols),dtype=np.float32)
    wet=np.zeros_like(dirt)
    iron=np.zeros_like(dirt)
    def emit(target, u, elevation, amount, spread):
        j=min(rows-1,int(elevation*ppm))
        target[j]+=amount*np.exp(-.5*((x-u)/spread)**2)
    for left,right,sill in sills:
        if not (0<=left<right<=width and 0<=sill<=height):
            raise ValueError("Sill outside the wall.")
        # Cast a short, soft shelter band below each ledge.
        j=min(rows,int(sill*ppm))
        edge=np.clip(np.minimum(x-left,right-x)*24,0,1)
        dirt[:j] += .66*np.exp((z[:j,None]-sill)/.13)*edge
        for u in (left,right):
            emit(wet,u,sill,rng.uniform(.6,1.),max(.039,1/ppm))
    for u in pipes:
        if not 0<=u<=width:
            raise ValueError("Pipe outside the wall.")
        for joint in np.arange(min(.42,height*.5),height,2.4):
            emit(iron,u,joint,rng.uniform(.4,.87),max(.027,1/ppm))
            emit(wet,u,joint,.62,max(.064,1/ppm))
    # Damped vertical transport with lateral diffusion. Do not wrap around edges.
    for layer, length in ((wet,1.25),(iron,.56)):
        decay=np.exp(-1/(length*ppm))
        k=min(.18,.0007*ppm)
        for j in range(rows-2,-1,-1):
            above=layer[j+1]
            layer[j]+=decay*(1-2*k)*above
            layer[j,1:]+=decay*k*above[:-1]
            layer[j,:-1]+=decay*k*above[1:]
    wet+=.32*np.exp(-z[:,None]/.24)
    for layer in (dirt,wet,iron):
        layer*=.86+.28*rng.random(layer.shape,dtype=np.float32)
        np.clip(layer,0,1,out=layer)
    return np.stack((dirt,wet,iron),axis=-1)


def material_image(name, width, height, **kwargs):
    """Call from Blender. Creates a new packed non-color image, leaving prior images alone."""
    import bpy
    rgb=channels(width,height,**kwargs)
    rows,cols=rgb.shape[:2]
    image=bpy.data.images.new(name,width=cols,height=rows,alpha=False)
    image.colorspace_settings.name="Non-Color"
    rgba=np.ones((rows,cols,4),dtype=np.float32)
    rgba[:,:,:3]=rgb
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()
    return image
