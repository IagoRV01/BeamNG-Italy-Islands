import sys, numpy as np, time
from PIL import Image
sys.path.insert(0, 'tools')
import terrain_base as tb
from islands_cfg import ISLANDS
for isl in ISLANDS:
    t = time.time()
    Z = tb.build(isl)
    np.save('out/base_%s.npy' % isl['key'], Z)
    Image.fromarray(tb.hillshade(Z, isl['sq'])).save('out/base_%s.png' % isl['key'])
    print(isl['key'], Z.min(), Z.max(), 'land km2', (Z > 137.6).sum() * isl['sq'] ** 2 / 1e6, round(time.time() - t, 1), 's')
