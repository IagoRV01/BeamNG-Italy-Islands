"""North coast: 5 seam-sharing TerrainBlocks built from the mainland backdrops, coastal highway, towns, villages."""
import time, pickle, types, numpy as np
from PIL import Image
import region as RG, roads as R, layout_coast as LC, carve, vegetation as veg, export, terrain_base as tb
from region import N

PAD = 100
TOWNS = ['Porto Alto', 'San Vito', 'Belmare', 'Capo Rosso', 'Marina Grande', 'Torre Vecchia', 'Santa Lucia',
         'Rocca Bianca', 'Portovento', 'Lido Azzurro']
VILLAGES = ['Monteverde', 'Valdorso', 'Pietrafonda', 'Castel Ombra']


def build():
    t0 = time.time()
    co = RG.coarse_heights()
    windows = []
    Zr = np.zeros((RG.NY, RG.NX), np.float32)
    for k in range(RG.NBLK):
        x0, y0 = RG.block_origin(k)
        Zw = RG.finish_block(RG.base_block(x0 - PAD * RG.SQ, y0 - PAD * RG.SQ, N + 2 * PAD, N + 2 * PAD, co), y0)
        windows.append(Zw)
        Zr[:, k * (N - 1):k * (N - 1) + N] = Zw[PAD:PAD + N, PAD:PAD + N]
    print('north: base %.0fs' % (time.time() - t0), flush=True)
    labels = {'town%d' % (i + 1): n for i, n in enumerate(TOWNS)}
    labels.update({'village%d' % (i + 1): n for i, n in enumerate(VILLAGES)})
    isl = dict(key='north', name=RG.NAME, origin=(RG.X0, RG.Y0), sq=RG.SQ, seed=RG.SEED, backdrop=None, labels=labels)
    g = R.Grid(isl, Zr)
    g.open_edges = 'nwe'
    L = LC.plan_coast(isl, g)
    print('north: layout %.0fs, roads %d, buildings %d' % (time.time() - t0, len(L['roads']), len(L['buildings'])), flush=True)
    rng = np.random.default_rng(RG.SEED + 7)
    Zf = Zr.copy()
    blocks, fitems, lm_raw = [], [], []
    for k in range(RG.NBLK):
        x0, y0 = RG.block_origin(k)
        Zw = windows[k]
        gw = types.SimpleNamespace(x0=x0 - PAD * RG.SQ, y0=y0 - PAD * RG.SQ, sq=RG.SQ, Z=Zw)
        Z, lm, info = carve.apply(isl, gw, Zw, L, rng, noise=RG.noise_fn(RG.SEED))
        Zc = Z[PAD:PAD + N, PAD:PAD + N].copy()
        lmc = lm[PAD:PAD + N, PAD:PAD + N].copy()
        lm_raw.append(lmc.copy())
        # the TerrainBlock wraps its last column/row onto the first: make those cells holes
        lmc[:, -1] = 255
        lmc[-1, :] = 255
        Zf[:, k * (N - 1):k * (N - 1) + N] = Zc
        keep = lambda iy, ix: (iy >= PAD) & (iy < PAD + N - 1) & (ix >= PAD) & (ix < PAD + N - 1)
        for t, x, y, z, yaw, s in veg.trees(isl, gw, Z, info, np.zeros_like(info['core']), rng, dens=0.35, keep=keep):
            c, sn = np.cos(yaw), np.sin(yaw)
            fitems.append((t, export.forest_line(t, x, y, z, [c, sn, 0, -sn, c, 0, 0, 0, 1], s)))
        blocks.append(dict(name='north%d' % k, origin=(x0, y0), sq=RG.SQ, maxh=RG.MAXH, Zu=carve.to_u16(Zc, RG.MAXH), lm=lmc))
        print('north: block %d carved %.0fs' % (k, time.time() - t0), flush=True)
        del info, Z, lm
    g.Z = Zf
    for l in L['lights']:
        l['pos'][2] = float(g.height(np.array([l['pos'][:2]]))[0])
    for t, a, rot in veg.guardrails(g, L['roads'], Zr, Zf):
        fitems.append((t, export.forest_line(t, *map(float, a), rot, 1.0)))
    import collision
    L['extra_objects'] = []
    root = 'mod/'
    for k in range(RG.NBLK):
        c0 = k * (N - 1)
        Zk = Zf[:, c0:c0 + N]
        nxt = Zf[:, c0 + N] if c0 + N < Zf.shape[1] else None
        lmk = lm_raw[k]
        lnx = lm_raw[k + 1][:, 1] if k + 1 < RG.NBLK else None
        obj, ntri = collision.build_tile(root, 'north%d' % k, RG.block_origin(k), RG.SQ, collision.pad2049(Zk, nxt),
                                         collision.pad2049(lmk, lnx), 'islands_north', err=0.35)
        L['extra_objects'].append(obj)
        print('north: collision %d: %d triangles' % (k, ntri), flush=True)
    np.save('out/final_north.npy', Zf)
    pickle.dump(L, open('out/layout_north.pkl', 'wb'))
    Image.fromarray(tb.hillshade(Zf, RG.SQ, 8)).save('out/final_north.png')
    print('north: roads %d, buildings %d, lamps %d, forest %d, spawns %d (%.0fs)' % (
        len(L['roads']), len(L['buildings']), len(L['lights']), len(fitems), len(L['spawns']), time.time() - t0), flush=True)
    return (isl, L, blocks, fitems)
