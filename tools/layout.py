"""Island layout: roads, towns (streets + buildings), props, spawn points. Pure data, no terrain edits."""
import json, numpy as np
from scipy import ndimage as ndi
from islands_cfg import SEA, N
import roads as R

BOUNDS = json.load(open('out/bounds.json'))
BLD = '/levels/italy/art/shapes/buildings/'

# single-piece town houses: front face on local y=0 facing +Y, width along +X (0..W), depth to -Y
HOUSES = [
    'town_bld_5x9x10_OldBricks_a.DAE', 'town_bld_6x10x13_OldConcrete_a.DAE', 'town_bld_6x12x17_Concrete_a.DAE',
    'town_bld_7x12x16_YellowBricks_a.DAE', 'town_bld_8x12x11_BigBricksRow_a.DAE', 'town_bld_8x12x17_YellowConcrete_a.DAE',
    'town_bld_9x12x6_RedOldConcrete_a.DAE', 'town_bld_10x12x17_BrownConcrete_a.DAE', 'town_bld_11x12x9_OldBricksConcrete_a.DAE',
    'town_bld_12x12x18_BigBricksRowOldConcrete_a.DAE', 'town_bld_13x12x13_TerraBricks_a.DAE',
    'town_bld_14x12x11_BigBeveledBricksConcrete_a.DAE', 'town_bld_Com_10x12x22_YellowBricksBigBricksRow_a.DAE',
    'town_bld_Com_8x12x14_OldConcreteYellowBricks_a.DAE',
]
# 12x12 modular stacks: (ground floor, middle floor, roof)
STACKS = [
    ('town_bld_12x12_1stF_BigBeveledBricks_a.DAE', 'town_bld_12x12_2ndF_BigBeveledBricks_a.DAE', 'town_bld_12x12_3rdF_BigBeveledBricks_a.DAE'),
    ('town_bld_12x12_1stF_RedYellowOldConcrete_a.DAE', 'town_bld_12x12_2ndF_RedYellowOldConcrete_a.DAE', 'town_bld_12x12_3rdF_RedYellowOldConcrete_a.DAE'),
    ('town_bld_12x12_1stF_RedYellowOldConcrete_b.DAE', 'town_bld_12x12_2ndF_RedYellowOldConcrete_b.DAE', 'town_bld_12x12_3rdF_RedYellowOldConcrete_b.DAE'),
    ('town_bld_12x12_1stF_YellowBigBricks_a.DAE', 'town_bld_12x12_2ndF_Yellowconcrete_a.DAE', 'town_bld_12x12_3rdF_Yellowconcrete_a.DAE'),
    ('town_bld_12x12_1stF_YellowBricksConcrete_a.DAE', 'town_bld_12x12_2ndF_YellowBricks_a.DAE', 'town_bld_12x12_3rdF_YellowBricks_a.DAE'),
    ('town_bld_12x12_1stF_YellowBigBricks_b.DAE', 'town_bld_12x12_2ndF_Yellowconcrete_b.DAE', 'town_bld_12x12_3rdF_Yellowconcrete_b.DAE'),
]


def shape_dims(name):
    lo, hi, _ = BOUNDS[BLD + name]
    return hi[0] - lo[0], -lo[1], lo[0]       # width, depth, x offset


def rot_rows(xaxis):
    """rotationMatrix (row-major, rows = local axes in world) for a yaw given the local X axis."""
    x = np.array([xaxis[0], xaxis[1], 0.0]); x /= np.linalg.norm(x)
    y = np.array([-x[1], x[0], 0.0])
    return [float(x[0]), float(x[1]), 0.0, float(y[0]), float(y[1]), 0.0, 0.0, 0.0, 1.0]


class Occ:
    """1 m occupancy grid in world coordinates covering the terrain block."""

    def __init__(self, g):
        self.g = g
        self.ny, self.nx = int(g.Z.shape[0] * g.sq) + 1, int(g.Z.shape[1] * g.sq) + 1
        self.size = max(self.nx, self.ny)
        self.a = np.zeros((self.ny, self.nx), np.uint8)

    def idx(self, xy):
        return np.floor(np.asarray(xy) - [self.g.x0, self.g.y0]).astype(int)

    def poly_mask(self, poly):
        import cv2
        p = self.idx(poly)
        lo = np.maximum(p.min(0) - 1, 0); hi = np.minimum(p.max(0) + 2, [self.nx, self.ny])
        m = np.zeros((hi[1] - lo[1], hi[0] - lo[0]), np.uint8)
        cv2.fillPoly(m, [(p - lo).astype(np.int32)], 1)
        return lo, hi, m.astype(bool)

    def free(self, poly):
        lo, hi, m = self.poly_mask(poly)
        if (lo >= hi).any():
            return False
        return not (self.a[lo[1]:hi[1], lo[0]:hi[0]] & m).any()

    def mark(self, poly):
        lo, hi, m = self.poly_mask(poly)
        self.a[lo[1]:hi[1], lo[0]:hi[0]] |= m.astype(np.uint8)

    def mark_road(self, road, extra):
        import cv2
        P = self.idx(road['pts'])
        th = max(1, int(round(2 * (road['width'] / 2 + extra))))
        cv2.polylines(self.a, [P.astype(np.int32)], bool(road.get('closed')), 1, thickness=th)


def tangents(P, closed=False):
    if closed:
        t = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    else:
        t = np.gradient(P, axis=0)
    return t / (np.linalg.norm(t, axis=1, keepdims=True) + 1e-9)


def plan_island(isl, Z):
    rng = np.random.default_rng(isl['seed'] + 1000)
    g = R.Grid(isl, Z)
    pl = R.Planner(g)
    out = dict(roads=[], buildings=[], props=[], spawns=[], towns=[], lights=[], signs=[], pads=[])

    # --- coastal ring road
    inland = min(75.0, 0.3 * pl.D.max())
    ringP = pl.ring(inland)
    ring = R.make_road(g, ringP, 7.0, 'main', isl['key'] + '_ring', closed=True, grade=0.11, smooth_m=35)
    out['roads'].append(ring)
    T = tangents(ring['pts'], True)
    # inland normal: towards larger distance-to-coast
    nrm = np.c_[-T[:, 1], T[:, 0]]
    Dfun = lambda xy: ndi.map_coordinates(pl.D, pl.w2p(xy).T, order=1, mode='nearest')
    if (Dfun(ring['pts'] + nrm * 20) < Dfun(ring['pts'] - nrm * 20)).mean() > 0.5:
        nrm = -nrm
    ring['inland'] = nrm

    # --- town sites along the ring: flat, low, spread out
    sl = ndi.uniform_filter(pl.slope, 13)
    s_at = ndi.map_coordinates(sl, pl.w2p(ring['pts']).T, order=1)
    h_at = ring['z'] - SEA
    score = s_at * 30 + np.clip(h_at - 25, 0, None) * 0.05 + np.clip(4 - h_at, 0, None) * 0.5
    L = len(ring['pts'])
    arc = 10.0
    ntowns = {'east': 2, 'southeast': 3, 'southwest': 3}[isl['key']]
    sites = []
    order = np.argsort(score)
    for i in order:
        if all(min(abs(i - j), L - abs(i - j)) * arc > L * arc / (ntowns + 0.6) for j in sites):
            sites.append(int(i))
        if len(sites) == ntowns:
            break
    out['towns'] = sites

    # --- interior roads: connect towns across the island along least-slope paths
    occ_cost = np.zeros_like(pl.Zp)
    cost = pl.cost()
    interior = []
    pairs = []
    for a in range(len(sites)):
        for b in range(a + 1, len(sites)):
            pairs.append((a, b))
    for k, (a, b) in enumerate(pairs[: max(1, len(sites) - 1)]):
        ia, ib = sites[a], sites[b]
        # start a little away from the town centres so the junction is at the town edge
        sa = (ia + 9) % L; sb = (ib - 9) % L
        P = pl.route(ring['pts'][sa], ring['pts'][sb], cost)
        # skip routes that just hug the ring
        dmin = np.array([np.hypot(*(ring['pts'] - p).T).min() for p in P[::5]])
        if np.median(dmin) < 60:
            continue
        P = R.trim_to_branch(P, ring)
        r = R.make_road(g, P, 6.5, 'main', '%s_inner%d' % (isl['key'], k), grade=0.13, smooth_m=28)
        R.attach(g, r, ring)
        interior.append(r)
    # summit road (asphalt to a viewpoint village) and dirt tracks
    hp = np.unravel_index(np.argmax(np.where(pl.land, pl.Zp, -1)), pl.Zp.shape)
    summit = pl.p2w(np.array([hp]))[0]
    # village site: flattest spot at 50-70% of summit height near the summit
    zrel = (pl.Zp - SEA) / max(1.0, pl.Zp[hp] - SEA)
    cand = np.where(pl.land & (zrel > 0.35) & (zrel < 0.8) & (pl.D > 150) & (sl < 0.16), sl, 9)
    vr = np.unravel_index(np.argmin(cand), cand.shape)
    village = pl.p2w(np.array([vr]))[0] if cand[vr] < 9 else None
    if village is not None:
        j, _ = R.nearest_node(ring, village)
        P = pl.route(ring['pts'][j], village, cost)
        if len(P) > 10:
            P = R.trim_to_branch(P, ring)
            r = R.make_road(g, P, 6.0, 'main', isl['key'] + '_village', grade=0.14, smooth_m=25)
            R.attach(g, r, ring, at_end=False)
            if trim_dead_end(g, r, 3.5) and len(r['pts']) > 25:
                interior.append(r)
                village = r['pts'][-1]
                out['village'] = village
            else:
                village = None
    dcost = 1.0 + 15.0 * np.clip(pl.slope - 0.06, 0, None) ** 1.4 + 2 * pl.slope
    dcost = np.where(pl.land & (pl.D > 15), dcost, 1e4)
    P = pl.route(village if village is not None else ring['pts'][0], summit, dcost)
    if len(P) > 8:
        r = R.make_road(g, P, 4.0, 'dirt', isl['key'] + '_summit', grade=0.22, smooth_m=16, drivability=0.5)
        if trim_dead_end(g, r):
            interior.append(r)
    # a couple of extra dirt tracks from the ring into the hills
    for k in range(3):
        j = int(rng.integers(L))
        if any(min(abs(j - s), L - abs(j - s)) < 40 for s in sites):
            continue
        tgt = ring['pts'][j] + nrm[j] * rng.uniform(250, 600)
        tr, tc = np.round(pl.w2p(np.array([tgt]))[0]).astype(int)
        if not (0 <= tr < pl.land.shape[0] and 0 <= tc < pl.land.shape[1]) or not pl.land[tr, tc] or pl.D[tr, tc] < 60:
            continue
        P = pl.route(ring['pts'][j], tgt, dcost)
        if len(P) > 10:
            r = R.make_road(g, P, 4.0, 'dirt', '%s_track%d' % (isl['key'], k), grade=0.22, smooth_m=16, drivability=0.5)
            R.attach(g, r, ring, at_end=False)
            if trim_dead_end(g, r):
                interior.append(r)
    for r in interior:
        for other in interior:
            if other is not r and r['kind'] == 'dirt':
                pass
    out['roads'] += interior

    # --- towns
    occ = Occ(g)
    for r in out['roads']:
        occ.mark_road(r, 0.9)
    Zt = ndi.gaussian_filter(Z, 12.0 / g.sq)
    for ti, i in enumerate(sites):
        build_town(isl, g, pl, out, occ, ring, i, ti, rng, Zt)
    if village is not None:
        build_village(isl, g, out, occ, village, rng, Zt)

    # --- spawns: town centres + village + summit track start
    for ti, i in enumerate(sites):
        j = (i + 2) % L
        out['spawns'].append(spawn_at(isl, ring, j, 'town%d' % (ti + 1)))
    if 'village' in out:
        vroad = [r for r in out['roads'] if r['name'].endswith('_village')]
        if vroad:
            out['spawns'].append(spawn_at(isl, vroad[0], len(vroad[0]['pts']) - 4, 'village'))
    return g, out


def trim_dead_end(g, r, maxdev=6.0):
    dev = np.abs(r['z'] - g.height(r['pts']))
    bad = np.nonzero(dev > maxdev)[0]
    if len(bad):
        n = max(int(bad[0]) - 2, 0)
        r['pts'], r['z'] = r['pts'][:n], r['z'][:n]
    return len(r['pts']) >= 6


def spawn_at(isl, road, j, tag):
    P = road['pts']
    j = int(np.clip(j, 1, len(P) - 2))
    d = P[(j + 1) % len(P)] - P[j - 1]
    d /= np.linalg.norm(d)
    # keep to the right lane
    right = np.array([d[1], -d[0]])
    p = P[j] + right * road['width'] * 0.25
    fwd = d
    x = np.array([fwd[1], -fwd[0]])
    rot = [float(x[0]), float(x[1]), 0, float(fwd[0]), float(fwd[1]), 0, 0, 0, 1]
    return dict(name='spawn_%s_%s' % (isl['key'], tag), pos=[float(p[0]), float(p[1]), float(road['z'][j]) + 0.6], rot=rot, tag=tag)


def place_row(g, out, occ, road, i0, i1, side, rng, setback=1.8, kinds='town'):
    """Contiguous row of houses along road nodes i0..i1 on one side (+1 left, -1 right)."""
    P, Zr = road['pts'], road['z']
    closed = road.get('closed')
    idx = [k % len(P) for k in range(i0, i1)]
    if len(idx) < 2:
        return
    seg = P[idx]
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(seg, axis=0).T))]
    s = rng.uniform(0, 4)
    half = road['width'] / 2 + setback
    while s < d[-1] - 5:
        k = int(np.searchsorted(d, s, side='right') - 1)
        k = min(k, len(seg) - 2)
        t = seg[k + 1] - seg[k]; t /= np.linalg.norm(t)
        nl = np.array([-t[1], t[0]])
        face = -nl * side          # local +Y (front) points to the street
        xax = np.array([face[1], -face[0]])
        stack = rng.random() < 0.35
        if stack:
            parts = STACKS[int(rng.integers(len(STACKS)))]
            W, Dp, xo = 12.4, 12.0, 0.0
        else:
            name = HOUSES[int(rng.integers(len(HOUSES)))]
            W, Dp, xo = shape_dims(name)
        if s + W > d[-1]:
            break
        base = seg[k] + t * (s - d[k]) + nl * side * half
        # origin so that the building spans along the street from s to s+W
        p_start = base
        p_end = base + t * W
        origin = p_start if np.dot(xax, t) > 0 else p_end
        corners = np.array([origin, origin + xax * W, origin + xax * W - face * Dp, origin - face * Dp])
        if not occ.free(corners):
            s += 1.5
            continue
        hz = g.height(corners)
        if (hz < SEA + 1.0).any():
            s += 1.5
            continue
        mid = (k + (s - d[k]) / max(1e-6, d[k + 1] - d[k]))
        zr = float(np.interp(mid, np.arange(len(idx)), Zr[idx]))
        z = zr + 0.12
        if hz.max() - z > 4.5 or z - hz.min() > 3.5:     # too steep for a house here
            s += 3.0
            continue
        occ.mark(np.vstack([corners[:2] + face * 0.2, corners[2:]]))
        rot = rot_rows(xax)
        o = origin - xax * xo
        if stack:
            floors = int(rng.integers(1, 3))
            zz = z
            out['buildings'].append(dict(shape=BLD + parts[0], pos=[*map(float, o), zz], rot=rot))
            for f in range(floors):
                zz += 3.0
                out['buildings'].append(dict(shape=BLD + parts[1], pos=[*map(float, o), zz], rot=rot))
            out['buildings'].append(dict(shape=BLD + parts[2], pos=[*map(float, o), zz + 3.0], rot=rot))
        else:
            out['buildings'].append(dict(shape=BLD + name, pos=[*map(float, o), z], rot=rot))
        out['pads'].append(dict(poly=corners.tolist(), z=z - 0.05, margin=2.0))
        s += W + (rng.uniform(0, 0.3) if rng.random() < 0.94 else rng.uniform(3, 6))


def street_props(isl, out, road, i0, i1, rng, spacing=24.0, lamps=True):
    P, Zr = road['pts'], road['z']
    n = len(P)
    side = 1
    acc = 0.0
    for k in range(i0, i1):
        a, b = P[k % n], P[(k + 1) % n]
        acc += np.hypot(*(b - a))
        if acc < spacing:
            continue
        acc = 0.0
        t = (b - a) / (np.hypot(*(b - a)) + 1e-9)
        nl = np.array([-t[1], t[0]])
        p = a + nl * side * (road['width'] / 2 + 0.7)
        # lamp head (spot offset +0.83 local Y) over the road: local +Y points to the road
        face = -nl * side
        xax = np.array([face[1], -face[0]])
        z = float(Zr[k % n])
        if lamps:
            out['lights'].append(dict(pos=[float(p[0]), float(p[1]), z], rot=rot_rows(xax), face=face.tolist()))
        side = -side


def town_grid(isl, g, out, occ, center, u, v, ext, attach_to, tname, rng, Zt, avoid=()):
    """Street grid around center (axes u,v); ext=(u_min,u_max,v_min,v_max) in metres. Returns new roads."""
    BL = 55.0; ST = 11.0
    u = np.asarray(u, float) / np.linalg.norm(u); v = np.asarray(v, float) / np.linalg.norm(v)
    gy, gx = np.gradient(Zt, g.sq)
    slope = np.hypot(gx, gy)
    def ok(P):
        z = g.height(P)
        sl = g.height(P, slope)
        dmin = np.full(len(P), 1e9)
        for r in avoid:
            for q in r['pts'][::1]:
                pass
        for r in avoid:
            Q = r['pts']
            d = np.sqrt(((P[:, None, :] - Q[None, ::2, :]) ** 2).sum(-1)).min(1)
            dmin = np.minimum(dmin, d)
        return (z > SEA + 2.5) & (sl < 0.2) & (dmin > 16.0), dmin
    roads = []
    lines = []
    for i in range(int(np.ceil(ext[0] / BL)), int(np.floor(ext[1] / BL)) + 1):
        ks = np.arange(int(np.ceil(ext[2] / ST)), int(np.floor(ext[3] / ST)) + 1)
        lines.append(center + u * (i * BL) + v[None] * (ks[:, None] * ST))
    for j in range(int(np.ceil(ext[2] / BL)), int(np.floor(ext[3] / BL)) + 1):
        ks = np.arange(int(np.ceil(ext[0] / ST)), int(np.floor(ext[1] / ST)) + 1)
        lines.append(center + v * (j * BL) + u[None] * (ks[:, None] * ST))
    k = 0
    for P in lines:
        if len(P) < 3:
            continue
        good, dmin = ok(P)
        # runs of good points
        runs, cur = [], []
        for idx, gd in enumerate(good):
            if gd:
                cur.append(idx)
            elif cur:
                runs.append(cur); cur = []
        if cur:
            runs.append(cur)
        for run in runs:
            if len(run) < 3:
                continue
            pts = P[run]
            # extend the ends onto a nearby main road so the street joins it
            for end in (0, -1):
                idx = run[end]
                if dmin[idx] < 25:
                    nxt = P[idx - 1] if end == 0 and idx > 0 else (P[idx + 1] if end == -1 and idx + 1 < len(P) else None)
                    if nxt is not None:
                        pts = np.vstack([nxt, pts]) if end == 0 else np.vstack([pts, nxt])
            z = g.height(pts, Zt).astype(float)
            r = dict(pts=pts.astype(float), z=z, width=5.5, kind='street', name='%s_st%d' % (tname, k), closed=False, drivability=0.8)
            k += 1
            for tr in attach_to:
                R.attach(g, r, tr, at_start=True, at_end=True)
            roads.append(r)
    return roads


def build_town(isl, g, pl, out, occ, ring, i, ti, rng, Zt):
    P = ring['pts']; L = len(P); nrm = ring['inland']
    tname = '%s_town%d' % (isl['key'], ti + 1)
    u = P[(i + 3) % L] - P[(i - 3) % L]
    v = nrm[i]
    center = P[i] + v * 30.0
    big = ti == 0
    ru = 260 if big else 190
    ext = (-ru, ru, -110, 260 if big else 190)
    roads_added = town_grid(isl, g, out, occ, center, u, v, ext, [ring], tname, rng, Zt, avoid=[ring])
    out['roads'] += roads_added
    for r in roads_added:
        occ.mark_road(r, 0.9)
    span = int(ru / 10)
    tm = ring.setdefault('town_mask', np.zeros(len(P), bool))
    for k in range(i - span - 4, i + span + 5):
        tm[k % L] = True
    place_row(g, out, occ, ring, i - span, i + span, 1, rng)
    place_row(g, out, occ, ring, i - span, i + span, -1, rng)
    for r in roads_added:
        n = len(r['pts'])
        place_row(g, out, occ, r, 0, n - 1, 1, rng)
        place_row(g, out, occ, r, 0, n - 1, -1, rng)
        street_props(isl, out, r, 0, n - 1, rng, spacing=26)
        out['signs'].append(dict(kind='give_way', road=r['name'], at='start'))
    street_props(isl, out, ring, i - span - 6, i + span + 6, rng, spacing=28)
    out.setdefault('town_info', []).append(dict(name=tname, center=P[i].tolist(), z=float(ring['z'][i])))


def build_village(isl, g, out, occ, center, rng, Zt):
    vroad = [r for r in out['roads'] if r['name'].endswith('_village')]
    if not vroad:
        return
    r = vroad[0]
    n = len(r['pts'])
    u = r['pts'][-1] - r['pts'][-6]
    v = np.array([-u[1], u[0]])
    c = r['pts'][-1]
    roads_added = town_grid(isl, g, out, occ, c, u, v, (-60, 140, -120, 120), [r], isl['key'] + '_village', rng, Zt, avoid=[r])
    out['roads'] += roads_added
    for q in roads_added:
        occ.mark_road(q, 0.9)
    a = max(2, n - 30)
    place_row(g, out, occ, r, a, n - 1, 1, rng)
    place_row(g, out, occ, r, a, n - 1, -1, rng)
    street_props(isl, out, r, a, n - 1, rng, spacing=26)
    for q in roads_added:
        m = len(q['pts'])
        place_row(g, out, occ, q, 0, m - 1, 1, rng)
        place_row(g, out, occ, q, 0, m - 1, -1, rng)
        street_props(isl, out, q, 0, m - 1, rng, spacing=26)
