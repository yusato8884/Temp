import json, math, subprocess, os, time
from shapely.geometry import LineString
from shapely.ops import substring
L=json.load(open('lines.json'))
os.makedirs('osmx',exist_ok=True)
for sec in ['sobu','toyo']:
    c=L[sec]; LAT0,LON0=c['lat0'],c['lon0']
    KX=111320*math.cos(math.radians(LAT0)); KY=110940
    line=LineString(c['pts']); n=0; s=0
    while s<line.length:
        e=min(line.length,s+4000)
        poly=substring(line,max(0,s-50),e).buffer(580).simplify(20)
        coords=' '.join(f"{LAT0+y/KY:.5f} {LON0+x/KX:.5f}" for x,y in poly.exterior.coords[:-1])
        q=f'[out:json][timeout:300];(way["highway"](poly:"{coords}");way["landuse"](poly:"{coords}");way["leisure"](poly:"{coords}");way["natural"](poly:"{coords}");way["waterway"](poly:"{coords}");way["amenity"~"school|parking|university|college|kindergarten|hospital"](poly:"{coords}");relation["landuse"](poly:"{coords}");relation["natural"](poly:"{coords}");relation["leisure"](poly:"{coords}"););out geom tags;'
        fn=f'osmx/{sec}_{n}.json'
        for attempt in range(4):
            if os.path.exists(fn) and os.path.getsize(fn)>1000 and open(fn).read(1)=='{': break
            open('q2.txt','w').write(q)
            subprocess.run(['curl','-s','-m','400','--data-urlencode','data@q2.txt','https://maps.mail.ru/osm/tools/overpass/api/interpreter','-o',fn])
            time.sleep(5)
        try: k=len(json.load(open(fn))['elements'])
        except Exception as ex: k=f'ERR {ex}'
        print(sec,n,round(s),round(e),k,flush=True)
        s=e; n+=1
