"""Watch GPU memory while the BeamNG test runs; close the game before the card runs out.

  python tools/vram_guard.py [margin_mb]      (runs until no BeamNG process is left)

Logs peak usage per GPU to debug/vram_log.txt. If any GPU comes within margin_mb of its total, asks the game to
quit through the harness (gcmd shutdown) and kills it 6 s later if it is still there.
"""
import subprocess, sys, time, os

MARGIN = int(sys.argv[1]) if len(sys.argv) > 1 else 700
LOG = os.path.join(os.path.dirname(__file__), '..', 'debug', 'vram_log.txt')
os.makedirs(os.path.dirname(LOG), exist_ok=True)
CMD = r'D:\BeamNGTest\current\islandcmd.lua'


def gpus():
    r = subprocess.run(['nvidia-smi', '--query-gpu=index,memory.total,memory.used', '--format=csv,noheader,nounits'],
                       capture_output=True, text=True).stdout
    return [tuple(int(x) for x in l.split(',')) for l in r.strip().splitlines()]


def running():
    r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq BeamNG.drive.x64.exe', '/NH'], capture_output=True, text=True).stdout
    return 'BeamNG.drive.x64' in r


peak = {}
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
        for i, tot, used in gpus():
            peak[i] = max(peak.get(i, 0), used)
            if alive and used > tot - MARGIN:
                log.write('%.0f GPU%d %d/%d MB -> closing the game\n' % (time.time() - t0, i, used, tot)); log.flush()
                open(CMD, 'w').write('shutdown(0)')
                time.sleep(6)
                subprocess.run(['taskkill', '/F', '/IM', 'BeamNG.drive.x64.exe'], capture_output=True)
        time.sleep(0.5)
    log.write('peak %s\n' % peak)
print('peak', peak)
