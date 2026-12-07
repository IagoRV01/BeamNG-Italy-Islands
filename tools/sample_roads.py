import json,glob,os
seen=set()
for f in glob.glob('main/**/items.level.json',recursive=True):
    f=f.replace(os.sep,'/')
    for l in open(f):
        o=json.loads(l)
        if o['class']=='DecalRoad':
            k=o.get('material')
            if k in seen: continue
            seen.add(k)
            o2=dict(o); o2['nodes']=o['nodes'][:2]; o2['n']=len(o['nodes'])
            print(f.split('MissionGroup/')[1][:40], json.dumps(o2)[:500])
