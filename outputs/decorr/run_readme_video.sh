#!/bin/bash
# Videos for the README (user-asked 2026-11-28): consecutive denoised frames of plain ReSTIR and of five mutations at the
# paper's settings (M cap 200, its LOOK, seed ids 0, static camera), 72 frames at spacing 1 after an 800-frame warm-up,
# on scenes where the paper's gain is large: the 192-light swarm through DLSS RR and OptiX, the 48 lanterns through
# OptiX. Written to outputs/decorr/video/<label>/<config>/ for readme_video.py. Log: readme_video.log.
set -u
R=/c/research/Denoising-VolumetricReSTIR
cd "$R" || exit 1
O=outputs/decorr
LOG=$O/readme_video.log
SCRIPT_CP=$(cygpath -w "$R/Source/RenderPasses/VolumetricReSTIR/Scripts/correlation_pose.py")
MOG=./build/windows-vs2022/bin/Release/Mogwai.exe
LOOK="VR_NRD_SPLIT=1 VR_NRD_SH=1 VR_NRD_TAA=1 VR_TAA_LDR=1 VR_NRD_EMISSION=1 VR_NRD_VOLMASK=1 VR_VOL_NORMAL=gradient"
M5="VR_MUTATIONS=5 VR_MUT_AFTER_SPATIAL=1 VR_MUT_STRAT=light,depth,select,flight"
while tasklist 2>/dev/null | grep -qi mogwai; do sleep 30; done
echo "[$(date +%H:%M:%S)] readme video start" >> $LOG
video() {  # label name display [VAR=value...]
    local L=$1 name=$2 disp=$3; shift 3
    local d="$R/$O/video/$L/$name"
    if ls "$d" 2>/dev/null | grep -q "output.*exr"; then echo "video $L/$name: exists" | tee -a $LOG; return 0; fi
    mkdir -p "$d"
    local t0=$SECONDS
    # shellcheck disable=SC2046,SC2086
    ( for v in $(env | grep -o "^VR_[A-Z0-9_]*"); do unset "$v"; done
      env $(python -c "import sys; sys.path.insert(0, '$O'); import five_runs; print(' '.join(five_runs.scene_env('$L')))") VR_DISPLAY=$disp VR_CHAINS=1 VR_PER_CHAIN=72 VR_WARM=800 \
          VR_SPACING=1 VR_IDS=0 VR_MTHRESH=200 $LOOK "$@" VR_OUT_DIR="$(cygpath -m "$d")" VR_TAG=c \
          timeout 3600 $MOG --script "$SCRIPT_CP" > "$d/run.log" 2>&1 )
    echo "video $L/$name: $(ls "$d" | grep -c 'output.*exr') frames, $(grep -c '(Error)' "$d/run.log") errors, $((SECONDS - t0))s" | tee -a $LOG
}
# shellcheck disable=SC2086
video bunnyswarm_d3 rr_m0 960x540 VR_DENOISER=rr
# shellcheck disable=SC2086
video bunnyswarm_d3 rr_m5 960x540 VR_DENOISER=rr $M5
# shellcheck disable=SC2086
video bunnyswarm_d3 optix_m0 960x540 VR_DENOISER=optix
# shellcheck disable=SC2086
video bunnyswarm_d3 optix_m5 960x540 VR_DENOISER=optix $M5
# shellcheck disable=SC2086
video bunnylanterns optix_m0 1280x720 VR_DENOISER=optix
# shellcheck disable=SC2086
video bunnylanterns optix_m5 1280x720 VR_DENOISER=optix $M5
echo "[$(date +%H:%M:%S)] readme video done" >> $LOG
