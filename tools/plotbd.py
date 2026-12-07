import dae,json,numpy as np
from PIL import Image, ImageDraw
items=[json.loads(l) for l in open('../vanilla/levels/italy/main/MissionGroup/static_stuff/backdrops/items.level.json')]
W=40000; R=10 # m per px
img=Image.new('RGB',(W//R,W//R),(20,60,120)); d=ImageDraw.Draw(img)
def px(x,y): return ((x+W/2)/R,(W/2-y)/R)
z=np.load('../out/z.npy')
cache={}
allw=[]
for i,o in enumerate(items):
    shp=o['shapeName'].split('/')[-1]
    if shp not in cache:
        cache[shp]=dae.load('../vanilla/levels/italy/art/shapes/misc/'+shp)
    up,m,g,nodes=cache[shp]
    v,t=[(g[u][0],g[u][1],M) for n,u,M in nodes if n.endswith('a2000')][0][:2]
    M=[M for n,u,M in nodes if n.endswith('a2000')][0]
    w=(np.c_[v,np.ones(len(v))]@M.T)[:,:3]
    s=np.array(o.get('scale',[1,1,1])); w=w*s
    rm=np.array(o.get('rotationMatrix',[1,0,0,0,1,0,0,0,1])).reshape(3,3)
    w=w@rm  # row-major: try transpose variants later
    w=w+np.array(o['position'])
    allw.append((i,shp,w,t))
    for tri in t:
        p=w[tri]
        if p[:,2].max()>137.6:
            hz=p[:,2].mean()
            c=int(np.clip((hz-137)/600*255,0,255))
            d.polygon([px(*q[:2]) for q in p],fill=(60+c//2,90+c//2,40+c//3))
    cx,cy=px(*o['position'][:2]); d.text((cx,cy),str(i),fill=(255,0,0))
# main terrain
land=(z>137.6)
for yy in range(0,4096,16):
    for xx in range(0,4096,16):
        if land[yy,xx]:
            a=px(xx-2048,yy-2048); d.rectangle([a[0],a[1]-1.6,a[0]+1.6,a[1]],fill=(200,200,200))
img.save('../out/backdrops.png')
import pickle; pickle.dump([(i,s,w,t) for i,s,w,t in allw],open('../out/bd.pkl','wb'))
