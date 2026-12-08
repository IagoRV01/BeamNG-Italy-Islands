"""Re-cut every extra terrain into few TerrainBlocks.

Measured in game (debug/vram_results.txt, 2026-12-08): each extra TerrainBlock costs ~270 MB of VRAM and ~300 MB of
RAM whatever its size (4 blocks of 512, 1024 or 2048 samples cost the same). Blocks bigger than 4096 must NOT be
used: two 8192 blocks made the game ask D3D12 for a 216 MB buffer and crash.

Default layout BLOCKS4: east + south-east island share one 4096 block, the south-west island has one 2048 block, the
north coast has two 4096 blocks sharing a seam column. Area terrains are resampled into these blocks; cells over the
vanilla terrain, land no area covers (backdrop meshes continue there) and the wrap-around last row/column are holes.
"""
import numpy as np
from scipy import ndimage as ndi

MAXH = 800.0
MAIN = (-2048.0, -2048.0, 2048.0, 2048.0)   # vanilla terrain footprint (x0, y0, x1, y1)
FLOOR = 103.0                               # open-sea floor where no area terrain exists

BLOCKS4 = [
    dict(name='isl_east_se', origin=(2060.0, -5400.0), n=4096, sq=2.0),
    dict(name='isl_sw', origin=(-7864.0, -6062.0), n=2048, sq=2.5),
    dict(name='north_w', origin=(-17600.0, 3300.0), n=4096, sq=3.75),
    dict(name='north_e', origin=(-17600.0 + 4095 * 3.75, 3300.0), n=4096, sq=3.75),
]


def compose(sources, specs=BLOCKS4, tile_rows=512):
    """sources: list of dict(origin, sq, maxh, Zu (uint16 NxN), lm (uint8 NxN)). Returns block dicts for export."""
    out = []
    for spec in specs:
        bx, by = spec['origin']
        BN, BSQ = spec['n'], spec['sq']
        Z = np.full((BN, BN), FLOOR, np.float32)
        L = np.full((BN, BN), 6, np.uint8)            # BeachSand on the open sea floor
        covered = np.zeros((BN, BN), bool)
        for s in sources:
            n = s['Zu'].shape[0]
            sx0, sy0 = s['origin']
            ext = (n - 1) * s['sq']
            c0 = int(np.ceil((sx0 - bx) / BSQ)); c1 = int(np.floor((sx0 + ext - 1e-6 - bx) / BSQ))
            r0 = int(np.ceil((sy0 - by) / BSQ)); r1 = int(np.floor((sy0 + ext - 1e-6 - by) / BSQ))
            c0, r0 = max(c0, 0), max(r0, 0); c1, r1 = min(c1, BN - 1), min(r1, BN - 1)
            if c0 > c1 or r0 > r1:
                continue
            zs = 100.0 + s['Zu'].astype(np.float32) / 65535.0 * s['maxh']
            hole = s['lm'] == 255
            xs = (bx + np.arange(c0, c1 + 1) * BSQ - sx0) / s['sq']
            for ra in range(r0, r1 + 1, tile_rows):
                rb = min(ra + tile_rows, r1 + 1)
                ys = (by + np.arange(ra, rb) * BSQ - sy0) / s['sq']
                YY, XX = np.meshgrid(ys, xs, indexing='ij')
                z = ndi.map_coordinates(zs, [YY, XX], order=1, mode='nearest')
                yi = np.clip(np.round(YY).astype(int), 0, n - 1); xi = np.clip(np.round(XX).astype(int), 0, n - 1)
                lay = s['lm'][yi, xi]
                take = ~hole[yi, xi]
                Z[ra:rb, c0:c1 + 1] = np.where(take, z, Z[ra:rb, c0:c1 + 1])
                L[ra:rb, c0:c1 + 1] = np.where(take, lay, L[ra:rb, c0:c1 + 1])
                covered[ra:rb, c0:c1 + 1] |= take
        xs = bx + np.arange(BN) * BSQ; ys = by + np.arange(BN) * BSQ
        inmain = ((xs[None, :] >= MAIN[0] - BSQ) & (xs[None, :] <= MAIN[2]) &
                  (ys[:, None] >= MAIN[1] - BSQ) & (ys[:, None] <= MAIN[3]))
        L[inmain] = 255
        L[~covered & (ys[:, None] > 3300)] = 255
        L[:, -1] = 255
        L[-1, :] = 255
        Z = np.where(covered, Z, FLOOR)
        Zu = np.clip(np.round((Z - 100.0) / MAXH * 65535), 0, 65535).astype(np.uint16)
        out.append(dict(name=spec['name'], origin=(bx, by), sq=BSQ, maxh=MAXH, Zu=Zu, lm=L))
        print('block %s: %d @ %.2f m, covered %.1f%%, holes %.1f%%' % (spec['name'], BN, BSQ, covered.mean() * 100,
                                                                       (L == 255).mean() * 100), flush=True)
    return out
