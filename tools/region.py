"""North coast: a strip of 5 TerrainBlocks sharing their seam columns, built from the mainland backdrop meshes.

Everything here is a function of world coordinates (value noise hashed on world lattices), so neighbouring
blocks get identical heights on the shared column. Block k sits at x = X0 + k*(N-1)*SQ; the last column (and
the top row) of every block is painted as a hole so the TerrainBlock's wrap-around cell never shows.
"""
import json, numpy as np
from scipy import ndimage as ndi
import dae
from islands_cfg import SEA
N = 2048

KEY = 'north'
NAME = 'Costa Settentrionale'
X0, Y0, SQ = -17600.0, 3300.0, 3.0
NBLK = 5
MAXH = 800.0
# every mainland backdrop mesh stays as scenery: inside the strip it is buried under the terrain, at the strip
# borders the terrain melts into it so the coast continues past the playable area
NEAR = [1, 2, 3, 4, 7, 12]
FAR = [8, 9, 10, 11, 13]
SEED = 51
NX = (N - 1) * NBLK + 1
NY = N

BD_ITEMS = 'vanilla/levels/italy/main/MissionGroup/static_stuff/backdrops/items.level.json'


def block_origin(k):
    return (X0 + k * (N - 1) * SQ, Y0)


def mesh(idx):
    import terrain_base as tb
    return tb.backdrop_world_mesh(idx)


# ---------------------------------------------------------------- world-space value noise
def _hash(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFF).astype(np.float32) / 32767.5 - 1.0


def wnoise(xs, ys, seed, octaves):
    """xs: (nx,) world x of columns, ys: (ny,) world y of rows -> (ny,nx) sum of value-noise octaves."""
    acc = np.zeros((len(ys), len(xs)), np.float32)
    for k, (wl, amp) in enumerate(octaves):
        gx = xs / wl; gy = ys / wl
        ix = np.floor(gx).astype(np.int64); iy = np.floor(gy).astype(np.int64)
        fx = (gx - ix).astype(np.float32); fy = (gy - iy).astype(np.float32)
        fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
        s = seed * 31 + k
        X, Y = ix[None, :], iy[:, None]
        v00 = _hash(X, Y, s); v10 = _hash(X + 1, Y, s); v01 = _hash(X, Y + 1, s); v11 = _hash(X + 1, Y + 1, s)
        a = v00 + (v10 - v00) * fx[None, :]
        b = v01 + (v11 - v01) * fx[None, :]
        acc += amp * 2.4 * (a + (b - a) * fy[:, None])      # ~unit std per octave
    return acc


def noise_fn(seed):
    """Callable(x0, y0, sq, shape, octaves) for carve.apply: world-consistent layer noise."""
    cnt = [0]
    def f(x0, y0, sq, shape, octaves):
        cnt[0] += 1
        ny, nx = shape
        return wnoise(x0 + np.arange(nx) * sq, y0 + np.arange(ny) * sq, seed + 100 * cnt[0], octaves)
    return f


# ---------------------------------------------------------------- coarse mesh height over the whole region
def coarse_heights(cell=8.0):
    import terrain_base as tb
    nx = int(np.ceil(NX * SQ / cell)) + 2; ny = int(np.ceil(NY * SQ / cell)) + 2
    near = np.full((ny, nx), -1e9, np.float32); far = np.full((ny, nx), -1e9, np.float32)
    for i in NEAR:
        w, t = mesh(i)
        np.maximum(near, tb.rasterize_max(w, t, X0, Y0, cell, nx, ny), out=near)
    for i in FAR:
        w, t = mesh(i)
        np.maximum(far, tb.rasterize_max(w, t, X0, Y0, cell, nx, ny), out=far)
    return near, far, cell


def base_block(x0, y0, nx, ny, coarse, pad_note=''):
    """Base heightfield for a window of the region (world-consistent)."""
    near, far, cell = coarse
    raw = np.maximum(near, far)
    has_c = raw > SEA - 39
    B = np.where(raw > -1e8, raw, SEA - 40)
    B = np.maximum(B, SEA - 40)
    Bs = ndi.gaussian_filter(B, 2.5)
    # smooth cover that stays above the low-poly meshes without copying their facets
    up = np.where(has_c, B + 2.5, SEA - 40)
    c1 = ndi.gaussian_filter(ndi.maximum_filter(up, 7), 2.0)
    deficit = np.maximum(0, B + 1.0 - c1) * has_c
    cover = c1 + 1.5 * ndi.gaussian_filter(ndi.maximum_filter(deficit, 7), 2.0)
    cover = np.where(has_c | (cover > SEA), cover, SEA - 40)
    xs = x0 + np.arange(nx) * SQ; ys = y0 + np.arange(ny) * SQ
    cx = (xs - X0) / cell - 0.5; cy = (ys - Y0) / cell - 0.5
    CX, CY = np.meshgrid(cx, cy)
    Z = ndi.map_coordinates(Bs, [CY, CX], order=3, mode='nearest').astype(np.float32)
    C = ndi.map_coordinates(cover, [CY, CX], order=3, mode='nearest').astype(np.float32)
    meshz = ndi.map_coordinates(np.where(has_c, B, -1e9), [CY, CX], order=1, mode='nearest').astype(np.float32)
    del CX, CY
    a = Z - SEA
    land = np.clip(a / 6.0, 0, 1)
    relief = np.clip(a, 0, None)
    big = wnoise(xs, ys, SEED, [(700, 1.0), (350, 0.7), (170, 0.45)])
    Z += big * (4 + 0.10 * relief) * land
    del big
    mid = wnoise(xs, ys, SEED + 1, [(90, 1.0), (45, 0.6), (22, 0.35)])
    detail = mid * (0.8 + 0.025 * relief) * land
    del mid
    small = wnoise(xs, ys, SEED + 2, [(10, 1.0), (5, 0.5)])
    detail += small * 0.18 * land
    del small
    Z += detail
    # where the mesh would poke through, use the smooth cover (plus the fine detail, lifted to stay above)
    Z = np.maximum(Z, C + np.abs(detail) * 0.6)
    del detail
    coastn = wnoise(xs, ys, SEED + 3, [(260, 1.0), (120, 0.6), (50, 0.3)])
    Z += coastn * 3.0 * np.exp(-np.abs(Z - SEA) / 8.0) * (meshz < SEA + 15)
    del coastn
    # melt into the backdrop meshes at the strip borders (they continue outside the playable area)
    bx = np.minimum(xs - X0, X0 + (NX - 1) * SQ - xs)
    by = np.minimum(ys - Y0, Y0 + (NY - 1) * SQ - ys)
    t = np.clip(np.minimum(bx[None, :], by[:, None]) / 250.0, 0, 1)
    has = meshz > SEA - 30
    Z = np.where(has, meshz + 0.1 + (Z - meshz - 0.1) * t, Z)
    return Z


def finish_block(Z, y0):
    """Sea floor shelving (needs the land mask, so do it on a padded window) and the north-edge taper."""
    landm = Z > SEA
    dist = ndi.distance_transform_edt(~landm) * SQ
    floor = SEA - np.minimum(2.0 + dist * 0.09, 33.0)
    Z = np.where(landm, Z, np.minimum(Z, np.maximum(floor, SEA - 34)))
    return np.clip(Z, 100.4, 100 + MAXH - 1).astype(np.float32)
