import sys, time, numpy as np
sys.path.insert(0, 'tools')
from PIL import Image
import region as RG, terrain_base as tb
from islands_cfg import N
t = time.time()
co = RG.coarse_heights()
print('coarse', round(time.time() - t), 's')
PAD = 200
Zr = np.zeros((RG.NY, RG.NX), np.float32)
for k in range(RG.NBLK):
    x0, y0 = RG.block_origin(k)
    Zw = RG.base_block(x0 - PAD * RG.SQ, y0 - PAD * RG.SQ, N + 2 * PAD, N + 2 * PAD, co)
    Zw = RG.finish_block(Zw, y0)
    c0 = k * (N - 1)
    Zr[:, c0:c0 + N] = Zw[PAD:PAD + N, PAD:PAD + N]
    print('block', k, round(time.time() - t), 's', Zw.min(), Zw.max())
np.save('out/north_base.npy', Zr)
Image.fromarray(tb.hillshade(Zr, RG.SQ, 8)).save('out/north_base.png')
