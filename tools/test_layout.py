import sys, numpy as np, time, pickle
from PIL import Image, ImageDraw
sys.path.insert(0, 'tools')
import terrain_base as tb, layout
from islands_cfg import ISLANDS
keys = sys.argv[1:] or [i['key'] for i in ISLANDS]
for isl in ISLANDS:
    if isl['key'] not in keys: continue
    t = time.time()
    Z = tb.build(isl)
    np.save('out/base_%s.npy' % isl['key'], Z)
    g, L = layout.plan_island(isl, Z)
    pickle.dump(L, open('out/layout_%s.pkl' % isl['key'], 'wb'))
    step = 2
    img = Image.fromarray(tb.hillshade(Z, isl['sq'], step))
    d = ImageDraw.Draw(img)
    H = img.height
    def px(xy):
        p = (np.asarray(xy) - isl['origin']) / isl['sq'] / step
        return [(float(a), float(H - b)) for a, b in p]
    col = {'main': (60, 60, 60), 'street': (120, 120, 120), 'dirt': (150, 110, 60)}
    for r in L['roads']:
        pts = px(r['pts'])
        if r.get('closed'): pts = pts + pts[:1]
        d.line(pts, fill=col[r['kind']], width=max(2, int(r['width'] / isl['sq'] / step)))
    for b in L['buildings']:
        p = px([b['pos'][:2]])[0]; d.rectangle([p[0] - 2, p[1] - 2, p[0] + 2, p[1] + 2], fill=(200, 80, 50))
    for s in L['spawns']:
        p = px([s['pos'][:2]])[0]; d.ellipse([p[0] - 8, p[1] - 8, p[0] + 8, p[1] + 8], outline=(255, 255, 0), width=3)
    for l in L['lights']:
        p = px([l['pos'][:2]])[0]; d.point(p, fill=(255, 255, 150))
    img.save('out/layout_%s.png' % isl['key'])
    print(isl['key'], 'roads', len(L['roads']), [ (r['name'], len(r['pts'])) for r in L['roads']][:30], 'buildings', len(L['buildings']), 'lights', len(L['lights']), 'spawns', len(L['spawns']), round(time.time() - t), 's')
