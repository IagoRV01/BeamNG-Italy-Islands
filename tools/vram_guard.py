"""Watch GPU memory while the BeamNG test runs; close the game before the card runs out.

  python tools/vram_guard.py [margin_mb]      (runs until no BeamNG process is left)

Logs peak usage per GPU to debug/vram_log.txt. If any GPU comes within margin_mb of its total, asks the game to
quit through the harness (gcmd shutdown) and kills it 6 s later if it is still there.
"""
import subprocess, sys, time, os

MARGIN = int(sys.argv[1]) if len(sys.argv) > 1 else 700
COMMIT_MIN = int(os.environ.get("COMMIT_MIN", "1500"))   # close the game below this much free system commit (MB)
LOG = os.path.join(os.path.dirname(__file__), '..', 'debug', 'vram_log.txt')
os.makedirs(os.path.dirname(LOG), exist_ok=True)
CMD = r'D:\BeamNGTest\current\islandcmd.lua'


def gpus():
    r = subprocess.run(['nvidia-smi', '--query-gpu=index,memory.total,memory.used', '--format=csv,noheader,nounits'],
                       capture_output=True, text=True).stdout
    return [tuple(int(x) for x in l.split(',')) for l in r.strip().splitlines()]


def commit_free_mb():
    import ctypes
    class MS(ctypes.Structure):
        _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong), ('ullTotalPhys', ctypes.c_ulonglong),
                    ('ullAvailPhys', ctypes.c_ulonglong), ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                    ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong), ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
    m = MS(); m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPageFile // (1024 * 1024)      # commit headroom


def game_private_mb():
    import ctypes, ctypes.wintypes as W
    r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq BeamNG.drive.x64.exe', '/FO', 'CSV', '/NH'], capture_output=True, text=True).stdout
    best = 0
    class PMC(ctypes.Structure):
        _fields_ = [('cb', W.DWORD), ('PageFaultCount', W.DWORD), ('PeakWorkingSetSize', ctypes.c_size_t),
                    ('WorkingSetSize', ctypes.c_size_t), ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPagedPoolUsage', ctypes.c_size_t), ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaNonPagedPoolUsage', ctypes.c_size_t), ('PagefileUsage', ctypes.c_size_t),
                    ('PeakPagefileUsage', ctypes.c_size_t), ('PrivateUsage', ctypes.c_size_t)]
    for l in r.splitlines():
        if 'BeamNG' not in l:
            continue
        pid = int(l.split('","')[1])
        h = ctypes.windll.kernel32.OpenProcess(0x1000 | 0x0400, False, pid)
        if not h:
            continue
        pmc = PMC(); pmc.cb = ctypes.sizeof(PMC)
        if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
            best = max(best, pmc.PrivateUsage // (1024 * 1024))
        ctypes.windll.kernel32.CloseHandle(h)
    return best


def running():
    r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq BeamNG.drive.x64.exe', '/NH'], capture_output=True, text=True).stdout
    return 'BeamNG.drive.x64' in r


peak = {}
mincommit = 10 ** 9
last_t = 0
seen = False
t0 = time.time()
with open(LOG, 'a') as log:
    log.write('--- guard start %s margin %d\n' % (time.ctime(), MARGIN))
    while True:
        alive = running()
        seen = seen or alive
        if seen and not alive:
            break
        if not seen and time.time() - t0 > 300:
            break
        free_commit = commit_free_mb()
        if alive and free_commit < COMMIT_MIN:
            log.write('%.0f system commit free %d MB -> closing the game\n' % (time.time() - t0, free_commit)); log.flush()
            open(CMD, 'w').write('shutdown(0)')
            time.sleep(6)
            subprocess.run(['taskkill', '/F', '/IM', 'BeamNG.drive.x64.exe'], capture_output=True)
        for i, tot, used in gpus():
            peak[i] = max(peak.get(i, 0), used)
            if alive and used > tot - MARGIN:
                log.write('%.0f GPU%d %d/%d MB -> closing the game\n' % (time.time() - t0, i, used, tot)); log.flush()
                open(CMD, 'w').write('shutdown(0)')
                time.sleep(6)
                subprocess.run(['taskkill', '/F', '/IM', 'BeamNG.drive.x64.exe'], capture_output=True)
        mincommit = min(mincommit, free_commit)
        if alive and time.time() - last_t > 5:
            last_t = time.time()
            g = gpus()
            log.write('t=%4.0f private=%5d MB commitfree=%5d MB gpu1=%5d MB\n' % (
                time.time() - t0, game_private_mb(), free_commit, g[1][2] if len(g) > 1 else -1)); log.flush()
        time.sleep(0.5)
    log.write('peak %s, min commit free %d MB\n' % (peak, mincommit))
print('peak', peak)
