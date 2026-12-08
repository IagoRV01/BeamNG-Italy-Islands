"""Build the Italy islands mod.  python tools/build.py [island keys...]  -> mod/ folder + out/italy_islands.zip"""
import sys, os, time, json, shutil, pickle, zipfile, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from PIL import Image
import terrain_base as tb, layout, carve, vegetation as veg, export
from islands_cfg import ISLANDS

ROOT = 'mod/'
keys = [a for a in sys.argv[1:] if not a.startswith('-')] or [i['key'] for i in ISLANDS]
if os.path.exists(ROOT):
    shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
results = []
for isl in ISLANDS:
    if isl['key'] not in keys:
        continue
    t0 = time.time()
    rng = np.random.default_rng(isl['seed'] + 7)
    Z0 = tb.build(isl)
    g, L = layout.plan_island(isl, Z0)
    Z, lm, info = carve.apply(isl, g, Z0, L, rng)
    g.Z = Z
    # re-seat everything on the final surface
    for b in L['buildings']:
        pass
    for l in L['lights']:
        l['pos'][2] = float(g.height(np.array([l['pos'][:2]]))[0])
    fitems = []
    for t, x, y, z, yaw, s in veg.trees(isl, g, Z, info, np.zeros_like(info['core']), rng):
        c, sn = np.cos(yaw), np.sin(yaw)
        fitems.append((t, export.forest_line(t, x, y, z, [c, sn, 0, -sn, c, 0, 0, 0, 1], s)))
    for t, a, rot in veg.guardrails(g, L['roads'], Z0, Z):
        fitems.append((t, export.forest_line(t, *map(float, a), rot, 1.0)))
    tiles = tb.tiles_of(isl, Z, lm)
    blocks = [dict(name=b['name'], origin=b['origin'], sq=b['sq'], maxh=500.0, Zu=carve.to_u16(b['z']), lm=b['lm'])
              for b in tiles]
    import collision
    L['extra_objects'] = []
    for b in tiles:
        obj, ntri = collision.build_tile(ROOT, b['name'], b['origin'], b['sq'], collision.pad2049(b['z']),
                                         collision.pad2049(np.where(b['lm'] == 255, 3, b['lm']).astype(np.uint8)), 'islands_' + isl['key'])
        L['extra_objects'].append(obj)
        print('  collision %s: %d triangles' % (b['name'], ntri), flush=True)
    print('  %s: %d terrain tiles' % (isl['key'], len(blocks)), flush=True)
    results.append((isl, L, blocks, fitems))
    Image.fromarray(tb.hillshade(Z, isl['sq'], 2)).save('out/final_%s.png' % isl['key'])
    np.save('out/final_%s.npy' % isl['key'], Z)
    pickle.dump(L, open('out/layout_%s.pkl' % isl['key'], 'wb'))
    print('%s: roads %d, buildings %d, lamps %d, forest %d, spawns %d (%.0fs)' % (
        isl['key'], len(L['roads']), len(L['buildings']), len(L['lights']), len(fitems), len(L['spawns']), time.time() - t0), flush=True)

if 'north' in keys:
    import build_north
    results.append(build_north.build())
    keys = keys

# merge all area terrains into two big blocks (each extra TerrainBlock costs ~270 MB VRAM regardless of size)
if '--split' not in sys.argv and results:
    import world
    sources = [b for _, _, blocks, _ in results for b in blocks]
    merged = world.compose(sources, world.BLOCKS4)
    for r in results:
        r[2].clear()
    results[-1][2].extend(merged)

previews = {}
pv = 'previews/'
if os.path.isdir(pv):
    for f in os.listdir(pv):
        if f.endswith('.jpg'):
            previews[f[:-4]] = f
export.write_mod(ROOT, results, previews)
if os.path.isdir(pv):
    for f in os.listdir(pv):
        shutil.copy(pv + f, ROOT + 'levels/italy/' + f)
for extra in ('modinfo',):
    pass
z = 'out/italy_islands.zip'
if os.path.exists(z):
    os.remove(z)
with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for r, d, fs in os.walk(ROOT):
        for f in fs:
            p = os.path.join(r, f)
            zf.write(p, os.path.relpath(p, ROOT).replace(os.sep, '/'))
print('zip', os.path.getsize(z) // 1e6, 'MB')
