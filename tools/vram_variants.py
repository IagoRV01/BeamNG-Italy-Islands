"""Make mod variants (zip) from mod/ with parts removed, to attribute VRAM use.

  python tools/vram_variants.py NAME [nocol] [noforest] [noterrain] [nobuild] [nolights] [nodecal]
"""
import sys, os, json, zipfile

name = sys.argv[1]
flags = set(sys.argv[2:])
out = 'target/vram_%s.zip' % name
os.makedirs('target', exist_ok=True)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_STORED) as zf:
    for r, d, fs in os.walk('mod/'):
        for f in fs:
            p = os.path.join(r, f)
            arc = os.path.relpath(p, 'mod/').replace(os.sep, '/')
            if 'nocol' in flags and arc.startswith('levels/italy/art/islands/col_'):
                continue
            if 'noforest' in flags and arc.startswith('levels/italy/forest/'):
                continue
            if 'noterrain' in flags and arc.endswith('.ter'):
                continue
            if arc.endswith('items.level.json') and '/islands_' in arc:
                keep = []
                for l in open(p):
                    o = json.loads(l)
                    c = o['class']; sh = o.get('shapeName', '')
                    if 'nocol' in flags and o.get('annotation') == 'TERRAIN_COLLISION':
                        continue
                    if 'noterrain' in flags and c == 'TerrainBlock':
                        continue
                    if 'nobuild' in flags and c == 'TSStatic' and '/buildings/' in sh:
                        continue
                    if 'nolights' in flags and (c == 'SpotLight' or 'streetlamp' in sh):
                        continue
                    if 'nodecal' in flags and c == 'DecalRoad':
                        continue
                    keep.append(l)
                zf.writestr(arc, ''.join(keep))
                continue
            zf.write(p, arc)
print(out, os.path.getsize(out) // 1e6, 'MB')
