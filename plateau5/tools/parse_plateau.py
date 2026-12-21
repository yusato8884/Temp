import json, math, glob, os, pickle, collections, sys
from multiprocessing import Pool
from lxml import etree
from shapely.geometry import Polygon, Point
from common import Sec, L as LINES
NS={'gml':'http://www.opengis.net/gml','bldg':'http://www.opengis.net/citygml/building/2.0','app':'http://www.opengis.net/citygml/appearance/2.0'}
G='{%s}'%NS['gml']; B='{%s}'%NS['bldg']; A='{%s}'%NS['app']
KIND={411:0,413:0,415:0,412:1,414:1,401:2,402:2,403:2,404:2,421:3,422:3,431:4,441:4,461:4}
SECN=os.environ.get('SEC','west'); SEC=Sec(SECN); U_MAX=520
band=SEC.line.buffer(15)
if SECN=='depot': band=band.union(Polygon(LINES['depot']['yard']).buffer(6))  # 車両基地の中には建てない
def read_app(fn):
    m={}
    for ev,el in etree.iterparse(fn, tag=A+'ParameterizedTexture'):
        img=el.findtext(A+'imageURI')
        for t in el.iter(A+'textureCoordinates'):
            m[t.get('ring').lstrip('#')]=(img,[float(v) for v in t.text.split()])
        el.clear()
    return m
def poslist(ring):
    v=[float(x) for x in ring.findtext(G+'posList').split()]
    return [(v[i],v[i+1],v[i+2]) for i in range(0,len(v),3)]
def work(fn):
    mesh=os.path.basename(fn).split('_')[1][:8]
    app=read_app(fn)
    lod1=[];lod2=[];st=collections.Counter()
    for ev,el in etree.iterparse(fn, tag=B+'Building'):
        st['all']+=1
        pl=el.find('bldg:lod0RoofEdge//gml:posList',NS)
        if pl is None:
            el.clear(); continue
        v=[float(x) for x in pl.text.split()]
        pts=[SEC.en(v[i],v[i+1]) for i in range(0,len(v),3)]
        zs=[float(x) for x in ' '.join(x.text for x in el.findall('bldg:lod1Solid//gml:posList',NS)).split()[2::3]]
        mh=el.findtext('bldg:measuredHeight',namespaces=NS)
        h=(max(zs)-min(zs)) if zs else (float(mh) if mh else 6)
        usage=el.findtext('bldg:usage',namespaces=NS)
        try: kind=KIND.get(int(usage),5) if usage else 5
        except ValueError: kind=5
        surfs=[]
        for bb in el.findall('bldg:boundedBy',NS):
            for s in bb:
                if s.tag.endswith('GroundSurface'): continue
                for poly in s.iter(G+'Polygon'):
                    ext=poly.find(G+'exterior/'+G+'LinearRing')
                    if ext is None: continue
                    rings=[ext]+list(poly.findall(G+'interior/'+G+'LinearRing'))
                    surfs.append([(poslist(r), app.get(r.get(G+'id'))) for r in rings])
        el.clear()
        while el.getprevious() is not None: del el.getparent()[0]
        if len(pts)<4: continue
        poly=Polygon(pts)
        if not poly.is_valid: poly=poly.buffer(0)
        if poly.is_empty or poly.area<8: continue
        if poly.geom_type!='Polygon': poly=max(poly.geoms,key=lambda g:g.area)
        c=poly.centroid; s=SEC.line.project(c)
        if s<SEC.smin or s>SEC.smax: continue
        px,py,tx,ty=SEC.frame(s); nx,ny=ty,-tx
        if abs((c.x-px)*nx+(c.y-py)*ny)>U_MAX: continue
        if poly.intersects(band): st['band']+=1; continue
        ring=list(poly.simplify(0.4,preserve_topology=True).exterior.coords)[:-1]
        textured=[sf for sf in surfs if sf[0][1]]
        rec=dict(s=s,mesh=mesh,ring=ring,h=max(2.5,min(h,250)),kind=kind)
        if surfs and len(textured)>=len(surfs)*0.5 and abs((c.x-px)*nx+(c.y-py)*ny)<350:
            rec['surfs']=[[([SEC.en(la,lo)+(z,) for la,lo,z in r], t) for r,t in sf] for sf in surfs]
            lod2.append(rec); st['lod2']+=1
        else:
            if len(ring)<3 or len(ring)>60: continue
            lod1.append(rec); st['lod1']+=1
    return mesh,lod1,lod2,st
if __name__=='__main__':
    files={}
    for fn in sorted(glob.glob('gml/*.gml' if SECN=='west' else f'gml_{SECN}/*.gml')):
        mesh=os.path.basename(fn).split('_')[1][:8]
        files.setdefault(mesh,fn)
    print(len(files),'meshes',flush=True)
    L1=[];L2=[];ST=collections.Counter()
    with Pool(2) as p:
        for mesh,l1,l2,st in p.imap_unordered(work, list(files.values())):
            L1+=l1;L2+=l2;ST+=st; print(mesh,dict(st),flush=True)
    # 同じ建物がメッシュ境界で重複していないか (gml_id は無いので重心で)
    seen=set(); U1=[]
    for b in L1:
        k=(round(Polygon(b['ring']).centroid.x,1),round(Polygon(b['ring']).centroid.y,1))
        if k in seen: continue
        seen.add(k); U1.append(b)
    print('total',dict(ST),'lod1',len(U1),'lod2',len(L2))
    pickle.dump((U1,L2),open(f'{SECN}_parse.pkl','wb'))
