"""Layout of the north coast strip: open coastal highway(s), towns, valley roads to villages, passes, tracks."""
import numpy as np, cv2
from scipy import ndimage as ndi
from islands_cfg import SEA
import roads as R
import layout as LY


def coast_pieces(pl, g, inland, border_clear, min_len):
    m = (pl.D >= inland).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    xmax = g.x0 + (g.Z.shape[1] - 1) * g.sq; ymax = g.y0 + (g.Z.shape[0] - 1) * g.sq
    pieces = []
    for c in cs:
        if cv2.contourArea(c) < 2000:
            continue
        c = c[:, 0, :]
        P = np.c_[c[:, 0], c[:, 1]] * pl.cell + [g.x0, g.y0]
        P = R.resample(P, 10, closed=True)
        P = R.smooth_line(P, 9, closed=True, iters=3)
        P = R.resample(P, 10, closed=True)
        ok = (P[:, 0] > g.x0 + border_clear) & (P[:, 0] < xmax - border_clear) & \
             (P[:, 1] > g.y0 + border_clear) & (P[:, 1] < ymax - border_clear)
        if ok.all():
            pieces.append((P, True))
            continue
        # rotate so the loop starts at a cut, then split into runs of ok points
        k = int(np.argmin(ok))
        P = np.roll(P, -k, 0); ok = np.roll(ok, -k)
        run = []
        for p, o in zip(P, ok):
            if o:
                run.append(p)
            elif run:
                pieces.append((np.array(run), False)); run = []
        if run:
            pieces.append((np.array(run), False))
    return [(P, c) for P, c in pieces if len(P) * 10 >= min_len]


def plan_coast(isl, g):
    rng = np.random.default_rng(isl['seed'] + 1000)
    pl = R.Planner(g)
    out = dict(roads=[], buildings=[], props=[], spawns=[], towns=[], lights=[], signs=[], pads=[])
    pieces = coast_pieces(pl, g, 90.0, 180.0, 1500.0)
    pieces.sort(key=lambda pc: -len(pc[0]))
    coast = []
    for k, (P, closed) in enumerate(pieces):
        r = R.make_road(g, P, 7.0, 'main', '%s_coast%d' % (isl['key'], k), closed=closed, grade=0.11, smooth_m=35)
        T = LY.tangents(r['pts'], closed)
        nrm = np.c_[-T[:, 1], T[:, 0]]
        Dfun = lambda xy: ndi.map_coordinates(pl.D, pl.w2p(xy).T, order=1, mode='nearest')
        flip = Dfun(r['pts'] + nrm * 20) < Dfun(r['pts'] - nrm * 20)
        nrm[flip] *= -1
        r['inland'] = nrm
        coast.append(r)
    out['roads'] += coast
    print('coast pieces', [(len(r['pts']), r['closed']) for r in coast], flush=True)

    # towns along the coast roads
    sl = ndi.uniform_filter(pl.slope, 13)
    occ = LY.Occ(g)
    cost = pl.cost()
    sites_all = []
    for ci, r in enumerate(coast):
        Lr = len(r['pts'])
        s_at = ndi.map_coordinates(sl, pl.w2p(r['pts']).T, order=1)
        h_at = r['z'] - SEA
        score = s_at * 30 + np.clip(h_at - 25, 0, None) * 0.05 + np.clip(4 - h_at, 0, None) * 0.5
        if not r['closed']:
            score[:45] = 99; score[-45:] = 99
        n_t = max(1, int(Lr * 10 / 2800))
        sites = []
        for i in np.argsort(score):
            if score[i] > 50:
                break
            if all(abs(int(i) - j) * 10 > 2000 for j in sites):
                sites.append(int(i))
            if len(sites) == n_t:
                break
        sites.sort()
        sites_all.append(sites)

    # valley roads from towns up to villages, and dirt tracks
    zrel_ok = pl.land & (pl.D > 250) & (sl < 0.15)
    inner = []
    villages = []
    for ci, r in enumerate(coast):
        for ti, i in enumerate(sites_all[ci]):
            start = r['pts'][(i + 25) % len(r['pts'])]
            # candidate village: flattish, 600-1800 m inland, higher than the coast
            P0 = pl.w2p(np.array([start]))[0]
            rr, cc = np.ogrid[:pl.Zp.shape[0], :pl.Zp.shape[1]]
            dd = np.hypot(rr - P0[0], cc - P0[1]) * pl.cell
            cand = np.where(zrel_ok & (dd > 600) & (dd < 1800) & (pl.Zp > SEA + 60), sl + dd / 1e5, 9)
            vr = np.unravel_index(np.argmin(cand), cand.shape)
            if cand[vr] >= 9:
                continue
            vpos = pl.p2w(np.array([vr]))[0]
            if any(np.hypot(*(vpos - v)) < 900 for v in villages):
                continue
            P = pl.route(start, vpos, cost)
            if len(P) < 20:
                continue
            P = R.trim_to_branch(P, r)
            rd = R.make_road(g, P, 6.0, 'main', '%s_valley%d_%d' % (isl['key'], ci, ti), grade=0.13, smooth_m=25)
            R.attach(g, rd, r, at_end=False)
            if LY.trim_dead_end(g, rd, 3.5) and len(rd['pts']) > 30:
                inner.append(rd)
                villages.append(rd['pts'][-1])
    # passes between coast pieces (south coast to the northern bays)
    for a in range(len(coast)):
        for b in range(a + 1, len(coast)):
            A, B = coast[a]['pts'], coast[b]['pts']
            d = np.sqrt(((A[::10, None, :] - B[None, ::10, :]) ** 2).sum(-1))
            ia, ib = np.unravel_index(np.argmin(d), d.shape)
            if d[ia, ib] > 4000 or d[ia, ib] < 300:
                continue
            P = pl.route(A[ia * 10], B[ib * 10], cost)
            P = R.trim_to_branch(R.trim_to_branch(P, coast[a]), coast[b])
            rd = R.make_road(g, P, 6.5, 'main', '%s_pass%d_%d' % (isl['key'], a, b), grade=0.13, smooth_m=28)
            R.attach(g, rd, coast[a]); R.attach(g, rd, coast[b])
            dev = np.abs(rd['z'] - g.height(rd['pts']))
            if dev.max() < 14:
                inner.append(rd)
    # mountain passes across the strip: points of the same coast road that are close in space but far along it
    main = coast[0]
    Pm = main['pts']; nm = len(Pm)
    cand = []
    for i in range(45, nm - 45, 40):
        for j in range(i + 600, nm - 45, 40):
            d = np.hypot(*(Pm[i] - Pm[j]))
            if 1200 < d < 3800:
                cand.append((d, i, j))
    cand.sort()
    passes = []
    for d, i, j in cand:
        if len(passes) >= 5:
            break
        mid = (Pm[i] + Pm[j]) / 2
        if any(np.hypot(*(mid - m)) < 3500 for m in passes):
            continue
        if any(min(abs(i - s), abs(j - s)) < 30 for s in sites_all[0]):
            continue
        P = pl.route(Pm[i], Pm[j], cost)
        P = R.trim_to_branch(P, main)
        if len(P) < 30:
            continue
        rd = R.make_road(g, P, 6.5, 'main', '%s_pass%d' % (isl['key'], len(passes)), grade=0.13, smooth_m=28)
        R.attach(g, rd, main)
        dev = np.abs(rd['z'] - g.height(rd['pts']))
        if dev.max() < 15:
            inner.append(rd)
            passes.append(mid)
    print('passes', len(passes), flush=True)
    dcost = 1.0 + 15.0 * np.clip(pl.slope - 0.06, 0, None) ** 1.4 + 2 * pl.slope
    dcost = np.where(pl.land & (pl.D > 15), dcost, 1e4)
    main = coast[0]
    for k in range(10):
        j = int(rng.integers(45, len(main['pts']) - 45))
        if any(abs(j - s) < 60 for s in sites_all[0]):
            continue
        tgt = main['pts'][j] + main['inland'][j] * rng.uniform(300, 900)
        tr, tc = np.round(pl.w2p(np.array([tgt]))[0]).astype(int)
        if not (0 <= tr < pl.land.shape[0] and 0 <= tc < pl.land.shape[1]) or not pl.land[tr, tc] or pl.D[tr, tc] < 80:
            continue
        P = pl.route(main['pts'][j], tgt, dcost)
        if len(P) > 12:
            rd = R.make_road(g, P, 4.0, 'dirt', '%s_track%d' % (isl['key'], k), grade=0.22, smooth_m=16, drivability=0.5)
            R.attach(g, rd, main, at_end=False)
            if LY.trim_dead_end(g, rd) and len(rd['pts']) > 12:
                inner.append(rd)
    out['roads'] += inner
    for r in out['roads']:
        occ.mark_road(r, 0.9)

    Zt = ndi.gaussian_filter(g.Z, 12.0 / g.sq)
    tcount = 0
    for ci, r in enumerate(coast):
        for i in sites_all[ci]:
            LY.build_town(isl, g, pl, out, occ, r, i, tcount, rng, Zt)
            tcount += 1
    for vi, v in enumerate(villages):
        vroad = [rd for rd in inner if np.hypot(*(rd['pts'][-1] - v)) < 1]
        if vroad:
            build_village_at(isl, g, out, occ, vroad[0], vi, rng, Zt)
    # spawns: a spread-out selection of towns (vanilla Italy has ~10 spawns, keep the list usable)
    allsites = [(ci, i) for ci, r in enumerate(coast) for i in sites_all[ci]]
    pick = allsites if len(allsites) <= 10 else [allsites[int(round(k))] for k in np.linspace(0, len(allsites) - 1, 10)]
    for n_, (ci, i) in enumerate(pick):
        out['spawns'].append(LY.spawn_at(isl, coast[ci], i + 2, 'town%d' % (n_ + 1)))
    for vi, v in enumerate(villages[:4]):
        vroad = [rd for rd in inner if np.hypot(*(rd['pts'][-1] - v)) < 1]
        if vroad:
            out['spawns'].append(LY.spawn_at(isl, vroad[0], len(vroad[0]['pts']) - 4, 'village%d' % (vi + 1)))
    out['town_count'] = tcount
    return out


def build_village_at(isl, g, out, occ, r, vi, rng, Zt):
    n = len(r['pts'])
    u = r['pts'][-1] - r['pts'][-6]
    v = np.array([-u[1], u[0]])
    c = r['pts'][-1]
    name = '%s_village%d' % (isl['key'], vi + 1)
    roads_added = LY.town_grid(isl, g, out, occ, c, u, v, (-60, 140, -120, 120), [r], name, rng, Zt, avoid=[r])
    out['roads'] += roads_added
    for q in roads_added:
        occ.mark_road(q, 0.9)
    a = max(2, n - 30)
    LY.place_row(g, out, occ, r, a, n - 1, 1, rng)
    LY.place_row(g, out, occ, r, a, n - 1, -1, rng)
    LY.street_props(isl, out, r, a, n - 1, rng, spacing=26)
    for q in roads_added:
        m = len(q['pts'])
        LY.place_row(g, out, occ, q, 0, m - 1, 1, rng)
        LY.place_row(g, out, occ, q, 0, m - 1, -1, rng)
        LY.street_props(isl, out, q, 0, m - 1, rng, spacing=26)
