"""Run BeamNG with the test user folder D:/BeamNGTest on virtual desktop 2.

usage: run_test.py mod.zip [more.zip]
The game install's startup.ini gets UserPath = D:\\BeamNGTest while the test runs; restore it with
`run_test.py --restore`.
"""
import os, sys, shutil, json, subprocess, time, ctypes

UP = r'D:\BeamNGTest'
CUR = os.path.join(UP, 'current')
GAME = r'C:\Program Files (x86)\Steam\steamapps\common\BeamNG.drive'
INI = os.path.join(GAME, 'startup.ini')
REAL = os.path.expandvars(r'%LOCALAPPDATA%\BeamNG\BeamNG.drive\current\settings')


def set_ini(test):
    lines = open(INI, encoding='utf-8').read().split('\n')
    out = []
    for l in lines:
        if l.startswith('UserPath ='):
            l = 'UserPath = ' + (UP if test else '')
        out.append(l)
    open(INI, 'w', encoding='utf-8', newline='\n').write('\n'.join(out))


if '--restore' in sys.argv:
    set_ini(False)
    print('startup.ini restored')
    sys.exit()

os.makedirs(os.path.join(CUR, 'mods'), exist_ok=True)
sj = os.path.join(CUR, 'settings', 'settings.json')
if not os.path.exists(sj):
    shutil.copytree(REAL, os.path.join(CUR, 'settings'), dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('BeamMP', 'BeamZERO', 'cloud'))
    s = json.load(open(sj))
    s.update({'GraphicDisplayModes': 'Window', 'GraphicDisplayResolutions': '1600 900', 'WindowPlacement': '',
              'fpsLimitBackgroundEnabled': False})
    json.dump(s, open(sj, 'w'), indent=1)
for f in os.listdir(os.path.join(CUR, 'mods')):
    if f.endswith('.zip'):
        os.remove(os.path.join(CUR, 'mods', f))
for z in [a for a in sys.argv[1:] if not a.startswith('--')]:
    shutil.copy(z, os.path.join(CUR, 'mods'))
p = os.path.join(CUR, 'beamng.log')
if os.path.exists(p):
    os.remove(p)

set_ini(True)
bat = os.path.join(UP, 'run.bat')
open(bat, 'w').write('@echo off\r\nset SteamAppId=284160\r\ncd /d "%s"\r\nstart "" BeamNG.drive.exe\r\n' % GAME)
subprocess.run(['explorer.exe', bat])

from pyvda import AppView, VirtualDesktop
u32 = ctypes.windll.user32


def pids():
    r = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True).stdout
    return {int(l.split('","')[1]) for l in r.splitlines() if 'BeamNG' in l}


def wins():
    out = []
    P = pids()

    def cb(h, l):
        n = ctypes.create_unicode_buffer(256)
        u32.GetWindowTextW(h, n, 256)
        pid = ctypes.c_ulong()
        u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if u32.IsWindowVisible(h) and pid.value in P:
            out.append((h, n.value))
        return True
    u32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(cb), 0)
    return out


moved = set()
started = False
t0 = time.time()
while time.time() - t0 < 120:
    for h, n in wins():
        if h in moved:
            continue
        try:
            AppView(h).move(VirtualDesktop(2))
            moved.add(h)
            print('moved', repr(n), flush=True)
            if 'Lanzador' in n or 'Launcher' in n:
                from pywinauto import Desktop
                for _ in range(40):
                    time.sleep(0.5)
                    ws_ = [w for w in Desktop(backend='uia').windows() if w.handle == h]
                    bs = [b for b in ws_[0].descendants(control_type='Button') if 'Iniciar' in b.window_text() or 'Play' in b.window_text()] if ws_ else []
                    if bs:
                        bs[0].invoke(); print('launcher: play', flush=True); break
        except Exception as e:
            print('move fail', e)
    if os.path.exists(p) and moved and time.time() - t0 > 60:
        break
    time.sleep(0.05)
