import re, numpy as np, xml.etree.ElementTree as ET
NS={'c':'http://www.collada.org/2005/11/COLLADASchema'}
def load(path):
    t=ET.parse(path); r=t.getroot()
    up=r.find('.//c:asset/c:up_axis',NS); up=up.text if up is not None else 'Y_UP'
    unit=r.find('.//c:asset/c:unit',NS); meter=float(unit.get('meter')) if unit is not None else 1
    geoms={}
    for g in r.findall('.//c:library_geometries/c:geometry',NS):
        mesh=g.find('c:mesh',NS)
        srcs={s.get('id'):s for s in mesh.findall('c:source',NS)}
        vin=mesh.find('c:vertices/c:input[@semantic="POSITION"]',NS)
        sid=vin.get('source')[1:]
        arr=np.array(srcs[sid].find('c:float_array',NS).text.split(),float).reshape(-1,3)
        tris=[]
        for tri in mesh.findall('c:triangles',NS)+mesh.findall('c:polylist',NS):
            inputs=tri.findall('c:input',NS); stride=max(int(i.get('offset')) for i in inputs)+1
            voff=[int(i.get('offset')) for i in inputs if i.get('semantic')=='VERTEX'][0]
            p=np.array(tri.find('c:p',NS).text.split(),int).reshape(-1,stride)[:,voff]
            if tri.tag.endswith('polylist'):
                vc=np.array(tri.find('c:vcount',NS).text.split(),int)
                if (vc!=3).any(): continue
            tris.append(p.reshape(-1,3))
        geoms[g.get('id')]=(arr,np.concatenate(tris) if tris else np.zeros((0,3),int), g.get('name'))
    nodes=[]
    def walk(n,M):
        m=n.find('c:matrix',NS)
        L=np.eye(4)
        if m is not None: L=np.array(m.text.split(),float).reshape(4,4)
        for tr in n.findall('c:translate',NS):
            T=np.eye(4); T[:3,3]=[float(x) for x in tr.text.split()]; L=L@T
        M2=M@L
        for ig in n.findall('c:instance_geometry',NS):
            nodes.append((n.get('name'),ig.get('url')[1:],M2))
        for ch in n.findall('c:node',NS): walk(ch,M2)
    for vs in r.findall('.//c:library_visual_scenes/c:visual_scene',NS):
        for n in vs.findall('c:node',NS): walk(n,np.eye(4))
    return up,meter,geoms,nodes
