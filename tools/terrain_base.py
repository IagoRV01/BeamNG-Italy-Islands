"""Base heightfield of an island: the backdrop mesh's shape, smoothed, with fractal detail added at 1 m scale."""
import json, pickle, numpy as np
from scipy import ndimage as ndi
import dae
from islands_cfg import SEA, N

BD_ITEMS = 'vanilla/levels/italy/main/MissionGroup/static_stuff/backdrops/items.level.json'
BD_DIR = 'vanilla/levels/italy/art/shapes/misc/'


def backdrop_world_mesh(idx):
    o = [json.loads(l) for l in open(BD_ITEMS)][idx]
    up, m, g, nodes = dae.load(BD_DIR + o['shapeName'].split('/')[-1])
    name, url, M = [n for n in nodes if n[0].endswith('a2000')][0]
    v, t, _ = g[url]
    w = (np.c_[v, np.ones(len(v))] @ M.T)[:, :3] * m
    w = w * np.array(o.get('scale', [1, 1, 1]))
    R = np.array(o.get('rotationMatrix', [1, 0, 0, 0, 1, 0, 0, 0, 1])).reshape(3, 3)
    w = w @ R + np.array(o['position'])
    return w, t


def rasterize_max(w, t, x0, y0, cell, nx, ny, fill=-1e9):
    """Max-z rasterization of triangles onto a grid (cell centres at x0+(i+.5)*cell)."""
    out = np.full((ny, nx), fill, np.float32)
    P = (w[:, :2] - [x0, y0]) / cell - 0.5
    for tri in t:
        a, b, c = P[tri]
        za, zb, zc = w[tri, 2]
        xmin, xmax = int(np.floor(min(a[0], b[0], c[0]))), int(np.ceil(max(a[0], b[0], c[0])))
        ymin, ymax = int(np.floor(min(a[1], b[1], c[1]))), int(np.ceil(max(a[1], b[1], c[1])))
        xmin, ymin = max(xmin, 0), max(ymin, 0)
        xmax, ymax = min(xmax, nx - 1), min(ymax, ny - 1)
        if xmin > xmax or ymin > ymax:
            continue
        yy, xx = np.mgrid[ymin:ymax + 1, xmin:xmax + 1]
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        l1 = ((b[1] - c[1]) * (xx - c[0]) + (c[0] - b[0]) * (yy - c[1])) / den
        l2 = ((c[1] - a[1]) * (xx - c[0]) + (a[0] - c[0]) * (yy - c[1])) / den
        l3 = 1 - l1 - l2
        inside = (l1 >= -1e-3) & (l2 >= -1e-3) & (l3 >= -1e-3)
        z = l1 * za + l2 * zb + l3 * zc
        sub = out[ymin:ymax + 1, xmin:xmax + 1]
        np.maximum(sub, np.where(inside, z, fill), out=sub)
    return out


def fbm(shape, cell_m, rng, octaves):
    """Sum of smooth random fields; octaves = [(wavelength_m, amplitude), ...]."""
    ny, nx = shape
    acc = np.zeros(shape, np.float32)
    for wl, amp in octaves:
        kx = max(2, int(np.ceil(nx * cell_m / wl)))
        ky = max(2, int(np.ceil(ny * cell_m / wl)))
        g = rng.standard_normal((ky + 3, kx + 3)).astype(np.float32)
        z = ndi.zoom(g, (ny / ky, nx / kx), order=3, mode='grid-wrap', grid_mode=True)[:ny, :nx]
        acc[:z.shape[0], :z.shape[1]] += amp * z / (z.std() + 1e-6)
    return acc


TILE = 2048          # terrain tiles: 2048 samples at squareSize 1 (the only size with vehicle collision
PITCH = TILE - 1     # for extra TerrainBlocks); neighbours share their seam column/row


def grid_shape(isl):
    tx, ty = isl['tiles']
    return ty * PITCH + 1, tx * PITCH + 1


def build(isl):
    sq = isl['sq']
    ny, nx = grid_shape(isl)
    x0, y0 = isl['origin']
    rng = np.random.default_rng(isl['seed'])
    w, t = backdrop_world_mesh(isl['backdrop'])
    coarse = 8.0
    ncx, ncy = int(np.ceil(nx * sq / coarse)), int(np.ceil(ny * sq / coarse))
    B = rasterize_max(w, t, x0, y0, coarse, ncx, ncy)
    has = B > -1e8
    B = np.where(has, B, SEA - 40)
    B = np.maximum(B, SEA - 40)
    B = ndi.gaussian_filter(B, 2.5)                 # ~20 m: removes the low-poly facets
    yy = (np.arange(ny) * sq) / coarse - 0.5; xx = (np.arange(nx) * sq) / coarse - 0.5
    Z = ndi.map_coordinates(B, np.meshgrid(yy, xx, indexing='ij'), order=3, mode='nearest').astype(np.float32)
    a = Z - SEA
    land = np.clip(a / 6.0, 0, 1)
    big = fbm((ny, nx), sq, rng, [(700, 1.0), (350, 0.7), (170, 0.45)])
    mid = fbm((ny, nx), sq, rng, [(90, 1.0), (45, 0.6), (22, 0.35)])
    small = fbm((ny, nx), sq, rng, [(10, 1.0), (5, 0.5)])
    relief = np.clip(a, 0, None)
    Z = Z + big * (4 + 0.10 * relief) * land + mid * (0.8 + 0.025 * relief) * land + small * 0.18 * land
    del big, mid, small
    coastn = fbm((ny, nx), sq, rng, [(260, 1.0), (120, 0.6), (50, 0.3)])
    Z = Z + coastn * 3.0 * np.exp(-np.abs(a) / 8.0)
    del coastn, a, land, relief
    landm = Z > SEA
    dist = ndi.distance_transform_edt(~landm) * sq
    floor = SEA - np.minimum(2.0 + dist * 0.09, 33.0)
    Z = np.where(landm, Z, np.minimum(Z, np.maximum(floor, SEA - 34)))
    return np.maximum(Z, 100.4).astype(np.float32)


def tiles_of(isl, Z, lm):
    """Cut an area grid into TerrainBlock tiles; tiles without land are skipped. Returns block dicts."""
    tx, ty = isl['tiles']
    out = []
    for j in range(ty):
        for i in range(tx):
            r0, c0 = j * PITCH, i * PITCH
            z = Z[r0:r0 + TILE, c0:c0 + TILE]
            if z.shape != (TILE, TILE):
                zz = np.full((TILE, TILE), 100.4, np.float32); zz[:z.shape[0], :z.shape[1]] = z; z = zz
            if (z > SEA - 0.5).sum() < 50:
                continue
            l = lm[r0:r0 + TILE, c0:c0 + TILE].copy()
            if l.shape != (TILE, TILE):
                ll = np.full((TILE, TILE), 6, np.uint8); ll[:l.shape[0], :l.shape[1]] = l; l = ll
            l[:, -1] = 255           # the block wraps its last column/row onto the first: hide those cells
            l[-1, :] = 255
            out.append(dict(name='%s_%d_%d' % (isl['key'], i, j),
                            origin=(isl['origin'][0] + c0 * isl['sq'], isl['origin'][1] + r0 * isl['sq']),
                            sq=isl['sq'], z=z, lm=l))
    return out


def hillshade(Z, sq, step=4):
    z = Z[::step, ::step]
    gy, gx = np.gradient(z, sq * step)
    nx_, ny_, nz_ = -gx, -gy, np.ones_like(z)
    L = np.array([-0.5, 0.6, 0.62]); L /= np.linalg.norm(L)
    s = (nx_ * L[0] + ny_ * L[1] + nz_ * L[2]) / np.sqrt(nx_ ** 2 + ny_ ** 2 + 1)
    s = np.clip(s, 0, 1)
    rgb = np.zeros(z.shape + (3,), np.float32)
    landc = np.array([0.45, 0.55, 0.3]); hi = np.array([0.75, 0.7, 0.6]); sea = np.array([0.1, 0.25, 0.45])
    hfac = np.clip((z - SEA) / 250, 0, 1)[..., None]
    col = landc * (1 - hfac) + hi * hfac
    rgb = np.where((z > SEA)[..., None], col * (0.35 + 0.75 * s[..., None]), sea * (0.6 + 0.4 * np.clip((z - SEA + 35) / 35, 0, 1))[..., None])
    return (np.clip(rgb, 0, 1)[::-1] * 255).astype(np.uint8)   # flip: north up
