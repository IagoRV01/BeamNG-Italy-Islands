"""Forest items for an island: trees/bushes (vanilla Italy species and mix) and guardrails on embankments."""
import numpy as np
from scipy import ndimage as ndi
from islands_cfg import SEA, N

# (type, weight) — proportions follow the vanilla Italy forest files
WOODS = [('holm_oak_filler_center', 23752), ('cork_oak_filler_center', 15244), ('scraggly_bush', 11776),
         ('cork_oak_bush_medium', 11537), ('holm_oak_bush', 10090), ('holm_oak_bush_huge', 8500),
         ('scraggly_tree_filler_1', 8471), ('holm_oak_filler_2', 8445), ('holm_oak_filler_1', 8251),
         ('generibush', 4525), ('fluffy_bush', 3899), ('cork_oak_bush_large', 3703), ('cork_oak_filler_large', 3568),
         ('cork_oak_filler_small', 3253), ('maritime_pine_bush', 2185), ('maritime_pine_2', 2059),
         ('maritime_pine_tree', 1993)]
OPEN = [('scraggly_bush', 4), ('generibush', 3), ('fluffy_bush', 2), ('olive_tree', 3), ('holm_oak_bush', 2),
        ('cork_oak_medium', 1), ('maritime_pine_tree', 1), ('cypress_tree', 1)]
COAST = [('maritime_pine_tree', 3), ('maritime_pine_2', 2), ('maritime_pine_bush', 3), ('fanpalm_tall', 1),
         ('scraggly_bush', 2)]


def pick(rng, table, n):
    names = [t for t, _ in table]; w = np.array([w for _, w in table], float); w /= w.sum()
    return rng.choice(names, size=n, p=w)


def trees(isl, g, Z, info, occ_extra, rng, dens=1.0, keep=None):
    """Returns list of (type, x, y, z, yaw, scale)."""
    sq = g.sq
    NY, NX = Z.shape
    h = Z - SEA
    blocked = info['core'] | info['pad'] | (info['dist'] < info['near_hw'] + 3.0) | occ_extra
    blocked = ndi.binary_dilation(blocked, iterations=max(1, int(2 / sq)))
    slope = info['slope']
    out = []

    def sample(density_per_km2, mask_fn, table):
        n = int(density_per_km2 * dens * NX * NY * sq * sq / 1e6)
        x = rng.uniform(0, NX - 1, n); y = rng.uniform(0, NY - 1, n)
        ix, iy = x.astype(int), y.astype(int)
        sel = mask_fn(iy, ix) & ~blocked[iy, ix]
        if keep is not None:
            sel &= keep(iy, ix)
        x, y = x[sel], y[sel]
        types = pick(rng, table, len(x))
        z = ndi.map_coordinates(Z, [y, x], order=1)
        for t, a, b, c in zip(types, x, y, z):
            out.append((t, a * sq + g.x0, b * sq + g.y0, float(c) - 0.1, rng.uniform(0, 2 * np.pi), rng.uniform(0.8, 1.2)))

    forest = info['forest']
    sample(22000, lambda iy, ix: forest[iy, ix] & (h[iy, ix] > 4) & (slope[iy, ix] < 42), WOODS)
    sample(1800, lambda iy, ix: ~forest[iy, ix] & (h[iy, ix] > 6) & (slope[iy, ix] < 35), OPEN)
    sample(2200, lambda iy, ix: (h[iy, ix] > 2.5) & (h[iy, ix] < 14) & (slope[iy, ix] < 30), COAST)
    return out


def guardrails(g, roads, Z0, Zf):
    """italy_guardrails_basic every 2.86 m on main roads where the road sits on a fill > 2.2 m (drop beside the road)."""
    SEG = 2.86
    out = []
    for r in roads:
        if r['kind'] != 'main':
            continue
        P = r['pts']; z = r['z']
        if r.get('closed'):
            P = np.vstack([P, P[:1]]); z = np.r_[z, z[:1]]
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        s = np.arange(0, d[-1] - SEG, SEG)
        x = np.interp(s, d, P[:, 0]); y = np.interp(s, d, P[:, 1]); zz = np.interp(s, d, z)
        x2 = np.interp(s + SEG, d, P[:, 0]); y2 = np.interp(s + SEG, d, P[:, 1]); zz2 = np.interp(s + SEG, d, z)
        t = np.c_[x2 - x, y2 - y]; t /= np.linalg.norm(t, axis=1, keepdims=True)
        nl = np.c_[-t[:, 1], t[:, 0]]
        off = r['width'] / 2 + 1.0
        for side in (1, -1):
            px = x + nl[:, 0] * off * side; py = y + nl[:, 1] * off * side
            probe = np.c_[x + nl[:, 0] * (off + 4) * side, y + nl[:, 1] * (off + 4) * side]
            drop = zz - g.height(probe, Z0)
            on = drop > 2.2
            on = ndi.binary_closing(on, iterations=3) & ndi.binary_opening(on, iterations=2)
            on = ndi.binary_dilation(on, iterations=2)
            for i in np.nonzero(on)[0]:
                Y = nl[i] * side                       # local +Y away from the road (road on local -Y)
                X = np.array([Y[1], -Y[0]])
                a = np.array([px[i], py[i], zz[i]]); b = np.array([px[i] + t[i, 0] * SEG, py[i] + t[i, 1] * SEG, zz2[i]])
                if np.dot(X, t[i]) < 0:
                    a, b = b, a
                X3 = b - a; X3 /= np.linalg.norm(X3)
                Y3 = np.array([Y[0], Y[1], 0.0])
                Z3 = np.cross(X3, Y3); Z3 /= np.linalg.norm(Z3)
                Y3 = np.cross(Z3, X3)
                out.append(('italy_guardrails_basic', a, np.r_[X3, Y3, Z3]))
    return out
