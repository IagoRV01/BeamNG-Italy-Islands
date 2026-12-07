import json,glob,os,collections,numpy as np
import sys; sys.path.insert(0,'../../../tools'); import ter
objs=[]
for f in glob.glob('main/**/items.level.json',recursive=True):
    for l in open(f):
        o=json.loads(l)
        if o['class']=='DecalRoad': objs.append(o)
ai=[o for o in objs if o.get('material')=='road_invisible']
segs=[]
for o in ai:
    n=np.array(o['nodes'])
    for i in range(len(n)-1): segs.append((n[i,:2],n[i+1,:2],n[i,3],n[i+1,3]))
A=np.array([s[0] for s in segs]);B=np.array([s[1] for s in segs]);WA=np.array([s[2] for s in segs])
def off(p):
    d=B-A; t=np.clip(((p-A)*d).sum(1)/((d*d).sum(1)+1e-9),0,1); q=A+d*t[:,None]; dist=np.hypot(*(p-q).T)
    i=dist.argmin(); return dist[i],WA[i]
print('AI widths', collections.Counter(np.round(WA).astype(int)).most_common(10))
stats=collections.defaultdict(list)
for o in objs:
    m=o.get('material')
    if m=='road_invisible': continue
    n=np.array(o['nodes'])
    for p in n[::max(1,len(n)//4)]:
        d,w=off(p[:2]); 
        if d<12: stats[m].append((round(d,1),p[3],o.get('textureLength'),w))
for m,v in sorted(stats.items(),key=lambda x:-len(x[1]))[:22]:
    v=np.array(v,dtype=float)
    print(m,len(v),'offset pct',np.percentile(v[:,0],[10,50,90]).round(1),'width',np.percentile(v[:,1],[10,50,90]).round(2),'texlen',np.median(v[:,2][~np.isnan(v[:,2])]) if (~np.isnan(v[:,2])).any() else None,'aiW',np.median(v[:,3]))
_,_,h,lm,_=ter.load('theTerrain.ter')
cnt=collections.Counter()
for a,b,wa,wb in segs[::3]:
    p=((a+b)/2+2048).astype(int); cnt[ter.MATS[lm[p[1],p[0]]]]+=1
print('layer under AI roads',cnt.most_common())
print('layer overall',[(ter.MATS[i],round(float((lm==i).mean()),3)) for i in range(15)])
