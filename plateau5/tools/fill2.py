# 建物の無い所(OSMに建物が無い市街地)にランダムな建物を建てる。結果は (s,u) の足跡 → (a,b)
import json, math, sys, pickle, random
import numpy as np, cv2
from common import Sec
sec=sys.argv[1]; SEC=Sec(sec)
S0=math.floor(SEC.smin); S1=math.ceil(SEC.smax); U=480
m=np.load(f'out5/{sec}_masks.npz'); B,R,X=m['B'],m['R'],m['X']
a=cv2.imread(f'out5/{sec}_aer1m.jpg').astype(np.float32)
H,W=B.shape
b_,g_,r_=a[...,0],a[...,1],a[...,2]
exg=2*g_-r_-b_
gray=cv2.cvtColor(a.astype(np.uint8),cv2.COLOR_BGR2GRAY).astype(np.float32)
mu=cv2.blur(gray,(5,5)); sd=np.sqrt(np.maximum(0,cv2.blur(gray*gray,(5,5))-mu*mu))
# 道路の向き (構造テンソル、90°周期)
gx=cv2.Sobel(gray,cv2.CV_32F,1,0,ksize=3); gy=cv2.Sobel(gray,cv2.CV_32F,0,1,ksize=3)
th=np.arctan2(gy,gx); mag=np.hypot(gx,gy)
c4=cv2.blur(mag*np.cos(4*th),(41,41)); s4=cv2.blur(mag*np.sin(4*th),(41,41))
ang=np.arctan2(s4,c4)/4  # 画像の x(=u) 軸から
k=lambda n: np.ones((n,n),np.uint8)
occ=((cv2.dilate(B,k(5))>0)|(cv2.dilate(R,k(3))>0)|(X>0)).astype(np.uint8)
veg=(cv2.blur(exg,(7,7))>16)
smooth=(cv2.blur(sd,(9,9))<6.0)
edge=cv2.blur(cv2.Canny(gray.astype(np.uint8),60,140).astype(np.float32)/255,(31,31))
bad=occ|veg|smooth|(edge<0.15)
stS=[SEC.S[n] for n in SEC.S]
rng=random.Random(1234)
def rect(cs,cu,w,d,t):
    # w: u方向(道路に平行), d: s方向。角度 t
    c,s=math.cos(t),math.sin(t)
    pts=[]
    for (x,y) in [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]:
        pts.append((cu+x*c-y*s, cs+x*s+y*c))
    return pts  # (u, s) pixel offsets (u は U を足す前)
def samples(cs,cu,w,d,t,n=5):
    c,s=math.cos(t),math.sin(t); out=[]
    for i in range(n):
        for j in range(n):
            x=(i/(n-1)-0.5)*(w+1.0); y=(j/(n-1)-0.5)*(d+1.0)
            out.append((cu+x*c-y*s+U, cs+x*s+y*c-S0))
    return np.array(out)
recs=[]
cand=[(s,u) for s in range(S0+3,S1-3,4) for u in range(-U+6,U-6,4)]
rng.shuffle(cand)
nH=nA=nC=0
for cs,cu in cand:
    r_,c_=cs-S0,cu+U
    if bad[r_,c_]: continue
    t=float(ang[r_,c_])+rng.uniform(-0.05,0.05)
    nearSt=min(abs(cs-x) for x in stS)<380
    p=rng.random()
    opts=[]
    if nearSt and p<0.35: opts.append(('C',rng.uniform(10,18),rng.uniform(12,22),rng.uniform(11,26),2))
    elif p<0.12: opts.append(('A',rng.uniform(12,16),rng.uniform(22,40),rng.uniform(9,15),1))
    opts.append(('H',rng.uniform(6.5,9.5),rng.uniform(7,11),rng.uniform(6.2,9.2),0))
    for kind,w,d,h,kd in opts:
        if rng.random()<0.5: w,d=d,w
        P=samples(cs,cu,w,d,t,6 if max(w,d)>14 else 4)
        pi=np.round(P).astype(int)
        if (pi[:,0]<0).any() or (pi[:,0]>=W).any() or (pi[:,1]<0).any() or (pi[:,1]>=H).any(): continue
        if bad[pi[:,1],pi[:,0]].any(): continue
        poly=np.array([(u+U,s-S0) for u,s in rect(cs,cu,w+1.8,d+1.8,t)],np.float32)
        cv2.fillPoly(bad,[np.round(poly).astype(np.int32)],1)
        recs.append(dict(cs=cs,cu=cu,ring=rect(cs,cu,w,d,t),h=h,kind=kd))
        if kind=='H': nH+=1
        elif kind=='A': nA+=1
        else: nC+=1
        break
print(sec,'fill houses',nH,'apts',nA,'commercial',nC)
pickle.dump(recs,open(f'out5/{sec}_fill.pkl','wb'))
# 確認用画像
vis=a.astype(np.uint8).copy()
for rc in recs:
    p=np.array([(u+U,s-S0) for u,s in rc['ring']],np.int32)
    cv2.fillPoly(vis,[p],(0,140,255))
cv2.imwrite(f'/tmp/{sec}_fill.jpg',vis[int(sys.argv[2]):int(sys.argv[2])+1000] if len(sys.argv)>2 else vis[2000:3000])
