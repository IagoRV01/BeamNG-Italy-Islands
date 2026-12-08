#!/bin/bash
# vram_run.sh ZIP LABEL : launch the test game with ZIP (+harness) under the VRAM guard, measure at the default
# spawn and at a north-coast town, then quit. Appends results to debug/vram_results.txt
cd "$(dirname "$0")/.."
ZIP=$1; LABEL=$2
C=/d/BeamNGTest/current
python tools/gcmd.py "shutdown(0)" >/dev/null 2>&1; sleep 8
taskkill //F //IM BeamNG.drive.x64.exe >/dev/null 2>&1; sleep 2
rm -f $C/islandready.txt $C/islandcmd.lua
(python tools/vram_guard.py 700 > debug/guard_$LABEL.txt 2>&1 &)
# the launcher refuses every other start after a game exit: retry until the level is up (max 3 tries)
for try in 1 2 3; do
  timeout 150 python tools/run_test.py $ZIP out/zz_harness.zip >/dev/null 2>&1
  for i in $(seq 1 60); do [ -f $C/islandready.txt ] && break; tasklist | grep -qi "BeamNG.drive.x64" || { sleep 5; tasklist | grep -qi "BeamNG.drive.x64" || break; }; sleep 5; done
  [ -f $C/islandready.txt ] && break
  taskkill //F //IM BeamNG.drive.x64.exe >/dev/null 2>&1; taskkill //F //IM BeamNG.drive.exe >/dev/null 2>&1; sleep 5
done
if [ ! -f $C/islandready.txt ]; then echo "$LABEL: level never loaded" >> debug/vram_results.txt; exit 1; fi
sleep 25
A=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 1)
GTIMEOUT=30 python tools/gcmd.py "local v=getPlayerVehicle(0); v:setPositionRotation(5915.1,6192.9,147.5,0,0,0,1); commands.setGameCamera()" >/dev/null
sleep 30
B=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 1)
GTIMEOUT=30 python tools/gcmd.py "local v=getPlayerVehicle(0); v:setPositionRotation(-2484.6,8721.5,156.5,0,0,0,1)" >/dev/null
sleep 30
D=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 1)
PRIV=$(powershell -NoProfile -Command "(Get-Process BeamNG.drive.x64 | Sort-Object WorkingSet64 -Descending | Select-Object -First 1).PrivateMemorySize64/1GB" 2>/dev/null)
echo "$LABEL: spawn=${A}MB northtown2=${B}MB northtown1=${D}MB private=${PRIV}GB" >> debug/vram_results.txt
tail -1 debug/vram_results.txt
