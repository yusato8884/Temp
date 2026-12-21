import sys
import json, math, os
from shapely.geometry import LineString, Point
from remotezip import RemoteZip
SEC=sys.argv[1] if len(sys.argv)>1 else 'west'
L=json.load(open('lines.json')); c=L[SEC]
LAT0,LON0=c['lat0'],c['lon0']; KX=111320*math.cos(math.radians(LAT0)); KY=110940
line=LineString(c['pts'])
from shapely.ops import substring
corr=(substring(line,0,c['S']['中野']+1500) if SEC=='west' else substring(line,c['S']['坑口']-300,line.length)).buffer(600)
def mesh3(lat, lon):
    a = lat*1.5; p=int(a); a2=(a-p)*8; q=int(a2); a3=(a2-q)*10; r=int(a3)
    b = lon-100; u=int(b); b2=(b-u)*8; v=int(b2); b3=(b2-v)*10; w=int(b3)
    return f"{p}{u}{q}{v}{r}{w}"
codes=set(); minx,miny,maxx,maxy=corr.bounds
x=minx
while x<=maxx:
    y=miny
    while y<=maxy:
        if corr.contains(Point(x,y)): codes.add(mesh3(LAT0+y/KY, LON0+x/KX))
        y+=80
    x+=80
print(len(codes),sorted(codes))
GD='gml' if SEC=='west' else f'gml_{SEC}'
os.makedirs(GD,exist_ok=True)
for url in open('urls.txt' if SEC=='west' else f'urls_{SEC}.txt').read().split():
    name=url.split('/')[-1].split('_')[1]
    with RemoteZip(url) as z:
        names=set(z.namelist())
        for cd in sorted(codes):
            fn=f'udx/bldg/{cd}_bldg_6697_op.gml'
            if fn not in names: continue
            import glob as _g
            if _g.glob(f'{GD}/*_{cd}.gml'): continue
            open(f'{GD}/{name}_{cd}.gml','wb').write(z.read(fn))
            print(name,cd,flush=True)
        json.dump(sorted(n for n in names if '_appearance/' in n and n.split('/')[2][:8] in codes and not n.endswith('/')), open(f'gml/{name}_app.json' if SEC=='west' else f'gml/{SEC}_{name}_app.json','w'))
