import numpy as np, struct
def load(path):
    b=open(path,'rb').read()
    ver=b[0]; size=struct.unpack('<I',b[1:5])[0]; n=size*size
    h=np.frombuffer(b,dtype='<u2',count=n,offset=5).reshape(size,size)
    lm=np.frombuffer(b,dtype='u1',count=n,offset=5+2*n).reshape(size,size)
    rest=b[5+3*n:]
    return ver,size,h.copy(),lm.copy(),rest

MATS=["groundmodel_asphalt1","Grass2","Grass3","Grass4","Rock","RockyDirt","BeachSand","asphalt","asphalt2","groundmodel_asphalt_old","dirt_loose_dusty","dirt_loose","forest_floor","Grass","marble"]
def save(path,h,lm,mats=MATS):
    size=h.shape[0]
    out=bytearray([9]); out+=struct.pack('<I',size)
    out+=np.ascontiguousarray(h,dtype='<u2').tobytes()
    out+=np.ascontiguousarray(lm,dtype='u1').tobytes()
    out+=struct.pack('<I',len(mats))
    for m in mats:
        b=m.encode(); out+=bytes([len(b)])+b
    open(path,'wb').write(out)
