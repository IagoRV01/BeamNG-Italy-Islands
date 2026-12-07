"""Apply a layout to the base heightfield: road beds with cut/fill embankments, building pads; paint terrain layers."""
import numpy as np, cv2
from scipy import ndimage as ndi
from islands_cfg import SEA, N
import terrain_base as tb

MATS = ["groundmodel_asphalt1", "Grass2", "Grass3", "Grass4", "Rock", "RockyDirt", "BeachSand", "asphalt", "asphalt2",
        "groundmodel_asphalt_old", "dirt_loose_dusty", "dirt_loose", "forest_floor", "Grass", "marble"]
M = {m: i for i, m in enumerate(MATS)}
SHOULDER = {'main': 1.2, 'street': 1.4, 'dirt': 0.8}
ROAD_LAYER = {'main': 'asphalt', 'street': 'asphalt2', 'dirt': 'dirt_loose'}


def road_raster(g, roads, shape):
    """Centre-line raster: z, half-width(+shoulder) and road-kind index of the nearest centre line for every cell."""
    NY, NX = shape
    zc = np.full((NY, NX), np.nan, np.float32)
    hw = np.zeros((NY, NX), np.float32)
    kind = np.zeros((NY, NX), np.int8)
    order = sorted(roads, key=lambda r: {'dirt': 0, 'street': 1, 'main': 2}[r['kind']])
    for r in order:
        P = r['pts']; z = r['z']
        if r.get('closed'):
            P = np.vstack([P, P[:1]]); z = np.r_[z, z[:1]]
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        s = np.arange(0, d[-1], g.sq * 0.4)
        x = np.interp(s, d, P[:, 0]); y = np.interp(s, d, P[:, 1]); zz = np.interp(s, d, z)
        px = np.round((x - g.x0) / g.sq).astype(int); py = np.round((y - g.y0) / g.sq).astype(int)
        ok = (px >= 0) & (px < NX) & (py >= 0) & (py < NY)
        zc[py[ok], px[ok]] = zz[ok]
        hw[py[ok], px[ok]] = r['width'] / 2 + SHOULDER[r['kind']]
        kind[py[ok], px[ok]] = {'dirt': 1, 'street': 2, 'main': 3}[r['kind']]
    return zc, hw, kind


def apply(isl, g, Z0, L, rng, noise=None):
    sq = g.sq
    NY, NX = Z0.shape
    zc, hw, kind = road_raster(g, L['roads'], Z0.shape)
    cl = ~np.isnan(zc)
    dist, (iy, ix) = ndi.distance_transform_edt(~cl, return_indices=True)
    dist = dist * sq
    near_z = zc[iy, ix]; near_hw = hw[iy, ix]; near_kind = kind[iy, ix]
    core = dist <= near_hw
    # constraint field: road cores, then building pads (pads never override road cores)
    C = core.copy()
    Zc = np.where(core, near_z, 0).astype(np.float32)
    padmask = np.zeros((NY, NX), bool)
    for pad in L['pads']:
        poly = np.array(pad['poly'])
        c = poly.mean(0)
        grow = poly + (poly - c) / (np.linalg.norm(poly - c, axis=1, keepdims=True) + 1e-6) * pad['margin']
        p = np.round((grow - [g.x0, g.y0]) / sq).astype(np.int32)
        lo = np.maximum(p.min(0) - 2, 0); hi = np.minimum(p.max(0) + 3, [NX, NY])
        if (lo >= hi).any():
            continue
        sub = np.zeros((hi[1] - lo[1], hi[0] - lo[0]), np.uint8)
        cv2.fillPoly(sub, [p - lo], 1)
        sub = sub.astype(bool) & ~core[lo[1]:hi[1], lo[0]:hi[0]]
        Zc[lo[1]:hi[1], lo[0]:hi[0]] = np.where(sub, pad['z'], Zc[lo[1]:hi[1], lo[0]:hi[0]])
        C[lo[1]:hi[1], lo[0]:hi[0]] |= sub
        padmask[lo[1]:hi[1], lo[0]:hi[0]] |= sub
    d2, (jy, jx) = ndi.distance_transform_edt(~C, return_indices=True)
    d2 = d2 * sq
    zn = Zc[jy, jx]
    k_fill, k_cut = 1.0, 1.8                    # embankment slopes (rise/run): fills 45 deg, cuts ~60 deg
    Zr = zn + np.clip(Z0 - zn, -k_fill * d2, k_cut * d2)
    # soften the embankment crease, keep cores exact
    Zs = ndi.gaussian_filter(Zr, 1.2 / sq)
    w = np.clip(d2 / 3.0, 0, 1)
    Z = np.where(C, Zc, Zs * w + Zr * (1 - w)).astype(np.float32)
    Z = np.maximum(Z, 100.4)

    # ---- layers
    gy, gx = np.gradient(Z, sq)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    lm = np.full((NY, NX), M['Grass4'], np.uint8)
    if noise is None:
        noise = lambda x0, y0, sq_, shape, oct: tb.fbm(shape, sq_, rng, oct)
    n1 = noise(g.x0, g.y0, sq, (NY, NX), [(160, 1.0), (60, 0.6), (20, 0.3)])
    n2 = noise(g.x0, g.y0, sq, (NY, NX), [(120, 1.0), (40, 0.5), (12, 0.3)])
    n3 = noise(g.x0, g.y0, sq, (NY, NX), [(300, 1.0), (90, 0.5)])
    h = Z - SEA
    lm[(n1 > 0.7) & (h < 60)] = M['Grass2']
    lm[(n2 > 0.9)] = M['Grass']
    lm[(n1 < -1.1)] = M['dirt_loose_dusty']
    lm[(slope > 22) & (n2 > 0.2)] = M['RockyDirt']
    lm[(slope > 30) & (n3 > -0.3)] = M['Grass3']
    lm[slope > 37] = M['Rock']
    lm[(slope > 40) & (Z0 - Z > 1.0)] = M['Rock']
    forest = (n3 > 0.35) & (slope < 40) & (h > 6)
    lm[forest & (slope < 37)] = M['forest_floor']
    beach = (h < 1.8 + 0.8 * n1) & (slope < 20)
    lm[beach] = M['BeachSand']
    lm[(h < 1.8) & (slope >= 20)] = M['Rock']
    lm[h < -0.5] = np.where(n2[h < -0.5] > 0.8, M['Rock'], M['BeachSand'])
    # road surfaces
    shoulder = (dist <= near_hw) & (dist > near_hw - SHOULDER_FROM(near_kind))
    lm[core & (near_kind == 1)] = M['dirt_loose']
    lm[shoulder & (near_kind >= 2)] = M['dirt_loose_dusty']
    asph = core & (near_kind >= 2) & ~shoulder
    lm[asph & (near_kind == 3)] = M['asphalt']
    lm[asph & (near_kind == 3) & (n2 > 0.6)] = M['groundmodel_asphalt1']
    lm[asph & (near_kind == 2)] = M['asphalt2']
    lm[padmask] = M['groundmodel_asphalt_old']
    info = dict(core=core, pad=padmask, forest=forest, slope=slope, dist=dist, near_kind=near_kind, near_hw=near_hw,
                fill=(zn - Z0))
    return Z, lm, info


def SHOULDER_FROM(kind):
    s = np.zeros(kind.shape, np.float32)
    s[kind == 1] = SHOULDER['dirt']; s[kind == 2] = SHOULDER['street']; s[kind == 3] = SHOULDER['main']
    return s


def to_u16(Z, maxh=None):
    from islands_cfg import TER_Z0, TER_MAXH
    maxh = maxh or TER_MAXH
    return np.clip(np.round((Z - TER_Z0) / maxh * 65535), 0, 65535).astype(np.uint16)
