import json, math, os, glob, subprocess
import numpy as np, cv2, shapely
from common import Sec
def merc(SEC,x,y,z):
    lat=SEC.LAT0+y/SEC.KY; lon=SEC.LON0+x/SEC.KX; n=2**z
    return (lon+180)/360*n*256, (1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)/2*n*256
def frames(SEC,ss,d=15):
    line=SEC.line; L=line.length
    P=shapely.line_interpolate_point(line,ss); Q=shapely.line_interpolate_point(line,np.minimum(L,ss+d)); R=shapely.line_interpolate_point(line,np.maximum(0,ss-d))
    px,py=shapely.get_x(P),shapely.get_y(P); tx=shapely.get_x(Q)-shapely.get_x(R); ty=shapely.get_y(Q)-shapely.get_y(R)
    n=np.hypot(tx,ty); return px,py,tx/n,ty/n
def aerial(SEC,s0,s1,u0,u1,res,z):
    ss=s0+(np.arange(int(round((s1-s0)/res)))+0.5)*res; uu=u0+(np.arange(int(round((u1-u0)/res)))+0.5)*res
    px,py,tx,ty=frames(SEC,ss); nx,ny=ty,-tx
    X=px[:,None]+uu[None,:]*nx[:,None]; Y=py[:,None]+uu[None,:]*ny[:,None]
    mx,my=merc(SEC,X,Y,z)
    tx0,tx1=int(mx.min()//256),int(mx.max()//256); ty0,ty1=int(my.min()//256),int(my.max()//256)
    mos=np.full(((ty1-ty0+1)*256,(tx1-tx0+1)*256,3),110,np.uint8)
    for x in range(tx0,tx1+1):
        for y in range(ty0,ty1+1):
            fn=f'aer/{z}_{x}_{y}.jpg'
            if not (os.path.exists(fn) and os.path.getsize(fn)>0):
                subprocess.run(['curl','-s','-m','30','-o',fn,f'https://cyberjapandata.gsi.go.jp/xyz/seamlessphoto/{z}/{x}/{y}.jpg'])
            im=cv2.imread(fn)
            if im is not None: mos[(y-ty0)*256:(y-ty0+1)*256,(x-tx0)*256:(x-tx0+1)*256]=im
    return cv2.remap(mos,(mx-tx0*256).astype(np.float32),(my-ty0*256).astype(np.float32),cv2.INTER_LINEAR)
def to_su(SEC,xy):
    """xy: (N,2) 局所座標 → (s,u)"""
    pts=shapely.points(xy[:,0],xy[:,1])
    s=shapely.line_locate_point(SEC.line,pts)
    px,py,tx,ty=frames(SEC,s,5)
    u=(xy[:,0]-px)*ty+(xy[:,1]-py)*(-tx)
    return s,u
def densify(coords,step=4.0):
    out=[coords[0]]
    for a,b in zip(coords,coords[1:]):
        d=math.dist(a,b); n=max(1,int(d/step))
        for k in range(1,n+1): out.append((a[0]+(b[0]-a[0])*k/n,a[1]+(b[1]-a[1])*k/n))
    return out
