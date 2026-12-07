"""Invisible collision meshes for the extra terrains.

BeamNG's physics only keeps ONE extra TerrainBlock (the last one registered); vehicles fall through every other
one. So each extra terrain also gets a TSStatic whose DAE holds a 'Colmesh-1' collision node built from the same
heightfield (Martini RTIN, crack-free inside a tile), one geometry per ground type so tyre grip matches the
terrain layer underneath (ASPHALT on roads, GRASS, DIRT, ROCK, BEACHSAND...).
"""
import os, numpy as np
from pymartini import Martini

# terrain layer index -> vanilla ground model (from levels/italy/art/terrains/main.materials.json)
LAYER_GM = ['ASPHALT', 'GRASS2', 'GRASS3', 'GRASS', 'ROCK', 'ROCKYDIRT', 'BEACHSAND', 'ASPHALT', 'ASPHALT',
            'ASPHALT', 'DIRT', 'DIRT_LOOSE', 'FOREST_FLOOR', 'GRASS', 'ROCK']
GMS = sorted(set(LAYER_GM))
REL = 'levels/italy/art/islands/'
_martini = {}


def mesh_from_grid(Z, lm, sq, err):
    """Z, lm: (2049, 2049) grids (row = y). Returns local vertices (n,3) and {groundmodel: faces}."""
    n = Z.shape[0]
    if n not in _martini:
        _martini[n] = Martini(n)
    tile = _martini[n].create_tile(np.ascontiguousarray(Z, dtype=np.float32))
    v, f = tile.get_mesh(err)
    v = v.reshape(-1, 2).astype(np.int64)          # (x=col, y=row)
    f = f.reshape(-1, 3).astype(np.int64)
    P = np.c_[v[:, 0] * sq, v[:, 1] * sq, Z[v[:, 1], v[:, 0]]].astype(np.float64)
    # orient triangles upward (counter-clockwise seen from +Z)
    a, b, c = P[f[:, 0]], P[f[:, 1]], P[f[:, 2]]
    nz = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    f[nz < 0] = f[nz < 0][:, [0, 2, 1]]
    cen = (v[f[:, 0]] + v[f[:, 1]] + v[f[:, 2]]) // 3
    lay = lm[np.clip(cen[:, 1], 0, n - 1), np.clip(cen[:, 0], 0, n - 1)]
    lay = np.where(lay > 14, 3, lay)
    gm = np.array(LAYER_GM)[lay]
    groups = {g: f[gm == g] for g in GMS if (gm == g).any()}
    return P, groups


def _floats(a):
    return ' '.join('%.3f' % x for x in a.ravel())


def write_dae(path, P, groups):
    geoms, insts = [], []
    for g, F0 in groups.items():
        used, F = np.unique(F0, return_inverse=True)
        F = F.reshape(-1, 3)
        Pg = P[used]
        pos = _floats(Pg)
        gid = 'col_%s' % g
        geoms.append(f'''<geometry id="{gid}" name="{gid}"><mesh>
<source id="{gid}-p"><float_array id="{gid}-pa" count="{Pg.size}">{pos}</float_array>
<technique_common><accessor source="#{gid}-pa" count="{len(Pg)}" stride="3"><param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>
<vertices id="{gid}-v"><input semantic="POSITION" source="#{gid}-p"/></vertices>
<triangles material="m_{g}" count="{len(F)}"><input semantic="VERTEX" source="#{gid}-v" offset="0"/><p>{' '.join(map(str, F.ravel()))}</p></triangles>
</mesh></geometry>''')
        insts.append(f'<instance_geometry url="#{gid}"><bind_material><technique_common><instance_material symbol="m_{g}" target="#isl_col_{g}-mat"/></technique_common></bind_material></instance_geometry>')
    vis_g = GMS[0]
    mats = ''.join(f'<material id="isl_col_{g}-mat" name="isl_col_{g}"><instance_effect url="#isl_col_fx"/></material>' for g in GMS)
    doc = f'''<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
<asset><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>
<library_effects><effect id="isl_col_fx"><profile_COMMON><technique sid="common"><lambert><diffuse><color>0.5 0.5 0.5 1</color></diffuse></lambert></technique></profile_COMMON></effect></library_effects>
<library_materials>{mats}</library_materials>
<library_geometries>
<geometry id="vis" name="vis"><mesh>
<source id="vis-p"><float_array id="vis-pa" count="9">0 0 -60 0.01 0 -60 0 0.01 -60</float_array>
<technique_common><accessor source="#vis-pa" count="3" stride="3"><param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>
<vertices id="vis-v"><input semantic="POSITION" source="#vis-p"/></vertices>
<triangles material="m_{vis_g}" count="1"><input semantic="VERTEX" source="#vis-v" offset="0"/><p>0 1 2</p></triangles>
</mesh></geometry>
{''.join(geoms)}
</library_geometries>
<library_visual_scenes><visual_scene id="Scene" name="Scene">
<node id="base00" name="base00"><matrix>1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>
<node id="start01" name="start01"><matrix>1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>
<node id="isl_col_vis_a2" name="isl_col_vis_a2"><matrix>1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix><instance_geometry url="#vis"><bind_material><technique_common><instance_material symbol="m_{vis_g}" target="#isl_col_{vis_g}-mat"/></technique_common></bind_material></instance_geometry></node>
<node id="Colmesh-1" name="Colmesh-1"><matrix>1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>{''.join(insts)}</node>
</node>
<node id="collision-1" name="collision-1"><matrix>1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix></node>
</node>
</visual_scene></library_visual_scenes>
<scene><instance_visual_scene url="#Scene"/></scene>
</COLLADA>
'''
    open(path, 'w').write(doc)


def materials_json():
    d = {}
    for g in GMS:
        n = 'isl_col_' + g
        d[n] = {'name': n, 'mapTo': n, 'class': 'Material', 'groundType': g, 'annotation': 'NATURE',
                'Stages': [{'baseColorFactor': [0.5, 0.5, 0.5, 1]}, {}, {}, {}], 'translucent': False}
    return d


def pad2049(Z, fill_right=None):
    """(2048,2048) -> (2049,2049): extra column from the neighbour (if given) or replicated, extra row replicated."""
    n = Z.shape[0]
    out = np.empty((n + 1, n + 1), Z.dtype)
    out[:n, :n] = Z
    out[:n, n] = fill_right if fill_right is not None else Z[:, -1]
    out[n, :] = out[n - 1, :]
    return out


def build_tile(root, name, origin, sq, Z2049, lm2049, grp, err=0.15):
    P, groups = mesh_from_grid(Z2049, lm2049, sq, err)
    os.makedirs(root + REL, exist_ok=True)
    fn = 'col_%s.dae' % name
    write_dae(root + REL + fn, P, groups)
    ntri = sum(len(F) for F in groups.values())
    obj = {'name': 'col_' + name, 'class': 'TSStatic', '__parent': grp, 'position': [origin[0], origin[1], 0],
           'shapeName': '/' + REL + fn, 'collisionType': 'Collision Mesh', 'decalType': 'None',
           'isRenderEnabled': False, 'annotation': 'TERRAIN_COLLISION'}
    return obj, ntri
