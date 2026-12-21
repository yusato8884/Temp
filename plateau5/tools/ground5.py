# 地面の航空写真 (ground.py の一般化)。python3 ground5.py <sec>
import json, math, os, subprocess, sys
import numpy as np, cv2
from common import Sec, DS
DSN=sys.argv[1]; SEC=Sec(DS[DSN][0],DS[DSN][1]); line=SEC.line; L=line.length
NEAR_GAPS={'depot':[[18000,20000]],'nakano':[[690,880]],'west':[],'sobu':[],'toyo':[[34696,35166],[37222,37692],[40284,40754],[43884,44354],[49984,50454]]}[DSN]
def frames(ss):
    out=[]
    for s in ss:
        p=line.interpolate(s); q=line.interpolate(min(L,s+15)); r=line.interpolate(max(0,s-15))
        tx,ty=q.x-r.x,q.y-r.y; n=math.hypot(tx,ty); out.append((p.x,p.y,ty/n,-tx/n))
    return np.array(out)
def merc(x,y,z):
    lat=SEC.LAT0+y/SEC.KY; lon=SEC.LON0+x/SEC.KX; n=2**z
    return (lon+180)/360*n*256, (1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)/2*n*256
os.makedirs('aer',exist_ok=True)
def ensure(z,tiles):
    miss=[t for t in tiles if not (os.path.exists(f'aer/{z}_{t[0]}_{t[1]}.jpg') and os.path.getsize(f'aer/{z}_{t[0]}_{t[1]}.jpg')>0)]
    if miss:
        open(f'g_list_{DSN}.txt','w').write(''.join(f'{z} {x} {y}\n' for x,y in miss))
        subprocess.run(f"cat g_list_{DSN}.txt | xargs -P 8 -n 3 sh -c 'curl -s -m 30 -o aer/$0_$1_$2.jpg https://cyberjapandata.gsi.go.jp/xyz/seamlessphoto/$0/$1/$2.jpg'",shell=True)
    return len(miss)
def render(s0,s1,u0,u1,res,z):
    ss=s0+(np.arange(int(round((s1-s0)/res)))+0.5)*res; uu=u0+(np.arange(int(round((u1-u0)/res)))+0.5)*res
    F=frames(ss)
    X=F[:,0:1]+uu[None,:]*F[:,2:3]; Y=F[:,1:2]+uu[None,:]*F[:,3:4]
    mx,my=merc(X,Y,z)
    tx0,tx1=int(mx.min()//256),int(mx.max()//256); ty0,ty1=int(my.min()//256),int(my.max()//256)
    tiles=[(x,y) for x in range(tx0,tx1+1) for y in range(ty0,ty1+1)]
    dl=ensure(z,tiles)
    mos=np.full(((ty1-ty0+1)*256,(tx1-tx0+1)*256,3),110,np.uint8)
    for x,y in tiles:
        im=cv2.imread(f'aer/{z}_{x}_{y}.jpg')
        if im is not None: mos[(y-ty0)*256:(y-ty0+1)*256,(x-tx0)*256:(x-tx0+1)*256]=im
    img=cv2.remap(mos,(mx-tx0*256).astype(np.float32),(my-ty0*256).astype(np.float32),cv2.INTER_LINEAR)
    return img, dl
P=2048
OUT=f'out5/{DSN}'; os.makedirs(OUT,exist_ok=True)
strips=[]; pages=[]
def place(img,meta):
    h,w=img.shape[:2]
    pi=next((i for i,pg in enumerate(pages) if pg['x']+w<=P),None)
    if pi is None:
        pages.append({'img':np.full((P,P,3),110,np.uint8),'x':0}); pi=len(pages)-1
    pg=pages[pi]; x=pg['x']; pg['img'][:h,x:x+w]=img
    meta.update(page=pi,x0=x,wpx=w,hpx=h); strips.append(meta); pg['x']+=w
NEAR_U,FAR_U=120,480
S0,S1=SEC.smin,SEC.smax
s=S0
while s<S1:
    e=min(S1,s+1024); img,dl=render(s,e,-NEAR_U,NEAR_U,0.5,18)
    place(img,dict(kind='near',s0=s,s1=e,u0=-NEAR_U,u1=NEAR_U,res=0.5)); print('near',round(s),round(e),img.shape,'dl',dl,flush=True); s=e
s=S0
while s<S1:
    e=min(S1,s+2048)
    for (a,b) in [(-FAR_U,-NEAR_U),(NEAR_U,FAR_U)]:
        img,dl=render(s,e,a,b,1.0,17)
        place(img,dict(kind='far',s0=s,s1=e,u0=a,u1=b,res=1.0)); print('far',round(s),round(e),a,b,img.shape,'dl',dl,flush=True)
    s=e
for i,pg in enumerate(pages): cv2.imwrite(f'{OUT}/ground{i}.jpg',pg['img'],[cv2.IMWRITE_JPEG_QUALITY,80])
json.dump({'ctrl':[[a,b] for a,b in SEC.ctrl],'page':P,'strips':strips,'start':SEC.wrange[0],'end':SEC.wrange[1],'gaps':[],'nearGaps':NEAR_GAPS},open(f'{OUT}/ground.json','w'))
print('pages',len(pages))
