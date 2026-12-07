import sys,json,glob,collections,numpy as np
sys.path.insert(0,'tools'); import ter
_,_,h,lm,_=ter.load('vanilla/levels/italy/theTerrain.ter')
z=100+h.astype(np.float32)/65535*500
gy,gx=np.gradient(z); slope=np.degrees(np.arctan(np.hypot(gx,gy)))
land=z>138.5
for i,m in enumerate(ter.MATS):
    s=(lm==i)&land
    if s.sum()==0: continue
    print('%-24s %6.3f slope p10/50/90 %s  height-138 p10/50/90 %s'%(m,s.mean()/land.mean(),np.percentile(slope[s],[10,50,90]).round(1),np.percentile(z[s]-137.6,[10,50,90]).round(1)))
# beach sand near water
near=(z>137.6)&(z<140)
print('layer at 0-2.4m above sea',collections.Counter(ter.MATS[a] if a<15 else a for a in lm[near][::50]).most_common(6))
# forest
cnt=collections.Counter(); 
import os
for f in glob.glob('vanilla/levels/italy/forest/*.forest4.json'):
    n=sum(1 for _ in open(f)); cnt[os.path.basename(f).replace('.forest4.json','')]=n
tot=sum(cnt.values()); area=land.sum()/1e6
print('forest items',tot,'per km2',tot/area)
print(cnt.most_common(45))
