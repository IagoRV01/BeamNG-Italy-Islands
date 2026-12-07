import sys, pickle, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, 'tools')
import terrain_base as tb
from islands_cfg import ISLANDS
ims = []
for isl in ISLANDS:
    Z = np.load('out/final_%s.npy' % isl['key']); L = pickle.load(open('out/layout_%s.pkl' % isl['key'], 'rb'))
    step = 4
    img = Image.fromarray(tb.hillshade(Z, isl['sq'], step)); d = ImageDraw.Draw(img); H = img.height
    def px(xy):
        p = (np.asarray(xy) - isl['origin']) / isl['sq'] / step
        return [(float(a), float(H - b)) for a, b in p]
    col = {'main': (40, 40, 40), 'street': (110, 110, 110), 'dirt': (150, 100, 50)}
    for r in L['roads']:
        pts = px(r['pts'])
        if r.get('closed'): pts = pts + pts[:1]
        d.line(pts, fill=col[r['kind']], width=2)
    for b in L['buildings']:
        p = px([b['pos'][:2]])[0]; d.rectangle([p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1], fill=(220, 70, 40))
    for s in L['spawns']:
        p = px([s['pos'][:2]])[0]; d.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], outline=(255, 255, 0), width=2)
    ims.append(img)
W = sum(i.width for i in ims); c = Image.new('RGB', (W, ims[0].height)); x = 0
for i in ims: c.paste(i, (x, 0)); x += i.width
c.crop((0, 200, W, 850)).save('out/layouts_all.png')
