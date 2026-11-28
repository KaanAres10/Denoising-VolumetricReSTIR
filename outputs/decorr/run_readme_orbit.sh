#!/bin/bash
# Orbit videos for the README (user-asked 2026-11-28: a moving camera, like the README's earlier video): the camera
# sweeps 90 degrees round the bunny cloud's centre (-1, 19, 1) at its own height over 240 frames (8 s at 30 fps),
# after 800 warm-up frames at the start pose; plain ReSTIR and five mutations at the paper's settings (M cap 200, its
# LOOK), capturing the denoiser's HDR output (no tone mapper, no TAA) for readme_video.py --orbit. Scenes: the
# 192-light swarm through DLSS RR and OptiX, the 48 lanterns through OptiX. Written to
# outputs/decorr/orbit/<label>/<config>/. Log: readme_orbit.log.
set -u
R=/c/research/Denoising-VolumetricReSTIR
cd "$R" || exit 1
O=outputs/decorr
LOG=$O/readme_orbit.log
SCRIPT=$(cygpath -w "$R/Source/RenderPasses/VolumetricReSTIR/Scripts/capture_orbit.py")
MOG=./build/windows-vs2022/bin/Release/Mogwai.exe
LOOK="VR_NRD_SPLIT=1 VR_NRD_SH=1 VR_NRD_TAA=1 VR_NRD_EMISSION=1 VR_NRD_VOLMASK=1 VR_VOL_NORMAL=gradient"
ORBIT="VR_FRAMES=240 VR_FRAMERATE=30 VR_WARM=800 VR_ORBIT_DEG=-90 VR_ORBIT_CENTER=-1,19,1 VR_TAA_LDR=0 VR_CAPTURE_DENOISED=1"
M5="VR_MUTATIONS=5 VR_MUT_AFTER_SPATIAL=1 VR_MUT_STRAT=light,depth,select,flight"
while tasklist 2>/dev/null | grep -qi mogwai; do sleep 30; done
echo "[$(date +%H:%M:%S)] readme orbit start" >> $LOG
orbit() {  # label name display [VAR=value...]
    local L=$1 name=$2 disp=$3; shift 3
    local d="$R/$O/orbit/$L/$name"
    if [ "$(ls "$d" 2>/dev/null | grep -c '\.exr$')" -ge 240 ]; then echo "orbit $L/$name: exists" | tee -a $LOG; return 0; fi
    mkdir -p "$d"
    local t0=$SECONDS
    # shellcheck disable=SC2046,SC2086
    ( for v in $(env | grep -o "^VR_[A-Z0-9_]*"); do unset "$v"; done
      env $(python -c "import sys; sys.path.insert(0, '$O'); import five_runs; print(' '.join(five_runs.scene_env('$L')))") \
          VR_DISPLAY=$disp VR_MTHRESH=200 $LOOK $ORBIT "$@" VR_OUT_DIR="$(cygpath -m "$d")" VR_TAG=o \
          timeout 3600 $MOG --script "$SCRIPT" > "$d/run.log" 2>&1 )
    echo "orbit $L/$name: $(ls "$d" | grep -c '\.exr$') frames, $(grep -c '(Error)' "$d/run.log") errors, $((SECONDS - t0))s" | tee -a $LOG
}
# shellcheck disable=SC2086
orbit bunnyswarm_d3 rr_m0 960x540 VR_DENOISER=rr
# shellcheck disable=SC2086
orbit bunnyswarm_d3 rr_m5 960x540 VR_DENOISER=rr $M5
# shellcheck disable=SC2086
orbit bunnyswarm_d3 optix_m0 960x540 VR_DENOISER=optix
# shellcheck disable=SC2086
orbit bunnyswarm_d3 optix_m5 960x540 VR_DENOISER=optix $M5
# shellcheck disable=SC2086
orbit bunnylanterns optix_m0 1280x720 VR_DENOISER=optix
# shellcheck disable=SC2086
orbit bunnylanterns optix_m5 1280x720 VR_DENOISER=optix $M5
echo "[$(date +%H:%M:%S)] readme orbit done" >> $LOG
