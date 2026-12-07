"""Run lua inside the running test game: gcmd.py 'lua code' or gcmd.py -f file.lua  (prints output)"""
import sys, os, time
CUR = r'D:\BeamNGTest\current'
src = open(sys.argv[2]).read() if sys.argv[1] == '-f' else sys.argv[1]
out = os.path.join(CUR, 'islandout.txt')
if os.path.exists(out): os.remove(out)
open(os.path.join(CUR, 'islandcmd.lua'), 'w').write(src)
t0 = time.time(); timeout = float(os.environ.get('GTIMEOUT', 60))
while time.time() - t0 < timeout:
    if os.path.exists(out):
        s = open(out).read()
        if s.endswith('--end--\n'):
            print(s[:-8]); break
    time.sleep(0.2)
else:
    print('TIMEOUT')
