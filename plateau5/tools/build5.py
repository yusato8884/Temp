import json, math, glob, struct, os, sys, pickle, collections, hashlib, bisect
import numpy as np
from shapely.geometry import Polygon, LineString as LS
from shapely.ops import unary_union, polygonize
from shapely.strtree import STRtree
from PIL import Image
import mapbox_earcut as earcut
from common import Sec, DS
DSN=sys.argv[1]; sec=DS[DSN][0]; SEC=Sec(sec,DS[DSN][1]); OUT=f'out5/{DSN}'; os.makedirs(OUT,exist_ok=True)
U_MAX=520; band=SEC.line.buffer(15)
def mkab(s):
    px,py,tx,ty=SEC.frame(s); nx,ny=ty,-tx; k=min(1.3,max(0.6,SEC.kAt(s)))
    return (lambda x,y:(((x-px)*tx+(y-py)*ty)*k,(x-px)*nx+(y-py)*ny))
W1,W2=pickle.load(open(f"{'depot' if sec=='depot' else 'west'}_parse.pkl",'rb'))
lod1=[]; lod2=[]
if sec in ('west','depot'):
    inr=lambda s: SEC.wrange[0]<=SEC.s2w(s)<SEC.wrange[1]
    from shapely.geometry import Polygon as _P
    def ulat(b):
        c=_P(b['ring']).centroid; X,Y,tx,ty=SEC.frame(b['s']); return abs((c.x-X)*ty-(c.y-Y)*tx)
    for b in W2:
        if inr(b['s']) and ulat(b)>150: W1.append(b)
    W2=[b for b in W2 if ulat(b)<=150]
    for b in W1:
        if not inr(b['s']): continue
        toab=mkab(b['s']); lod1.append(dict(w=SEC.s2w(b['s']),h=b['h'],kind=b['kind'],ab=[toab(x,y) for x,y in b['ring']]))
    for b in W2:
        if not inr(b['s']): continue
        b['w']=SEC.s2w(b['s']); b['toab']=mkab(b['s']); lod2.append(b)
else:
    # ── OSM の建物 (高さは西側 PLATEAU の同じくらいの面積の建物から借りる) ──
    BINS=[0,40,60,80,100,130,170,220,300,400,550,800,1200,2000,4000,1e9]
    binof=lambda a: max(0,bisect.bisect_right(BINS,a)-1)
    pool=collections.defaultdict(list)
    for b in W1:
        ar=Polygon(b['ring']).area; pool[(binof(ar),None)].append((b['h'],b['kind'])); pool[(binof(ar),b['kind'])].append((b['h'],b['kind']))
    for v in pool.values(): v.sort()
    hfrac=lambda key: int(hashlib.md5(key.encode()).hexdigest()[:8],16)/0xffffffff
    OSMKIND={'house':0,'detached':0,'residential':None,'apartments':1,'dormitory':1,'retail':2,'commercial':2,'office':2,'hotel':2,'supermarket':2,
     'school':3,'public':3,'hospital':3,'kindergarten':3,'university':3,'civic':3,'government':3,'temple':5,'shrine':5,
     'industrial':4,'warehouse':4,'factory':4,'garage':5,'train_station':2}
    SKIP={'roof','bridge','construction','ruins','carport'}
    en=lambda p: SEC.en(p['lat'],p['lon'])
    seen=set(); osm=[]; st=collections.Counter()
    for fn in sorted(glob.glob(f'osmb/{sec}_*.json')):
        for e in json.load(open(fn))['elements']:
            key=(e['type'],e['id'])
            if key in seen: continue
            seen.add(key); t=e.get('tags',{}); bt=t.get('building','yes')
            if bt in SKIP: continue
            try:
                if e['type']=='way': poly=Polygon([en(p) for p in e['geometry']])
                else:
                    ps=list(polygonize(unary_union([LS([en(p) for p in m['geometry']]) for m in e['members'] if m.get('geometry') and m['role']=='outer'])))
                    if not ps: continue
                    poly=max(ps,key=lambda p:p.area)
            except Exception: continue
            if not poly.is_valid: poly=poly.buffer(0)
            if poly.is_empty or poly.area<8: continue
            if poly.geom_type!='Polygon': poly=max(poly.geoms,key=lambda g:g.area)
            c=poly.centroid; s=SEC.line.project(c)
            if s<SEC.smin or s>SEC.smax: continue
            px,py,tx,ty=SEC.frame(s)
            if abs((c.x-px)*ty-(c.y-py)*tx)>U_MAX: continue
            if poly.intersects(band): st['band']+=1; continue
            ring=list(poly.simplify(0.4,preserve_topology=True).exterior.coords)[:-1]
            if len(ring)<3 or len(ring)>60: continue
            kind=OSMKIND.get(bt); lv=t.get('building:levels'); ht=t.get('height')
            cand=pool.get((binof(poly.area),kind)) or pool.get((binof(poly.area),None))
            h0,k0=cand[min(len(cand)-1,int(hfrac(f"{e['type']}{e['id']}")*len(cand)))]
            if kind is None: kind=k0
            try:
                if ht: h=float(ht.replace('m','').strip())
                elif lv: h=float(lv)*3.0+1.0
                else: h=h0
            except ValueError: h=h0
            toab=mkab(s)
            osm.append(dict(w=SEC.s2w(s),h=max(2.5,min(h,200)),kind=kind,ab=[toab(x,y) for x,y in ring],poly=poly))
    osm.sort(key=lambda b:-b['poly'].area)
    tree=STRtree([b['poly'] for b in osm]); drop=set()
    for i,b in enumerate(osm):
        if i in drop: continue
        for j in tree.query(b['poly']):
            j=int(j)
            if j<=i or j in drop: continue
            try: inter=b['poly'].intersection(osm[j]['poly']).area
            except Exception: continue
            if inter>0.3*osm[j]['poly'].area: drop.add(j)
    for i,b in enumerate(osm):
        if i not in drop: b.pop('poly'); lod1.append(b)
    n_osm=len(lod1)
    # ── ランダムに建てた建物 (fill2.py) ──
    for r in pickle.load(open(f'out5/{sec}_fill.pkl','rb')):
        k=min(1.3,max(0.6,SEC.kAt(r['cs'])))
        lod1.append(dict(w=SEC.s2w(r['cs']),h=r['h'],kind=r['kind'],ab=[((s-r['cs'])*k,u) for u,s in r['ring']]))
    print('osm',n_osm,'fill',len(lod1)-n_osm,dict(st))
recs1=[(b['w'],b['h'],b['kind'],b['ab']) for b in lod1]
# ── LOD2 (west) ──
pages=[]; place={}; P=2048; PAD=2
if lod2:
    imgs={}
    for b in lod2:
        for sf in b['surfs']:
            for r,t in sf:
                if t: imgs.setdefault(t[0],None)
    tot=0
    for key in list(imgs):
        p='tex5/'+key.replace('/','__')
        if os.path.exists(p) and os.path.getsize(p)>0:
            try: im=Image.open(p); imgs[key]=im.size; tot+=im.size[0]*im.size[1]
            except Exception: imgs.pop(key)
        else: imgs.pop(key)
    TARGET=float(os.environ.get('TEXMPX','14'))*1e6; sc=min(1.0,math.sqrt(TARGET/max(tot,1)))
    print('lod2 textures',len(imgs),'Mpx',round(tot/1e6,1),'scale',round(sc,3))
    cur=None
    wof={}
    for bb in lod2:
        for sf in bb['surfs']:
            for r,t in sf:
                if t: wof.setdefault(t[0],bb['w'])
    for key in sorted(imgs, key=lambda k:(int(wof[k]//500),-imgs[k][1])):
        w0,h0=imgs[key]; w=max(4,min(P-2*PAD,round(w0*sc))); h=max(4,min(P-2*PAD,round(h0*sc)))
        if cur is None or cur['x']+w+2*PAD>P:
            if cur is not None: cur['y']+=cur['rowh']; cur['x']=0; cur['rowh']=0
            if cur is None or cur['y']+h+2*PAD>P:
                cur={'img':Image.new('RGB',(P,P),(150,150,150)),'x':0,'y':0,'rowh':0}; pages.append(cur)
        im=Image.open('tex5/'+key.replace('/','__')).convert('RGB').resize((w,h),Image.LANCZOS)
        x,y=cur['x']+PAD,cur['y']+PAD
        cur['img'].paste(im.resize((w+2*PAD,h+2*PAD),Image.NEAREST),(x-PAD,y-PAD)); cur['img'].paste(im,(x,y))
        place[key]=(len(pages)-1,x,y,w,h); cur['x']+=w+2*PAD; cur['rowh']=max(cur['rowh'],h+2*PAD)
    for i,pg in enumerate(pages): pg['img'].save(f'{OUT}/tex{i}.jpg',quality=80)
    print('atlas pages',len(pages))
def tri3d(rings):
    P0=np.array(rings[0]); n=np.zeros(3)
    for i in range(len(P0)):
        a=P0[i]; b=P0[(i+1)%len(P0)]
        n+=[(a[1]-b[1])*(a[2]+b[2]),(a[2]-b[2])*(a[0]+b[0]),(a[0]-b[0])*(a[1]+b[1])]
    ax=int(np.argmax(np.abs(n))); keep=[i for i in range(3) if i!=ax]
    allp=np.vstack([np.array(r) for r in rings]); ends=np.cumsum([len(r) for r in rings]).astype(np.uint32)
    idx=earcut.triangulate_float64(allp[:,keep],ends).reshape(-1,3); out=[]
    for t in idx:
        a,b,c=allp[t[0]],allp[t[1]],allp[t[2]]
        out.append(t if np.dot(np.cross(b-a,c-a),n)>=0 else t[[0,2,1]])
    return allp,out
recs2=[]
for b in lod2:
    zmin=min(p[2] for sf in b['surfs'] for r,_ in sf for p in r)
    byp=collections.defaultdict(list)
    for sf in b['surfs']:
        rings=[]; uvs=[]; key=None
        for r,t in sf:
            pts=r[:-1] if r[0]==r[-1] else r
            if len(pts)<3: continue
            rings.append([(x,y,z-zmin) for x,y,z in pts])
            if t: key=t[0]; uv=t[1]; uv=[(uv[i],uv[i+1]) for i in range(0,len(uv),2)][:len(pts)]
            else: uv=[(0,0)]*len(pts)
            uv+= [(0,0)]*(len(pts)-len(uv)); uvs+=uv
        if not rings: continue
        try: allp,tris=tri3d(rings)
        except Exception: continue
        if key in place:
            pg,x,y,w,h=place[key]; uvm=[((x+u*w)/P, 1-(y+(1-v)*h)/P) for u,v in uvs]
        else: pg=-1; uvm=None
        for t in tris:
            for i in t:
                X,Y,Zz=allp[i]; a,bb=b['toab'](X,Y)
                byp[pg].append((a,bb,Zz, uvm[i] if uvm else (-1,-1)))
    for pg,vs in byp.items(): recs2.append((b['w'],pg,b['kind'],vs))
recs2=[r for r in recs2 if max(abs(c) for v in r[3] for c in v[:3])<3000]
recs1=[r for r in recs1 if max(abs(c) for p in r[3] for c in p)<3000 and 3<=len(r[3])<=255]
def pad4(bb): return bb+b'\0'*((-len(bb))%4)
recs1.sort(key=lambda r:r[0]); recs2.sort(key=lambda r:r[0])
N1=len(recs1); N2=len(recs2)
q16=lambda x:int(max(0,min(65535,round(x*65535))))
parts=[struct.pack('<IIII',4,N1,N2,len(pages))]
parts.append(pad4(np.array([r[0] for r in recs1],np.float32).tobytes()))
parts.append(pad4(np.array([min(65535,round(r[1]*10)) for r in recs1],np.uint16).tobytes()))
parts.append(pad4(np.array([r[2] for r in recs1],np.uint8).tobytes()))
parts.append(pad4(np.array([len(r[3]) for r in recs1],np.uint8).tobytes()))
parts.append(pad4(np.array([round(c*10) for r in recs1 for p in r[3] for c in p],np.int16).tobytes()))
parts.append(pad4(np.array([r[0] for r in recs2],np.float32).tobytes()))
parts.append(pad4(np.array([r[1] & 0xff for r in recs2],np.uint8).tobytes()))
parts.append(pad4(np.array([r[2] for r in recs2],np.uint8).tobytes()))
parts.append(pad4(np.array([len(r[3]) for r in recs2],np.uint32).tobytes()))
parts.append(pad4(np.array([round(c*10) for r in recs2 for v in r[3] for c in v[:3]],np.int16).tobytes()))
parts.append(pad4(np.array([q16(c) if v[3][0]>=0 else 0 for r in recs2 for v in r[3] for c in v[3]],np.uint16).tobytes()))
blob=b''.join(parts); open(f'{OUT}/buildings.bin','wb').write(blob)
print(sec,'lod1',N1,'lod2 parts',N2,'bytes',len(blob))
