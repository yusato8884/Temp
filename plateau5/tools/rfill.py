import json, math, glob, sys, pickle
import numpy as np, cv2
from common import Sec
from rast import aerial, to_su, densify
sec=sys.argv[1]; SEC=Sec(sec)
S0=math.floor(SEC.smin); S1=math.ceil(SEC.smax); U=480
H=S1-S0; W=2*U
def pix(s,u): return np.stack([u+U, s-S0],1)
def xy_of(geom): return [SEC.en(p['lat'],p['lon']) for p in geom]
def draw_poly(mask, coords, val=255):
    d=np.array(densify(coords,4.0)); s,u=to_su(SEC,d)
    if (np.abs(u)>U+200).all() or s.max()<S0 or s.min()>S1: return
    p=np.round(pix(s,u)).astype(np.int32)
    cv2.fillPoly(mask,[p],val)
def draw_line(mask, coords, th, val=255):
    d=np.array(densify(coords,4.0)); s,u=to_su(SEC,d)
    p=np.round(pix(s,u)).astype(np.int32)
    cv2.polylines(mask,[p],False,val,max(1,int(round(th))))
if __name__=='__main__':
    aer=aerial(SEC,S0,S1,-U,U,1.0,17); cv2.imwrite(f'out5/{sec}_aer1m.jpg',aer,[cv2.IMWRITE_JPEG_QUALITY,85])
    B=np.zeros((H,W),np.uint8); R=B.copy(); X=B.copy()
    seen=set()
    for fn in glob.glob(f'osmb/{sec}_*.json'):
        for e in json.load(open(fn))['elements']:
            if (e['type'],e['id']) in seen: continue
            seen.add((e['type'],e['id']))
            if e['type']=='way': draw_poly(B,xy_of(e['geometry']))
            else:
                for m in e.get('members',[]):
                    if m.get('geometry') and m.get('role')=='outer': draw_poly(B,xy_of(m['geometry']))
    RW={'motorway':14,'trunk':14,'primary':12,'secondary':10,'tertiary':8,'motorway_link':7,'trunk_link':7,'primary_link':7,'residential':5,'unclassified':5,'service':4,'living_street':4,'pedestrian':4,'track':3,'footway':2,'cycleway':2,'path':1.5,'steps':2}
    EXL={'landuse':{'farmland','forest','grass','meadow','cemetery','greenfield','construction','recreation_ground','railway','flowerbed','orchard','village_green','allotments','reservoir','basin'},
         'leisure':{'park','playground','pitch','garden','golf_course','recreation_ground','sports_centre','stadium','swimming_pool','nature_reserve','track'},
         'natural':{'wood','water','grassland','scrub','wetland','heath','bare_rock'},
         'amenity':{'parking','school','kindergarten','university','college','hospital','marketplace'}}
    seen=set()
    for fn in glob.glob(f'osmx/{sec}_*.json'):
        for e in json.load(open(fn))['elements']:
            if (e['type'],e['id']) in seen: continue
            seen.add((e['type'],e['id'])); t=e.get('tags',{})
            if e['type']=='way' and 'highway' in t:
                if t.get('tunnel')=='yes': continue
                w=RW.get(t['highway'],3)
                if t.get('bridge')=='yes' or t.get('layer','0') not in ('0',''): w=w  # 高架道路の下にも建てない
                draw_line(R,xy_of(e['geometry']),w); continue
            if e['type']=='way' and t.get('waterway') in ('river','stream','canal','drain','ditch'):
                draw_line(X,xy_of(e['geometry']),6 if t['waterway'] in ('river','canal') else 3); continue
            if any(t.get(k) in v for k,v in EXL.items()):
                if e['type']=='way' and len(e['geometry'])>=3: draw_poly(X,xy_of(e['geometry']))
                elif e['type']=='relation':
                    for m in e.get('members',[]):
                        if m.get('geometry') and m.get('role')=='outer' and len(m['geometry'])>=3: draw_poly(X,xy_of(m['geometry']))
    rail=json.load(open('rail.json'))['elements']
    for e in rail:
        if e['type']=='way' and e['tags'].get('railway') in ('rail','subway','light_rail') and e['tags'].get('tunnel')!='yes':
            draw_line(X,xy_of(e['geometry']),12)
    X[:,U-18:U+18]=255
    np.savez_compressed(f'out5/{sec}_masks.npz',B=B,R=R,X=X)
    print('masks done',H,W,flush=True)
