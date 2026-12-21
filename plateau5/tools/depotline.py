# 深川車庫線: 東陽町 → (東西線) → 分岐 → 車庫線のトンネル → 坑口 → 構内 (西へ)
import json, math
from shapely.geometry import LineString, Point, Polygon
d=json.load(open('depot.json'))['elements']; R=json.load(open('rail.json'))['elements'] if False else None
W={e['id']:e for e in d if e['type']=='way'}
LAT0,LON0=35.665,139.82; KX=111320*math.cos(math.radians(LAT0)); KY=110940
en=lambda p:((p['lon']-LON0)*KX,(p['lat']-LAT0)*KY)
def geom(i,rev=False):
    g=[en(p) for p in W[i]['geometry']]; return g[::-1] if rev else g
# 本線 (東西線 西船橋方面の線 172320499 は東から西向き) から分岐点まで
main=[en(p) for p in W[172320499]['geometry']] if 172320499 in W else None
dep=geom(66208540)  # トンネル: 分岐(北) → 坑口(南)
if dep[0][1]<dep[-1][1]: dep=dep[::-1]
yard=[]
for i in (66208535,66208539,66208538):
    g=geom(i)
    if yard and math.dist(yard[-1],g[-1])<math.dist(yard[-1],g[0]): g=g[::-1]
    if not yard and math.dist(dep[-1],g[-1])<math.dist(dep[-1],g[0]): g=g[::-1]
    yard+= g if not yard else g[1:]
J=dep[0]
toyo=en({'lat':35.6695961,'lon':139.8174761})
# 東陽町 → 分岐点: ほぼまっすぐ東 (東西線の線路沿い)
pts=[toyo,J]+dep[1:]
for p in yard:
    if math.dist(pts[-1],p)>0.3: pts.append(p)
line=LineString(pts)
portal=line.project(Point(dep[-1])); sJ=line.project(Point(J))
print('len',round(line.length),'J',round(sJ),'portal',round(portal))
yp=[en(p) for p in W[139116527]['geometry']]
json_line=dict(lat0=LAT0,lon0=LON0,pts=pts,S={'東陽町':0.0,'分岐':sJ,'坑口':portal,'構内端':line.length},struct=[[0,portal,'tunnel'],[portal,line.length,'ground']],yard=yp)
L=json.load(open('lines.json')); L['depot']=json_line; json.dump(L,open('lines.json','w'),ensure_ascii=False)
print('yard poly area',round(Polygon(yp).area))
