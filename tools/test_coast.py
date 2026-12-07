import sys, time, pickle, numpy as np
sys.path.insert(0, 'tools')
from PIL import Image, ImageDraw
import region as RG, roads as R, layout_coast as LC, terrain_base as tb
t = time.time()
Zr = np.load('out/north_base.npy')
isl = dict(key='north', name=RG.NAME, origin=(RG.X0, RG.Y0), sq=RG.SQ, seed=RG.SEED)
g = R.Grid(isl, Zr); g.open_edges = 'nwe'
L = LC.plan_coast(isl, g)
pickle.dump(L, open('out/layout_north.pkl', 'wb'))
print('roads', len(L['roads']), 'buildings', len(L['buildings']), 'lamps', len(L['lights']), 'spawns', len(L['spawns']), 'towns', L['town_count'], round(time.time() - t), 's')
step = 8
img = Image.fromarray(tb.hillshade(Zr, RG.SQ, step)); d = ImageDraw.Draw(img); H = img.height
def px(xy):
    p = (np.asarray(xy) - isl['origin']) / isl['sq'] / step
    return [(float(a), float(H - b)) for a, b in p]
col = {'main': (30, 30, 30), 'street': (100, 100, 100), 'dirt': (150, 100, 50)}
for r in L['roads']:
    pts = px(r['pts'])
    if r.get('closed'): pts = pts + pts[:1]
    d.line(pts, fill=col[r['kind']], width=2)
for b in L['buildings']:
    p = px([b['pos'][:2]])[0]; d.point(p, fill=(230, 60, 30))
for s in L['spawns']:
    p = px([s['pos'][:2]])[0]; d.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], outline=(255, 255, 0), width=2)
img.save('out/layout_north.png')
