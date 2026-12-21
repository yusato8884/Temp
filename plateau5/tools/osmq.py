import json, math, subprocess, os
from shapely.geometry import LineString
from shapely.ops import substring
L=json.load(open('lines.json'))
os.makedirs('osmb',exist_ok=True)
for sec in ['sobu','toyo']:
    c=L[sec]; LAT0,LON0=c['lat0'],c['lon0']
    KX=111320*math.cos(math.radians(LAT0)); KY=110940
    line=LineString(c['pts']); n=0
    s=0
    while s<line.length:
        e=min(line.length,s+2500)
        poly=substring(line,max(0,s-50),e).buffer(580).simplify(20)
        coords=' '.join(f"{LAT0+y/KY:.5f} {LON0+x/KX:.5f}" for x,y in poly.exterior.coords[:-1])
        q=f'[out:json][timeout:300];(way["building"](poly:"{coords}");relation["building"](poly:"{coords}"););out geom tags;'
        fn=f'osmb/{sec}_{n}.json'
        if not os.path.exists(fn) or os.path.getsize(fn)<1000:
            open('q.txt','w').write(q)
            subprocess.run(['curl','-s','-m','400','--data-urlencode','data@q.txt','https://maps.mail.ru/osm/tools/overpass/api/interpreter','-o',fn])
        try: k=len(json.load(open(fn))['elements'])
        except Exception as ex: k=f'ERR {ex}'
        print(sec,n,round(s),round(e),k,flush=True)
        s=e; n+=1
