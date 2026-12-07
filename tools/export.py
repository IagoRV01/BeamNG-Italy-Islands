"""Write the mod: terrain files, island SimGroups (level objects), forest additions, info.json/backdrop overrides."""
import json, os, re, numpy as np
from islands_cfg import ISLANDS, N, TER_Z0, TER_MAXH
import ter

VAN = 'vanilla/levels/italy/'
LV = 'levels/italy/'


def jl(o):
    return json.dumps(o, separators=(',', ':'))


def offset_line(P, closed, off):
    if closed:
        t = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    else:
        t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    nl = np.c_[-t[:, 1], t[:, 0]]
    return P + nl * off


def chunks(n, size, closed):
    """Index lists of overlapping pieces (share their end node)."""
    idx = list(range(n)) + ([0] if closed else [])
    out = []
    i = 0
    while i < len(idx) - 1:
        out.append(idx[i:i + size + 1])
        i += size
    return out


def decal(parent, material, P, z, width, **kw):
    nodes = [[round(float(p[0]), 3), round(float(p[1]), 3), round(float(h), 3), round(float(width), 3)] for p, h in zip(P, z)]
    # overObjects: keep the node heights and project onto whatever is below (the engine otherwise snaps
    # decal roads to the first TerrainBlock only, which puts island roads at z=0)
    o = {'class': 'DecalRoad', '__parent': parent, 'position': nodes[0][:3], 'material': material, 'nodes': nodes, 'overObjects': True}
    o.update(kw)
    return o


VIS = dict(decalBias=0.0015, improvedSpline=True)


def road_objects(r, parent, rng):
    P, z, W, kind, closed = r['pts'], r['z'], r['width'], r['kind'], r.get('closed', False)
    objs = []
    n = len(P)
    # AI graph for island roads goes through BeamNGWaypoints + map.json segments (see ai_graph): decal roads
    # outside the main TerrainBlock have no valid height when map.lua builds the navgraph.
    zl = z + 0.03

    def layer(material, off, width, size=60, prob=1.0, **kw):
        Q = offset_line(P, closed, off) if off else P
        for c in chunks(n, size, closed):
            if prob < 1 and rng.random() > prob:
                continue
            objs.append(decal(parent, material, Q[c], zl[c], width, **{**VIS, **kw}))

    def layer_masked(material, off, width, mask, **kw):
        Q = offset_line(P, closed, off) if off else P
        idx = list(range(n)) + ([0] if closed else [])
        run = []
        for j, i in enumerate(idx):
            if mask[i]:
                run.append(i)
            if (not mask[i] or j == len(idx) - 1) and len(run) >= 2:
                for k0 in range(0, len(run) - 1, 60):
                    c = run[k0:k0 + 61]
                    if len(c) >= 2:
                        objs.append(decal(parent, material, Q[c], zl[c], width, **{**VIS, **kw}))
            if not mask[i]:
                run = []

    if kind == 'main':
        layer('italy_asphalt_overlay_light', 0, W, renderPriority=20, textureLength=112, startEndFade=[10, 10])
        layer('italy_road_cracks', 0, 4.0, size=12, prob=0.35, renderPriority=26, textureLength=16, startEndFade=[20, 10], distanceFade=[80, 40])
        tm = r.get('town_mask', np.zeros(n, bool))
        for s in (1, -1):
            layer('italy_road_markings_line_thin', s * (W / 2 - 0.35), 0.15, renderPriority=23, textureLength=4, distanceFade=[80, 40], startEndFade=[0.1, 0.1])
            layer_masked('italy_road_edge_damage_wide_grassy', s * (W / 2 + 0.7), 2.0, ~tm, textureLength=8, distanceFade=[90, 30], startEndFade=[1, 1])
            layer_masked('italy_road_edge_concrete', s * (W / 2 + 0.2), 0.4, tm, renderPriority=22, textureLength=4, distanceFade=[80, 40])
            layer_masked('italy_concrete_sidewalk_decalroad', s * (W / 2 + 1.25), 2.0, tm, renderPriority=52, textureLength=8, distanceFade=[80, 40])
        layer('italy_road_markings_center_line_broken_white', 0, 0.15, textureLength=6, distanceFade=[80, 40])
    elif kind == 'street':
        layer('m_road_variation_01', 0, W - 0.6, renderPriority=25, textureLength=112, startEndFade=[10, 10], distanceFade=[80, 40])
        for s in (1, -1):
            layer('italy_road_edge_concrete', s * (W / 2 + 0.2), 0.4, renderPriority=22, textureLength=4, distanceFade=[80, 40])
            layer('italy_concrete_sidewalk_decalroad', s * (W / 2 + 1.25), 2.0, renderPriority=52, textureLength=8, distanceFade=[80, 40])
    else:
        layer('m_dirt_variation_01', 0, W + 3.0, renderPriority=5, textureLength=128, startEndFade=[10, 10], distanceFade=[80, 40])
        layer('italy_road_dirt_ruts', 0, W, renderPriority=15, textureLength=64, startEndFade=[5, 5], distanceFade=[150, 75])
        for s in (1, -1):
            layer('dirt_road_edge_grassy_d', s * (W / 2 + 0.6), 2.0, textureLength=8, distanceFade=[90, 30], startEndFade=[0.2, 0.2])
    return objs


def rdp_keep(P, force, tol):
    """Douglas-Peucker on a polyline (any dims); returns a keep mask that includes the forced points."""
    keep = force.copy()
    anchors = list(np.nonzero(keep)[0])
    stack = [(anchors[i], anchors[i + 1]) for i in range(len(anchors) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        A, B = P[a], P[b]
        d = B - A
        L2 = float(d @ d) + 1e-9
        Q = P[a + 1:b]
        t = np.clip(((Q - A) @ d) / L2, 0, 1)
        dist = np.linalg.norm(Q - (A + t[:, None] * d), axis=1)
        j = int(np.argmax(dist))
        if dist[j] > tol or (b - a) > 40:       # also cap spacing (~400 m) between waypoints
            m = a + 1 + j if dist[j] > tol else (a + b) // 2
            keep[m] = True
            stack.append((a, m)); stack.append((m, b))
    return keep


def ai_graph(isl, L, grp):
    """BeamNGWaypoint objects + map.json segments for every island road; junctions share waypoints."""
    wps = {}            # key (rounded xy) -> name
    objs, segs = [], {}
    def wp(p, z, W):
        key = (round(float(p[0]) * 2), round(float(p[1]) * 2))
        if key in wps:
            return wps[key]
        name = 'isl_%s_wp%d' % (isl['key'], len(wps))
        wps[key] = name
        objs.append({'name': name, 'class': 'BeamNGWaypoint', '__parent': grp,
                     'position': [round(float(p[0]), 3), round(float(p[1]), 3), round(float(z) + 0.1, 3)],
                     'scale': [W / 2, W / 2, W / 2]})
        return name
    # junction points: road ends and nodes shared by several roads must always keep a waypoint
    cnt = {}
    for r in L['roads']:
        for p in r['pts']:
            key = (round(float(p[0]) * 2), round(float(p[1]) * 2))
            cnt[key] = cnt.get(key, 0) + 1
    for k, r in enumerate(L['roads']):
        P, z, W = r['pts'], r['z'], r['width']
        n = len(P)
        force = np.array([cnt[(round(float(p[0]) * 2), round(float(p[1]) * 2))] > 1 for p in P])
        force[0] = force[-1] = True
        keep = rdp_keep(np.c_[P, z * 2.0], force, 1.6)
        if r.get('closed'):
            sel = list(np.nonzero(keep)[0]) + [0]
        else:
            sel = list(np.nonzero(keep)[0])
        for ci in range(0, len(sel) - 1, 30):
            c = sel[ci:ci + 31]
            names = [wp(P[i], z[i], W) for i in c]
            seg = {'nodes': names, 'drivability': r['drivability']}
            if r['kind'] == 'street':
                seg['speedLimit'] = 13.9
            segs['isl_%s_r%d_%d' % (isl['key'], k, ci // 30)] = seg
    return objs, segs


def island_objects(isl, L, rng, blocks):
    grp = 'islands_' + isl['key']
    objs = []
    for b in blocks:
        objs.append({'name': 'terrain_' + b['name'], 'class': 'TerrainBlock', '__parent': grp,
                     'position': [b['origin'][0], b['origin'][1], TER_Z0], 'baseTexSize': 1024,
                     'materialTextureSet': 'italyTerrainMaterialTextureSet', 'maxHeight': b['maxh'],
                     'squareSize': b['sq'], 'terrainFile': '/' + LV + 'islands/%s.ter' % b['name']})
    for s in L['spawns']:
        objs.append({'name': s['name'], 'class': 'SpawnSphere', '__parent': grp, 'position': s['pos'],
                     'dataBlock': 'SpawnSphereMarker', 'radius': 1, 'rotationMatrix': s['rot'], 'spawnClass': 'player',
                     'spawnDatablock': 'DefaultPlayerData', 'sphereWeight': '1'})
    for r in L['roads']:
        objs += road_objects(r, grp, rng)
    wobjs, segs = ai_graph(isl, L, grp)
    objs += wobjs
    objs += L.get('extra_objects', [])
    L['_segments'] = segs
    for b in L['buildings']:
        objs.append({'class': 'TSStatic', '__parent': grp, 'position': [round(v, 4) for v in b['pos']], 'annotation': 'BUILDINGS',
                     'isRenderEnabled': False, 'rotationMatrix': b['rot'], 'shapeName': b['shape']})
    for k, l in enumerate(L['lights']):
        name = 'isl_%s_lamp%d' % (isl['key'], k)
        rot = l['rot']
        Y = np.array(rot[3:5])
        p = np.array(l['pos'])
        sp = [float(p[0] + Y[0] * 0.83), float(p[1] + Y[1] * 0.83), float(p[2] + 6.96)]
        objs.append({'class': 'TSStatic', '__parent': grp, 'position': l['pos'], 'child': name, 'decalType': 'None',
                     'instanceColor': [0, 0, 0, 1], 'isRenderEnabled': False, 'nightEmissive': '1',
                     'nightEmissiveColor': '255 115 32', 'rotationMatrix': rot,
                     'shapeName': '/assets/meshes/props/urban/lighting/s_streetlamp_sidewalk_01.dae',
                     'useInstanceRenderData': True})
        objs.append({'name': name, 'class': 'SpotLight', '__parent': grp, 'position': sp, 'brightness': 0.17,
                     'castShadows': False, 'color': [1, 0.615, 0.344, 1], 'colorTemperatureDegradation': '0.000000',
                     'colorTemperatureFilamentId': 'blackbody', 'colorTemperatureKelvin': '3845', 'intensity': 850,
                     'isEnabled': False, 'nightLight': '1', 'outerAngle': 130, 'range': 20,
                     'rotationMatrix': [1, 0, 0, 0, 0, -1, 0, 1, 0], 'useColorTemperature': 'true'})
    return objs


def lenient_json(path):
    s = open(path, encoding='utf-8').read()
    s = re.sub(r'(\}|\]|"|\d|true|false)(\s*\n\s*)(")', r'\1,\2\3', s)   # BeamNG json allows missing commas
    s = re.sub(r',(\s*[}\]])', r'\1', s)
    return json.loads(s)


def write_mod(root, results, previews):
    """results: list of (isl, L, Zu16, lm, forest_items)"""
    os.makedirs(root + LV + 'islands', exist_ok=True)
    os.makedirs(root + LV + 'main/MissionGroup/static_stuff/backdrops', exist_ok=True)
    rng = np.random.default_rng(5)
    # MissionGroup: vanilla + our groups
    mg = open(VAN + 'main/MissionGroup/items.level.json').read().rstrip('\n').split('\n')
    for isl, *_ in results:
        mg.append(jl({'name': 'islands_' + isl['key'], 'class': 'SimGroup', '__parent': 'MissionGroup'}))
    open(root + LV + 'main/MissionGroup/items.level.json', 'w').write('\n'.join(mg) + '\n')
    # backdrops: drop the meshes that are now real terrain
    bd = open(VAN + 'main/MissionGroup/static_stuff/backdrops/items.level.json').read().rstrip('\n').split('\n')
    gone = {isl['backdrop'] for isl, *_ in results if isl.get('backdrop') is not None}
    open(root + LV + 'main/MissionGroup/static_stuff/backdrops/items.level.json', 'w').write(
        '\n'.join(l for i, l in enumerate(bd) if i not in gone) + '\n')
    forest_add = {}
    info = lenient_json(VAN + 'info.json')
    for isl, L, blocks, fitems in results:
        for b in blocks:
            ter.save(root + LV + 'islands/%s.ter' % b['name'], b['Zu'], b['lm'])
        d = root + LV + 'main/MissionGroup/islands_%s/' % isl['key']
        os.makedirs(d, exist_ok=True)
        objs = island_objects(isl, L, rng, blocks)
        open(d + 'items.level.json', 'w').write('\n'.join(jl(o) for o in objs) + '\n')
        for t, line in fitems:
            forest_add.setdefault(t, []).append(line)
        for s in L['spawns']:
            label = isl.get('labels', {'town1': 'Porto', 'town2': 'Borgo', 'town3': 'Marina', 'village': 'Paese alto'}).get(s['tag'], s['tag'])
            e = {'translationId': '%s - %s' % (isl['name'], label), 'objectname': s['name']}
            if s['name'] in previews:
                e['preview'] = previews[s['name']]
            info['spawnPoints'].append(e)
    # forest: vanilla file + our items
    os.makedirs(root + LV + 'forest', exist_ok=True)
    for t, lines in forest_add.items():
        src = VAN + 'forest/%s.forest4.json' % t
        base = open(src).read().rstrip('\n') + '\n' if os.path.exists(src) else ''
        open(root + LV + 'forest/%s.forest4.json' % t, 'w').write(base + '\n'.join(lines) + '\n')
    json.dump(info, open(root + LV + 'info.json', 'w'), indent=2)
    import collision
    os.makedirs(root + collision.REL, exist_ok=True)
    json.dump(collision.materials_json(), open(root + collision.REL + 'main.materials.json', 'w'), indent=1)
    # map.json: vanilla manual segments + island segments
    mj = lenient_json(VAN + 'map.json')
    for isl, L, *_ in results:
        mj['segments'].update(L['_segments'])
    json.dump(mj, open(root + LV + 'map.json', 'w'), indent=1)


def forest_line(t, x, y, z, rot9, scale):
    return jl({'ctxid': 0, 'pos': [round(x, 3), round(y, 3), round(z, 3)], 'rotationMatrix': [round(float(v), 6) for v in rot9],
               'scale': round(float(scale), 4), 'type': t})
