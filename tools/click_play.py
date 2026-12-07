import time, sys
sys.path.insert(0, 'tools')
import grab
from pywinauto import Desktop
from pyvda import AppView, VirtualDesktop
for _ in range(30):
    ws = [w for w in Desktop(backend='uia').windows() if 'Lanzador' in w.window_text() or 'Launcher' in w.window_text()]
    if ws:
        bs = [b for b in ws[0].descendants(control_type='Button') if 'Iniciar' in b.window_text() or 'Play' in b.window_text()]
        if bs:
            bs[0].invoke(); print('clicked'); break
    time.sleep(1)
moved = set(); t0 = time.time()
while time.time() - t0 < 60:
    for h, n in grab.find():
        if h not in moved:
            try:
                AppView(h).move(VirtualDesktop(2)); moved.add(h); print('moved', repr(n), flush=True)
            except Exception as e: print(e)
    time.sleep(0.05)
