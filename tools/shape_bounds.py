# bounds of visible LOD geometry (excluding collision / low LODs) for DAE shapes, cached to out/bounds.json
import dae, json, os, sys, glob, numpy as np, re
out = 'out/bounds.json'
B = json.load(open(out)) if os.path.exists(out) else {}
files = glob.glob('vanilla/levels/italy/art/shapes/**/*.[dD][aA][eE]', recursive=True)
for f in files:
    key = '/levels/italy/art/shapes/' + f.replace(os.sep, '/').split('art/shapes/')[1]
    if key in B: continue
    try:
        up, m, g, nodes = dae.load(f)
    except Exception as e:
        print('fail', f, e); continue
    pts = []
    for name, url, M in nodes:
        ln = (name or '').lower()
        if 'col' in ln or 'bb_' in ln or 'billboard' in ln or 'nulldetail' in ln: continue
        mm = re.search(r'(\d+)$', ln)
        v = g[url][0]
        w = (np.c_[v, np.ones(len(v))] @ M.T)[:, :3] * m
        if up == 'Y_UP': w = w[:, [0, 2, 1]] * [1, -1, 1]
        pts.append(w)
    if not pts: continue
    P = np.concatenate(pts)
    B[key] = [P.min(0).round(2).tolist(), P.max(0).round(2).tolist(), up]
json.dump(B, open(out, 'w'), indent=0)
print(len(B))
