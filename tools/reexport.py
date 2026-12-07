"""Rewrite island items.level.json + map.json from saved layouts (terrain/forest/info untouched), then re-zip."""
import sys, os, pickle, json, zipfile, numpy as np
sys.path.insert(0, 'tools')
import export
from islands_cfg import ISLANDS
import region as RG, build_north as BN
LV = 'mod/levels/italy/'
rng = np.random.default_rng(5)
mj = export.lenient_json(export.VAN + 'map.json')
areas = [(i, [dict(name=i['key'], origin=i['origin'], sq=i['sq'], maxh=500.0)]) for i in ISLANDS]
labels = {'town%d' % (i + 1): n for i, n in enumerate(BN.TOWNS)}
north = dict(key='north', name=RG.NAME, origin=(RG.X0, RG.Y0), sq=RG.SQ, seed=RG.SEED, backdrop=None, labels=labels)
areas.append((north, [dict(name='north%d' % k, origin=RG.block_origin(k), sq=RG.SQ, maxh=RG.MAXH) for k in range(RG.NBLK)]))
for isl, blocks in areas:
    L = pickle.load(open('out/layout_%s.pkl' % isl['key'], 'rb'))
    objs = export.island_objects(isl, L, rng, blocks)
    open(LV + 'main/MissionGroup/islands_%s/items.level.json' % isl['key'], 'w').write('\n'.join(export.jl(o) for o in objs) + '\n')
    mj['segments'].update(L['_segments'])
    print(isl['key'], sum(1 for o in objs if o['class'] == 'BeamNGWaypoint'), 'waypoints')
json.dump(mj, open(LV + 'map.json', 'w'), indent=1)
z = 'out/italy_islands.zip'
os.remove(z)
with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for r, d, fs in os.walk('mod/'):
        for f in fs:
            p = os.path.join(r, f)
            zf.write(p, os.path.relpath(p, 'mod/').replace(os.sep, '/'))
print('zip', os.path.getsize(z) // 1e6, 'MB')
