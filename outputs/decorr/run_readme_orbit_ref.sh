#!/bin/bash
# Path-traced references for run_readme_orbit.sh's orbits (user-asked 2026-11-28: the reference in the README's
# videos): every one of the 240 poses at 2048 samples per pixel (128 frames x 16 spp), at half the videos' width and
# height (the reference is shown as one of three panels, ~400 pixels wide), with orbit_reference.py. 512 spp was
# visibly noisy on the swarm. Written to outputs/decorr/orbit/<label>/ref/. Log: readme_orbit.log.
set -u
R=/c/research/Denoising-VolumetricReSTIR
cd "$R" || exit 1
O=outputs/decorr
LOG=$O/readme_orbit.log
SCRIPT=$(cygpath -w "$R/Source/RenderPasses/VolumetricReSTIR/Scripts/orbit_reference.py")
MOG=./build/windows-vs2022/bin/Release/Mogwai.exe
while tasklist 2>/dev/null | grep -qi mogwai; do sleep 30; done
ref() {  # label display
    local L=$1 disp=$2
    local d="$R/$O/orbit/$L/ref"
    if [ "$(ls "$d" 2>/dev/null | grep -c '\.exr$')" -ge 240 ]; then echo "ref $L: exists" | tee -a $LOG; return 0; fi
    mkdir -p "$d"
    local t0=$SECONDS
    # shellcheck disable=SC2046
    ( for v in $(env | grep -o "^VR_[A-Z0-9_]*"); do unset "$v"; done
      env $(python -c "import sys; sys.path.insert(0, '$O'); import five_runs; print(' '.join(five_runs.scene_env('$L')))") \
          VR_DISPLAY=$disp VR_FRAMES=240 VR_PER_POSE=128 VR_SPP=16 VR_ORBIT_DEG=-90 VR_ORBIT_CENTER=-1,19,1 \
          VR_OUT_DIR="$(cygpath -m "$d")" VR_TAG=r timeout 21600 $MOG --script "$SCRIPT" > "$d/run.log" 2>&1 )
    echo "ref $L: $(ls "$d" | grep -c '\.exr$') frames, $(ls "$d" | grep -c STALL) stalls, $((SECONDS - t0))s" | tee -a $LOG
}
echo "[$(date +%H:%M:%S)] orbit references start" >> $LOG
ref bunnyswarm_d3 480x270
ref bunnylanterns 640x360
echo "[$(date +%H:%M:%S)] orbit references done" >> $LOG
