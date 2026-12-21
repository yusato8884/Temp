import sys
SEC=sys.argv[1] if len(sys.argv)>1 else 'west'
import json, os, pickle, collections, threading, queue
from remotezip import RemoteZip
L1,L2=pickle.load(open(f'{SEC}_parse.pkl','rb'))
imgs=set()
for b in L2:
  for sf in b['surfs']:
    for r,t in sf:
      if t: imgs.add(t[0])
urls={u.split('/')[-1].split('_')[1]:u for u in open('urls.txt' if SEC=='west' else f'urls_{SEC}.txt').read().split()}
have=collections.defaultdict(list)
for n in urls:
  for x in json.load(open(f'gml/{n}_app.json' if SEC=='west' else f'gml/{SEC}_{n}_app.json')): have[x.split('/',2)[2]].append((n,x))
os.makedirs('tex5',exist_ok=True)
jobs=collections.defaultdict(list)
for im in imgs:
    out='tex5/'+im.replace('/','__')
    if os.path.exists(out) and os.path.getsize(out)>0: continue
    n,full=have[im][0]; jobs[n].append((full,out))
print({k:len(v) for k,v in jobs.items()},flush=True)
def run(n,lst):
    z=RemoteZip(urls[n])
    for i,(full,out) in enumerate(lst):
        try: open(out,'wb').write(z.read(full))
        except Exception as e: print('ERR',full,e,flush=True)
        if i%200==0: print(n,i,len(lst),flush=True)
ths=[]
for n,lst in jobs.items():
    k=2
    for j in range(k):
        t=threading.Thread(target=run,args=(n,lst[j::k])); t.start(); ths.append(t)
for t in ths: t.join()
print('done',flush=True)
