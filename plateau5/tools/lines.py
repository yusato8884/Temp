import json, math, networkx as nx
from shapely.geometry import LineString, Point
d=json.load(open('rail.json'))['elements']
SEC={
 'west':dict(lat0=35.705,lon0=139.62,names=['中央緩行線'],stops=[('三鷹',None),('中野',None)],ext=('東京メトロ東西線',('中野','落合')),
   st=['三鷹','吉祥寺','西荻窪','荻窪','阿佐ケ谷','高円寺','中野','落合']),
 'sobu':dict(lat0=35.70,lon0=139.99,names=['総武緩行線','総武本線','総武快速線'],stops=[('西船橋',None),('津田沼',None)],st=['西船橋','船橋','東船橋','津田沼']),
 'toyo':dict(lat0=35.715,lon0=140.04,names=['東葉高速線'],stops=[('西船橋',None),('東葉勝田台',None)],st=['西船橋','東海神','飯山満','北習志野','船橋日大前','八千代緑が丘','八千代中央','村上','東葉勝田台']),
}
stn={}
for e in d:
    if e['type']=='node' and 'name' in e.get('tags',{}):
        stn.setdefault(e['tags']['name'],[]).append((e['lat'],e['lon'],e['tags'].get('operator','')))
def stpos(name, prefer=None):
    c=stn[name]
    if prefer:
        for x in c:
            if prefer in x[2]: return x[0],x[1]
    return c[0][0],c[0][1]
def path(names, a, b, en):
    G=nx.Graph(); info={}
    for e in d:
        if e['type']!='way': continue
        nm=e['tags'].get('name')
        if nm in names: fac=1
        elif nm is None and e['tags'].get('railway') in ('rail','subway'): fac=8
        else: continue
        g=[(round(p['lat'],7),round(p['lon'],7)) for p in e['geometry']]
        for p,q in zip(g,g[1:]):
            G.add_edge(p,q,weight=fac*math.dist(en(*p),en(*q)))
            info[frozenset((p,q))]=e['tags']
    def near(ll):
        P=en(*ll); return min(G.nodes, key=lambda n: math.dist(en(*n),P))
    na,nb=near(a),near(b)
    nodes=nx.shortest_path(G,na,nb,weight='weight')
    segs=[info[frozenset((p,q))] for p,q in zip(nodes,nodes[1:])]
    return [en(*n) for n in nodes], segs
out={}
for k,c in SEC.items():
    LAT0,LON0=c['lat0'],c['lon0']
    KX=111320*math.cos(math.radians(LAT0)); KY=110940
    en=lambda lat,lon,KX=KX,LAT0=LAT0,LON0=LON0:((lon-LON0)*KX,(lat-LAT0)*KY)
    pref='東葉' if k=='toyo' else ('東日本' if k!='toyo' else None)
    a=stpos(c['stops'][0][0],pref); b=stpos(c['stops'][1][0],pref)
    pts,segs=path(c['names'],a,b,en)
    if 'ext' in c:
        nm,(sa,sb)=c['ext']
        p2,s2=path([nm],stpos(sa,'東京地下鉄') if False else stpos(sa),stpos(sb),en)
        # p2 は 中野→落合。pts は 三鷹→中野。つなぐ
        pts=pts+p2[1:]; segs=segs+s2
    # 重複・近接点除去
    P=[pts[0]]; SG=[]
    for i in range(1,len(pts)):
        if math.dist(P[-1],pts[i])>0.3: P.append(pts[i]); SG.append(segs[i-1])
    line=LineString(P)
    S={}
    for n in c['st']:
        ll=stpos(n, '東葉' if (k=='toyo' and n!='西船橋') else ('東京地下鉄' if n=='落合' else '東日本') )
        S[n]=line.project(Point(en(*ll))); 
    # 構造 (tunnel/bridge) の区間
    acc=0; struct=[]
    for i,t in enumerate(SG):
        l=math.dist(P[i],P[i+1])
        kind='tunnel' if t.get('tunnel') in ('yes','building_passage') else ('bridge' if t.get('bridge') else 'ground')
        if struct and struct[-1][2]==kind: struct[-1][1]=acc+l
        else: struct.append([acc,acc+l,kind])
        acc+=l
    print(k,'len',round(line.length),{n:round(v) for n,v in S.items()})
    if k=='toyo': print([(round(a),round(b),t) for a,b,t in struct])
    out[k]=dict(lat0=LAT0,lon0=LON0,pts=P,S=S,struct=struct)
json.dump(out,open('lines.json','w'),ensure_ascii=False)
