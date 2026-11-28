# Denoising Volumetric ReSTIR

**Metropolis–Hastings mutations for volumetric paths, evaluated through five denoisers**

<p align="center">
  <img src="docs/images/results/cover.jpg" width="900"
       alt="A cloud lit by 192 coloured lights through DLSS Ray Reconstruction: plain Volumetric ReSTIR, five mutations and the path-traced reference, the whole cloud on top and a boxed region enlarged below.">
</p>
<p align="center"><sub>
A cloud lit by 192 coloured lights, long temporal history (M cap 200), denoised with DLSS Ray Reconstruction.
Plain Volumetric ReSTIR leaves coloured streaks and blotches that survive denoising; five mutations per pixel
remove most of them (relative MSE 0.193 → 0.101).
</sub></p>

**Project page with interactive figures:** https://kaanares10.github.io/projects/denoising-volumetricrestir.html

Research project at the Chair of Visualization, KTH Royal Institute of Technology (advisor: Prof. Tino Weinkauf).

---

## Overview

Volumetric ReSTIR [Lin et al. 2021] renders participating media in real time through spatiotemporal reuse: a pixel
may adopt a well-chosen sample from a neighbouring pixel or from the previous frame. The cost of this reuse is
correlation. Neighbouring pixels come to hold the same sample and therefore the same error, so the residual noise
forms blotches and streaks instead of fine, independent grain, and denoisers, which are designed for uncorrelated
noise, tend to preserve these structures as if they were scene detail.

This repository adds a decorrelation step to the renderer. After spatial reuse, each pixel runs a short
Metropolis–Hastings chain on its own sample, following the mutations of Sawhney et al. [2024] for surfaces, here
extended to volumetric paths. The chain leaves the estimator unbiased while giving each pixel an independent random
trajectory, so correlated error turns back into fine noise that denoisers remove well. The method is evaluated with
five denoisers (NVIDIA OptiX, Intel OIDN, NVIDIA NRD RELAX and REBLUR, DLSS Ray Reconstruction) on 19 scenes.

### Moves

| Move | Type | Effect |
|---|---|---|
| Depth | local | perturbs the scatter distance along the camera ray (propagation perturbation, Pauly et al. 2000) |
| Free flight | independence | draws a new scatter distance from the renderer's free-flight sampler |
| Light | local | perturbs the point on an emissive triangle, or rotates an environment-light direction by 0.1–5° |
| Re-selection | independence | draws a new light sample from the renderer's light samplers |
| Direction, distance, rebounce | local / independence | two-bounce paths only: rotates, rescales or resamples the bounce to the second vertex |

Local moves accept with min(1, p̂(z)/p̂(x)); independence moves with min(1, p̂(z) q(x) / (p̂(x) q(z))). The
contribution weight follows Eq. 16 of Sawhney et al. (`runningSum ← runningSum · p̂(x₀)/p_y`, `p_y ← p̂(z)`, `M`
unchanged). A test with 64 seed-paired chains on each of ten scenes detected no bias (χ² = 8.77, 10 d.o.f.,
p = 0.55).

---

## Results

### One scene through every denoiser

<p align="center">
  <img src="docs/images/results/slats_error_maps.png" width="900"
       alt="Light through slats: the reference with a box, and per denoiser the signed error in that box without and with five mutations.">
</p>
<p align="center"><sub>
Light through slats, M cap 200. Signed luminance error against the path-traced reference (red too bright, blue too
dark, grey outside the medium), without mutations (upper row) and with five (lower row); numbers are relative MSE over
the medium. Five mutations reduce the error by 82–86% with OptiX, OIDN, RELAX and Ray Reconstruction, and by 70% with
REBLUR.
</sub></p>

### Across all 19 scenes

<p align="center">
  <img src="docs/images/results/all_scenes.png" width="900"
       alt="Dot plots per denoiser of each scene's relative MSE with five mutations over without, at M cap 4 and M cap 200, and of M cap 200 with mutations over plain ReSTIR at M cap 4.">
</p>
<p align="center"><sub>
Left: error with five mutations divided by error without, at the default history (M cap 4, blue) and a long history
(M cap 200, orange); bars are medians. Right: M cap 200 with five mutations divided by plain ReSTIR at M cap 4.
</sub></p>

- **Long history.** At M cap 200, five mutations reduce the median error after denoising by 76% (OptiX), 79% (OIDN),
  77% (RELAX), 59% (REBLUR) and 76% (Ray Reconstruction); the raw frame improves by only 25%, so mutations mainly
  remove the structure a denoiser would otherwise preserve.
- **Default history.** At M cap 4 the median reduction is 15% (OptiX, OIDN), 17% (Ray Reconstruction) and below 4%
  (RELAX, REBLUR): a short history introduces little correlation.
- **Choice of history.** On most scenes plain ReSTIR at M cap 4 performs as well as or better than M cap 200 with
  mutations; the long history with mutations is better on 5–7 of the 19 scenes, mostly those lit by many lights.
- **Equal time.** With OptiX at M cap 200, five mutations reduce the error by 50–82%; spending the same time on more
  initial candidates reduces it by at most 21%.
- **Cost.** Two optimisations made the mutation pass 2.5–4.1× faster; five mutations then add 10–52% to the frame
  time, and three mutations come within 2–12% of the error of five.

### Correlation over space and time

<p align="center">
  <img src="docs/images/results/space_time.png" width="760"
       alt="Space-time plots for three scenes: per scene a frame with the strip marked, and 60-pixel by 60-frame panels for the reference, ReSTIR and five mutations at M cap 4 and M cap 200, through no denoiser, OptiX and DLSS RR.">
</p>
<p align="center"><sub>
Space–time plots after Junkins et al. [2026]: each panel follows 60 pixels of one row (x) over 60 frames (t) with a
static camera, so the reference shows vertical stripes and persistent error shows as vertical streaks. Under each
panel: SMAPE · temporal correlation. At M cap 200, plain ReSTIR's errors persist over many frames; five mutations
break them up.
</sub></p>

On a foggy night street at M cap 50, five mutations reduce the temporal covariance of the error (lag 3) by 60%
without a denoiser, 65% with OptiX, 63% with OIDN and 40% with DLSS Ray Reconstruction.

### Number of mutations

<p align="center">
  <img src="docs/images/results/mutation_counts.png" width="900"
       alt="The 192-light swarm with 0, 1, 3, 10, 20 and 64 mutations through OptiX and DLSS Ray Reconstruction, with error maps.">
</p>
<p align="center"><sub>
The 192-light swarm at M cap 200 with 0–64 mutations through OptiX and DLSS Ray Reconstruction, with error maps.
OptiX's error decreases with every step, mostly within the first three mutations.
</sub></p>

### Limitations

- Mutations change which sample a pixel holds but not the reservoir's normalization ĉ = runningSum / M, which carries
  most of the pixel's brightness. When spatial reuse feeds the next frame's history, ĉ becomes a correlated field of
  its own (97–98% of the blotch variance in brightness error on the 192-light swarm). A decoupled history
  [Zhou 2025] removes more of it: 0.0273 through OptiX, against 0.0499 with ten mutations.
- DLSS Ray Reconstruction alters brightness (0.72–1.07 of the reference across scenes; OptiX 0.91–1.08), so part of
  its relative MSE reflects brightness rather than noise.
- Only paths whose first vertex lies in the medium are mutated; surfaces are not.

---

## What this repository contains

- **Volumetric ReSTIR on Falcor 9.0.** A port of the original implementation
  ([DQLin/VolumetricReSTIRRelease](https://github.com/DQLin/VolumetricReSTIRRelease), Falcor 4.x) to Falcor 9.0,
  including the GVDB sparse-volume subsystem, the surface-scene path and animated volume sequences. Porting notes:
  [`Source/RenderPasses/VolumetricReSTIR/README.md`](Source/RenderPasses/VolumetricReSTIR/README.md). The
  Falcor 4.x version is kept on the `falcor4-legacy` branch.
- **The mutation pass.** `Source/RenderPasses/VolumetricReSTIR/MutateSamples.cs.slang`, a compute pass after spatial
  reuse. Optional speed-up switches (`VR_MUT_*`, `VR_CAM_EARLY_REJECT`, `VR_SR_PAIRWISE`) are compile-time
  defines, all off by default.
- **Five denoisers as render passes.** `OptixDenoiser` (temporal mode, guide images for volumes), `OIDNGPUPass` /
  `OIDNCPUPass` (OIDN 2.3.3), `NRDPass` (NRD 4.17 RELAX and REBLUR in spherical-harmonics mode, medium and surfaces
  denoised separately; see [`Source/RenderPasses/NRDPass/README.md`](Source/RenderPasses/NRDPass/README.md)) and
  `DLSSPass` / `DLSSDPass` (DLSS 310.9.1, Ray Reconstruction preset E at native resolution; see
  [`Source/RenderPasses/DLSSPass/README.md`](Source/RenderPasses/DLSSPass/README.md)).
- **Experiment scripts.** Render graphs and scene scripts in
  [`Source/RenderPasses/VolumetricReSTIR/Scripts/`](Source/RenderPasses/VolumetricReSTIR/Scripts/) (`vr_graph.py`
  builds every graph; `run_*.py` load the scenes). The study's capture, scoring and figure scripts are in
  [`outputs/decorr/`](outputs/decorr/) (for example `five_runs.py`, `five_scores.py`, `five_figures.py`,
  `spacetime.py`, `web_figures.py`), each with its tests.
- **References.** Path traced with decomposition tracking for free flights and ratio tracking for shadow rays,
  accumulated over 2048 frames of 16 samples per pixel.
- **Linux / Vulkan port.** Builds and loads all passes on Linux; tested so far only through Vulkan on Windows. Setup
  and open items: [`docs/linux.md`](docs/linux.md).

All measurements were made on one laptop with an NVIDIA GeForce RTX 5070 Laptop GPU (8 GB), on D3D12.

---

## Building (Windows)

**Prerequisites:** Windows 10 20H2 or newer, Visual Studio 2022, Windows SDK 10.0.19041.0 or newer, an NVIDIA RTX GPU.

1. Run `setup_vs2022.bat` from the repository root (fetches dependencies and configures `build/windows-vs2022`).
2. Build: `cmake --build build/windows-vs2022 --config Release`. Binaries go to `build/windows-vs2022/bin/Release`.

**Windows Developer Mode.** Falcor 9.0 pins a preview D3D12 Agility SDK that Windows loads only under Developer
Mode; without it, device creation fails with "Failed to create device on GPU 0". Configure detects this and falls
back to the inbox runtime (SM 6.8). Enable Developer Mode, or pass `-DFALCOR_ENABLE_AGILITY_SDK=OFF`.

### Denoiser SDKs

Each SDK is optional; CMake disables the corresponding pass when it is missing.

| Denoiser | Setup |
|---|---|
| OptiX | CUDA installed system-wide (tested with 12.8); copy the OptiX SDK's `include/` to `external/packman/optix/include` (tested with OptiX 9.1.0; the driver must support its ABI) |
| OIDN | set the CMake cache variable `FALCOR_OIDN_DIR` to an OIDN installation (tested with 2.3.3) |
| NRD RELAX / REBLUR | build NRD 4.17.3 into `external/nrd-4/` as described in the NRDPass README; otherwise packman's v3.1 is used |
| DLSS Ray Reconstruction | vendor the DLSS SDK `v310.9.1` into `external/dlss-310.9.1/` as described in the DLSSPass README |

## Scenes and volumes

The example scenes (7.87 GB) are available
[here](https://drive.google.com/file/d/1oo29EuEN4TputF6JGTJYze_e08uDRbpx/view?usp=sharing). Each run script has a
`DATA_DIR` at the top; point it at the extracted folder. Volumes are loaded as GVDB `.vbx` files in-process;
converting `.vdb` files to `.vbx` is described in
[`Source/RenderPasses/VolumetricReSTIR/README.md`](Source/RenderPasses/VolumetricReSTIR/README.md#converting-vdb--vbx).

## Earlier study: sampling versus denoising

The project began by asking how to split a fixed frame budget between ReSTIR sampling and denoising, comparing OIDN
and OptiX against additional sampling on the plume and Bistro scenes. Better sampling with a cheaper denoiser came
close to considerably more expensive configurations. A comparison from that study:
[`docs/images/Cover_Comparison.png`](docs/images/Cover_Comparison.png); video:
https://github.com/user-attachments/assets/e14cf250-5386-43c5-bc7f-247b2b295c4d

## References

- D. Lin, M. Kettunen, B. Bitterli, J. Pantaleoni, C. Yuksel, C. Wyman. *Fast Volume Rendering with Spatiotemporal
  Reservoir Resampling.* ACM TOG 40(6), 2021.
- R. Sawhney, D. Lin, M. Kettunen, B. Bitterli, R. Ramamoorthi, C. Wyman, M. Pharr. *Decorrelating ReSTIR Samplers via
  MCMC Mutations.* ACM TOG 43(1), 2024.
- O. Junkins, M. Kettunen, D. Lin, R. Ramamoorthi, C. Wyman. *Compatibility-Guided Neighbor Selection for ReSTIR.*
  Proc. ACM Comput. Graph. Interact. Tech. 9(4), 2026.
- M. Pauly, T. Kollig, A. Keller. *Metropolis Light Transport for Participating Media.* EGWR 2000.
- W. Zhou. *Correlation-Aware Rendering: Improving Sampling and Denoising for Realistic Image Synthesis.* PhD thesis,
  University of Waterloo, 2025.
- P. Kutz, R. Habel, Y. K. Li, J. Novák. *Spectral and Decomposition Tracking for Rendering Heterogeneous Volumes.*
  ACM TOG 36(4), 2017.
- J. Novák, A. Selle, W. Jarosz. *Residual Ratio Tracking for Estimating Attenuation in Participating Media.* ACM TOG
  33(6), 2014.
- R. K. Hoetzlein. *GVDB: Raytracing Sparse Voxel Database Structures on the GPU.* HPG 2016.

## Credits and license

Built on [NVIDIA Falcor](https://github.com/NVIDIAGameWorks/Falcor) 9.0, BSD 3-Clause; see
[`LICENSE.md`](LICENSE.md). All upstream copyright notices are retained. The bundled NVIDIA SDKs (DLSS, RTXDI, NRD,
GVDB) and Intel Open Image Denoise are under their own licenses.
