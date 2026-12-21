import json, math, os, numpy as np
from shapely.geometry import LineString
L=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'lines.json')))
WMAP={
 'west':[('三鷹',-9500),('吉祥寺',-7900),('西荻窪',-6300),('荻窪',-4400),('阿佐ケ谷',-2500),('高円寺',-1500),('中野',0),('落合',2000)],
 'sobu':[('西船橋',34500),('船橋',37200),('東船橋',39100),('津田沼',42400)],
 'depot':[('東陽町',17400),('分岐',17750),('坑口',18420),('構内端',19250)],
 'toyo':[('西船橋',34500),('東海神',36500),('飯山満',39400),('北習志野',41300),('船橋日大前',43800),('八千代緑が丘',46000),('八千代中央',48000),('村上',49700),('東葉勝田台',50700)],
}
# 建物・地面を置く w の範囲
WRANGE={'depot':(18330,19600),'west':(-9750,1300),'sobu':(34500,42700),'toyo':(34500,51000)}
# データセット名 → (線, w の範囲)
DS={'depot':('depot',(18330,19600)),'nakano':('west',(-400,1300)),'west':('west',(-9750,-400)),'sobu':('sobu',(34500,42700)),'toyo':('toyo',(34500,51000))}
class Sec:
    def __init__(s,name,wrange=None):
        c=L[name]; s.name=name
        s.LAT0,s.LON0=c['lat0'],c['lon0']
        s.KX=111320*math.cos(math.radians(s.LAT0)); s.KY=110940
        P=c['pts']; E=400.0
        def ext(a,b):
            dx,dy=a[0]-b[0],a[1]-b[1]; n=math.hypot(dx,dy); return (a[0]+dx/n*E,a[1]+dy/n*E)
        P=[ext(P[0],P[min(5,len(P)-1)])]+P+[ext(P[-1],P[max(-6,-len(P))])]
        s.line=LineString(P); s.S={k:v+E for k,v in c['S'].items()}; s.struct=[[a+E,b+E,t] for a,b,t in c['struct']]
        s.ctrl=[(s.S[n],w) for n,w in WMAP[name]]
        s.cs=np.array([a for a,b in s.ctrl],float); s.cw=np.array([b for a,b in s.ctrl],float)
        s.wrange=wrange or WRANGE[name]
        s.smin=s.w2s(s.wrange[0]); s.smax=min(s.line.length-1,s.w2s(s.wrange[1]))
    def s2w(s,x):
        cs,cw=s.cs,s.cw
        if x<cs[0]: return float(cw[0]+(x-cs[0]))
        if x>cs[-1]: return float(cw[-1]+(x-cs[-1]))
        return float(np.interp(x,cs,cw))
    def w2s(s,w):
        cs,cw=s.cs,s.cw
        if w<cw[0]: return float(cs[0]+(w-cw[0]))
        if w>cw[-1]: return float(cs[-1]+(w-cw[-1]))
        return float(np.interp(w,cw,cs))
    def kAt(s,x):
        cs,cw=s.cs,s.cw
        if x<=cs[0] or x>=cs[-1]: return 1.0
        i=int(np.clip(np.searchsorted(cs,x)-1,0,len(cs)-2)); return (cw[i+1]-cw[i])/(cs[i+1]-cs[i])
    def en(s,lat,lon): return ((lon-s.LON0)*s.KX,(lat-s.LAT0)*s.KY)
    def ll(s,x,y): return (s.LAT0+y/s.KY, s.LON0+x/s.KX)
    def frame(s,x,d=5):
        L=s.line.length
        p=s.line.interpolate(x); q=s.line.interpolate(min(L,x+d)); r=s.line.interpolate(max(0,x-d))
        tx,ty=q.x-r.x,q.y-r.y; n=math.hypot(tx,ty); return p.x,p.y,tx/n,ty/n
