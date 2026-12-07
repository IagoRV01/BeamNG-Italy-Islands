"""Road network of an island: coastal ring road, interior roads (least-slope paths), dirt tracks, town streets.

All geometry is in world metres. A road is a dict:
  pts (n,2), z (n,), width, kind in {'main','street','dirt'}, drivability, name
"""
import numpy as np, cv2
from scipy import ndimage as ndi
from skimage.graph import MCP_Geometric
from islands_cfg import SEA, N

PLAN = 8.0  # planning grid cell (m)


class Grid:
    """World <-> heightmap helpers for one island."""

    def __init__(self, isl, Z):
        self.isl, self.Z = isl, Z
        self.sq = isl['sq']
        self.x0, self.y0 = isl['origin']

    def to_px(self, xy):
        xy = np.asarray(xy, float)
        return (xy - [self.x0, self.y0]) / self.sq

    def to_world(self, px):
        return np.asarray(px, float) * self.sq + [self.x0, self.y0]

    def height(self, xy, Z=None):
        Z = self.Z if Z is None else Z
        p = self.to_px(xy)
        return ndi.map_coordinates(Z, [p[..., 1], p[..., 0]], order=1, mode='nearest')


def resample(pts, step, closed=False):
    P = np.asarray(pts, float)
    if closed:
        P = np.vstack([P, P[:1]])
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    n = max(2, int(round(d[-1] / step)) + 1)
    s = np.linspace(0, d[-1], n)
    out = np.c_[np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])]
    if closed:
        out = out[:-1]
    return out


def smooth_line(P, sigma, closed=False, iters=1):
    P = np.asarray(P, float)
    for _ in range(iters):
        if closed:
            P = ndi.gaussian_filter1d(P, sigma, axis=0, mode='wrap')
        else:
            Q = ndi.gaussian_filter1d(P, sigma, axis=0, mode='nearest')
            # keep end points fixed
            w = np.clip(np.minimum(np.arange(len(P)), np.arange(len(P))[::-1]) / max(sigma * 2, 1), 0, 1)[:, None]
            P = P * (1 - w) + Q * w
    return P


def grade_profile(z, step, max_grade, smooth_m, closed=False):
    """Smooth a terrain profile into a drivable road profile."""
    sig = max(1.0, smooth_m / step)
    z = ndi.gaussian_filter1d(z, sig, mode='wrap' if closed else 'nearest')
    dz = max_grade * step
    for _ in range(3):
        for i in range(1, len(z)):
            z[i] = np.clip(z[i], z[i - 1] - dz, z[i - 1] + dz)
        for i in range(len(z) - 2, -1, -1):
            z[i] = np.clip(z[i], z[i + 1] - dz, z[i + 1] + dz)
        z = ndi.gaussian_filter1d(z, max(1.0, sig / 3), mode='wrap' if closed else 'nearest')
    return z


class Planner:
    def __init__(self, g):
        self.g = g
        Z = g.Z
        f = int(round(PLAN / g.sq))
        self.f = f
        self.Zp = Z[::f, ::f].astype(np.float32)
        self.cell = g.sq * f
        self.land = self.Zp > SEA + 2.5
        lab, n = ndi.label(self.land)
        sizes = ndi.sum(self.land, lab, range(1, n + 1))
        self.land = lab == (1 + int(np.argmax(sizes)))
        pad = 64
        lp = np.pad(self.land, pad, mode='constant', constant_values=False)
        for e in getattr(g, 'open_edges', ''):
            if e == 'n': lp[-pad:, :] = np.pad(self.land[-1:, :], ((0, 0), (pad, pad)), mode='edge')
            if e == 's': lp[:pad, :] = np.pad(self.land[:1, :], ((0, 0), (pad, pad)), mode='edge')
            if e == 'w': lp[:, :pad] = np.pad(self.land[:, :1], ((pad, pad), (0, 0)), mode='edge')
            if e == 'e': lp[:, -pad:] = np.pad(self.land[:, -1:], ((pad, pad), (0, 0)), mode='edge')
        self.D = ndi.distance_transform_edt(lp)[pad:-pad, pad:-pad] * self.cell     # distance inland
        gy, gx = np.gradient(self.Zp, self.cell)
        self.slope = np.hypot(gx, gy)

    def p2w(self, rc):
        rc = np.asarray(rc, float)
        return np.c_[rc[:, 1], rc[:, 0]] * self.cell + [self.g.x0, self.g.y0] + self.cell * 0

    def w2p(self, xy):
        xy = np.asarray(xy, float)
        q = (xy - [self.g.x0, self.g.y0]) / self.cell
        return np.c_[q[..., 1], q[..., 0]]

    def ring(self, inland):
        m = (self.D >= inland).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c = max(cs, key=cv2.contourArea)[:, 0, :]          # (x=col, y=row)
        P = np.c_[c[:, 0], c[:, 1]] * self.cell + [self.g.x0, self.g.y0]
        P = resample(P, 10, closed=True)
        P = smooth_line(P, 9, closed=True, iters=3)
        return resample(P, 10, closed=True)

    def cost(self, avoid=None):
        c = 1.0 + 300.0 * np.clip(self.slope - 0.06, 0, None) ** 2 + 4.0 * self.slope
        c = np.where(self.land & (self.D > 25), c, 1e4)
        if avoid is not None:
            c = c + avoid
        return c

    def route(self, a, b, cost):
        ra = tuple(np.round(self.w2p(np.array([a]))[0]).astype(int))
        rb = tuple(np.round(self.w2p(np.array([b]))[0]).astype(int))
        m = MCP_Geometric(cost, fully_connected=True)
        m.find_costs([ra], [rb])
        path = np.array(m.traceback(rb), float)
        P = np.c_[path[:, 1], path[:, 0]] * self.cell + [self.g.x0, self.g.y0]
        P[0], P[-1] = a, b
        P = resample(P, 8)
        P = smooth_line(P, 4, iters=3)
        return resample(P, 10)


def make_road(g, P, width, kind, name, closed=False, grade=0.09, smooth_m=60, drivability=1.0):
    P = np.asarray(P, float)
    z = grade_profile(g.height(P).astype(float), 10.0, grade, smooth_m, closed)
    return dict(pts=P, z=z, width=width, kind=kind, name=name, closed=closed, drivability=drivability)


def nearest_node(road, xy):
    d = np.hypot(*(road['pts'] - xy).T)
    i = int(np.argmin(d))
    return i, d[i]


def attach(g, road, target, at_start=True, at_end=True):
    """Snap road ends onto the nearest node of target road (exact same position/height) for the AI graph."""
    P, z = road['pts'].copy(), road['z'].copy()
    for end in ([0] if at_start else []) + ([-1] if at_end else []):
        i, d = nearest_node(target, P[end])
        if d < 60:
            P[end] = target['pts'][i]
            # blend heights into the junction
            n = min(len(z), 12)
            idx = np.arange(n) if end == 0 else np.arange(len(z) - 1, len(z) - 1 - n, -1)
            w = np.linspace(1, 0, n)
            dz = target['z'][i] - z[end]
            z[idx] += dz * w
            road.setdefault('joins', []).append((end, target['name'], i))
    road['pts'], road['z'] = P, z
    return road


def trim_to_branch(P, target, clear=14.0):
    """Drop the parts of a route that run alongside `target` road at its start/end (keeps one point to snap)."""
    Q = target['pts']
    d = np.array([np.hypot(*(Q - p).T).min() for p in P])
    far = np.nonzero(d > clear)[0]
    if len(far) < 2:
        return P
    i0 = max(far[0] - 1, 0); i1 = min(far[-1] + 1, len(P) - 1)
    return P[i0:i1 + 1]
