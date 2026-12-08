"""Synthetic mods with K flat terrains of size S (far out at sea) to measure per-terrain VRAM/RAM cost.
python tools/terrain_cost_test.py SIZE COUNT -> target/tcost_SIZE_COUNT.zip"""
import sys, os, json, zipfile, numpy as np
sys.path.insert(0, 'tools'); import ter
S, K = int(sys.argv[1]), int(sys.argv[2])
sq = 6144.0 / S
z = np.full((S, S), 150.0); z[:4, :] = z[-4:, :] = z[:, :4] = z[:, -4:] = 120
h = np.round((z - 100) / 500 * 65535).astype(np.uint16)
rng = np.random.default_rng(1)
lm = rng.integers(1, 14, (S, S)).astype(np.uint8)
out = 'target/tcost_%d_%d.zip' % (S, K)
mg = open('vanilla/levels/italy/main/MissionGroup/items.level.json').read().rstrip('\n') + '\n' + json.dumps({"name": "zz_tc", "class": "SimGroup", "__parent": "MissionGroup"}) + '\n'
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zf:
    zf.writestr('levels/italy/main/MissionGroup/items.level.json', mg)
    objs = []
    for k in range(K):
        nm = 'tc%d' % k
        p = 'debug/%s_%d.ter' % (nm, S)
        ter.save(p, h, lm)
        zf.write(p, 'levels/italy/islands/%s.ter' % nm)
        objs.append(json.dumps({"name": nm, "class": "TerrainBlock", "__parent": "zz_tc", "position": [-30000 + k * 6500, -30000, 100],
                                "baseTexSize": 1024, "materialTextureSet": "italyTerrainMaterialTextureSet", "maxHeight": 500,
                                "squareSize": sq, "terrainFile": "/levels/italy/islands/%s.ter" % nm}))
    zf.writestr('levels/italy/main/MissionGroup/zz_tc/items.level.json', '\n'.join(objs) + '\n')
print(out)
