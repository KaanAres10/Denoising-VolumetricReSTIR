## Denoising Volumetric ReSTIR

<p align="center">
  <img
    src="docs/images/Cover_Comparison.png"
    alt="Comparison of Volumetric ReSTIR on different denoiser: no denoiser (BASE), OIDN, OptiX, Reference"
    width="800">
</p>

This repository has been extended as part of a research project at the Chair of Visualization, KTH Royal Institute
of Technology, on denoising **Volumetric ReSTIR**. It first investigated the trade-off between **denoising strength**
and **additional Volumetric ReSTIR sampling** under a **fixed compute budget**, and then the **correlation** that
ReSTIR's reuse leaves in the noise, which it reduces with **Metropolis–Hastings mutations** for volumetric paths.

The work builds on the original implementation of **Volumetric ReSTIR** by Lin et al. (2021) and integrates five
denoisers into the Falcor pipeline for systematic evaluation: Intel Open Image Denoise (OIDN), the NVIDIA OptiX
Denoiser, NVIDIA NRD (RELAX and REBLUR) and DLSS Ray Reconstruction.

The original Volumetric ReSTIR implementation can be found at:
https://github.com/DQLin/VolumetricReSTIRRelease

Project page: https://kaanares10.github.io/projects/denoising-volumetricrestir.html

> **Now ported to Falcor 9.0.** This codebase originally targeted Falcor 4.x, was ported to
> **Falcor 8.0**, and now runs on **Falcor 9.0** -- including the GVDB sparse-volume subsystem, the
> surface-scene path, the animated volume sequences and all the denoisers. The algorithm and shaders
> are preserved; the host/engine glue was rewritten for the 8.0 API, and 9.0 needed only a handful of
> changes on top. The Falcor 4.x version is preserved on the `falcor4-legacy` branch. Detailed
> porting notes are in
> [`Source/RenderPasses/VolumetricReSTIR/README.md`](Source/RenderPasses/VolumetricReSTIR/README.md).
> A Linux (Vulkan) build is described in [`docs/linux.md`](docs/linux.md).
>
> **Windows Developer Mode.** Falcor 9.0 pins a *preview* D3D12 Agility SDK, which Windows loads only
> under Developer Mode; without it D3D12 will not create a device at all, and the only symptom is
> "Failed to create device on GPU 0". Configure detects this and disables the SDK, falling back to the
> inbox runtime (SM 6.8 rather than SM 6.9). Enable Developer Mode, or pass
> `-DFALCOR_ENABLE_AGILITY_SDK=OFF`, to choose deliberately.

---

## Video

Consecutive denoised frames (OptiX, M cap 200, spatial reuse radius 30) of plain Volumetric ReSTIR next to the same renderer with
five mutations per pixel: the blotches that crawl from frame to frame on the left turn into fine noise on the right.

<p align="center">
  <img src="docs/images/results/cathedral_restir_vs_mutations.gif" width="900"
       alt="Side-by-side video of a cloud with god rays: plain ReSTIR with OptiX on the left, five mutations on the right.">
</p>

([mp4](docs/images/results/cathedral_restir_vs_mutations.mp4)) The earlier video comparing Volumetric ReSTIR with
different denoisers:

https://github.com/user-attachments/assets/e14cf250-5386-43c5-bc7f-247b2b295c4d

## Motivation

Volumetric ReSTIR already produces low-variance samples by reusing light transport paths across space and time. In practice, however, real-time volumetric rendering pipelines often rely on denoising to further suppress noise.

This raises a key research question:

> Under a fixed frame-time budget, is it more effective to spend compute on stronger denoising, or to allocate that budget to improved Volumetric ReSTIR sampling?

To answer this, we extended the original codebase with multiple denoising configurations and performed controlled comparisons across different scenes and camera motions.

The reuse that makes Volumetric ReSTIR efficient also has a cost: neighbouring pixels end up holding the same
sample, so their errors are correlated and the noise forms blotches rather than fine grain. Denoisers are designed
for uncorrelated noise and tend to keep such blotches as image detail. This raised a second question:

> Can the correlation be reduced before denoising without biasing the image, and does this help every denoiser?

---

## Key Findings (Summary)

**Sampling versus denoising**

- Denoisers significantly reduce perceptual error, especially in complex scenes.
- In simple volumetric scenes, Volumetric ReSTIR already produces clean samples, making aggressive denoising less beneficial.
- Reallocating compute from denoising to sampling can recover much of the quality lost by weaker denoising.
- Low-quality denoising combined with improved sampling often matches and sometimes exceeds the quality of high-quality denoisers.
- Selecting the strongest denoiser is **not always optimal**; best results come from balancing sample quality and denoiser strength.

**Metropolis–Hastings mutations** (19 scenes, five denoisers)

- With a long temporal history (M cap 200), five mutations per pixel reduce the median error after denoising by
  59–79% across the denoisers, while the raw frame improves by only 25%: mutations mainly remove the structure a
  denoiser would otherwise keep.
- With the shipped history (M cap 4) the median reduction is 1.5–17%, since a short history introduces little
  correlation; there, plain ReSTIR is as good as or better than the long history with mutations on most scenes.
- At equal time, five mutations cut the error through OptiX by 50–82%, whereas more initial candidates cut it by at
  most 21%. After two optimisations (2.5–4.1× faster), five mutations add 10–52% to the frame time.
- A bias test on ten scenes detected no bias (p = 0.55).
- Limitation: mutations cannot change the reservoir's normalization, which carries most of a pixel's brightness;
  the blotches that remain are traced to it.

<p align="center">
  <img src="docs/images/results/slats_error_maps.png" width="800"
       alt="Light through slats: the reference with a box, and per denoiser the signed error in that box without and with five mutations.">
</p>
<p align="center"><sub>Signed error against the path-traced reference (red too bright, blue too dark) through each
denoiser, without mutations (upper row) and with five (lower row), M cap 200.</sub></p>

## What Was Added

### Denoiser Integrations

The following denoisers were integrated **on top of the VolumetricReSTIR render pass**:

- **Intel Open Image Denoise (OIDN) – GPU**
- **Intel Open Image Denoise (OIDN) – CPU**
- **NVIDIA OptiX AI Denoiser**, in its temporal mode with guide images made for volumes
- **NVIDIA NRD 4.17 – RELAX and REBLUR**, in spherical-harmonics mode, with the medium and the surfaces denoised
  separately (see [`Source/RenderPasses/NRDPass/README.md`](Source/RenderPasses/NRDPass/README.md))
- **NVIDIA DLSS Ray Reconstruction** (DLSS 310.9.1) at native resolution
  (see [`Source/RenderPasses/DLSSPass/README.md`](Source/RenderPasses/DLSSPass/README.md))

### Metropolis–Hastings Mutations

`Source/RenderPasses/VolumetricReSTIR/MutateSamples.cs.slang` adds a mutation pass after spatial reuse, following
Sawhney et al. (2024) and extending their mutations to volumetric paths: moves of the scatter distance along the
camera ray (depth, free flight), of the light sample (light step, re-selection) and, for two bounces, of the bounce
itself (direction, distance, rebounce).

---

### Scene Configurations

Two canonical scenes were used, following the original Volumetric ReSTIR paper:

- **Simple Scene (Plume)**  
  A single volumetric plume illuminated by an environment map.  
  This setup isolates denoiser behavior in participating media without surface occlusions.

- **Complex Scene (Amazon Bistro)**  
  A geometrically dense environment populated with fog and over **20,000 emissive triangles**, introducing complex visibility, occlusion, and lighting interactions.

The mutation study uses 19 setups: clouds, smoke and explosions lit by spot, panel and environment lights, a
foggy night street, and swarms of many coloured lights, at one and two bounces.

---

## OIDN (GPU) – Parameter Selection

The screenshot below shows the **OIDN GPU denoiser configuration** in Falcor, including the available quality presets and auxiliary input options, .etc.

![OIDN GPU parameter selection](docs/images/oid.png)

---

## OptiX Denoiser – Parameter Selection

The screenshot below shows the **OptiX denoiser configuration** in Falcor, including blend factors and HDR/LDR mode, .etc.

![OptiX denoiser parameter selection](docs/images/opt.png)

## Scripts

All scripts used to reproduce the experiments can be found in
**[`Source/RenderPasses/VolumetricReSTIR/Scripts/`](Source/RenderPasses/VolumetricReSTIR/Scripts/)**.

| Script | Scene |
|---|---|
| `run_bunny_cloud.py` | static `bunny_cloud` volume |
| `run_plume.py` | animated `fire115` plume sequence |
| `run_multilight.py` | volume lit by multiple analytic lights |
| `run_bistro.py` | Bistro surface scene + smoke plume + many emissive lights |

`vr_graph.py` builds the render graphs, including every denoiser. To denoise by hand, chain a denoiser between the
pass and the tone mapper:
`VolumetricReSTIR.accumulated_color` → `<Denoiser>.src` → `<Denoiser>.dst` → `ToneMapper.src`
(the OptiX pass uses `color` / `output` instead of `src` / `dst`).

The mutation study's capture, scoring and figure scripts are in [`outputs/decorr/`](outputs/decorr/)
(`five_runs.py`, `five_scores.py`, `five_figures.py`, `spacetime.py`), each with its tests.

## Prerequisites

- **Windows 10** version 20H2 or newer
- **Visual Studio 2022**
- **Microsoft Windows SDK** 10.0.19041.0 or newer  
  https://developer.microsoft.com/en-us/windows/downloads/sdk-archive
- **NVIDIA RTX 2060** or higher

## How to Compile

Falcor 9.0 uses CMake rather than a checked-in solution:

1. Run `setup_vs2022.bat` from the repository root
2. Open the generated solution in `build/windows-vs2022`, or build from the command line with
   `cmake --build build/windows-vs2022 --config Release`
3. Binaries are written to `build/windows-vs2022/bin/Release`

## Fetch Example Scenes

Download the example scenes (**7.87 GB**) from the following link:

https://drive.google.com/file/d/1oo29EuEN4TputF6JGTJYze_e08uDRbpx/view?usp=sharing

Each run script has a `DATA_DIR` at the top — point it at the folder you extracted the scenes to.

### Volumes

Volumes are loaded as GVDB `.vbx` files directly inside Falcor (the `GVDBBake` step of the 8.0 port is no longer
needed). On first load the loader writes a node cache (`*_nodes.bin`) next to each `.vbx`. Converting `.vdb` files
to `.vbx` with `gImportVDB` is described in
[`Source/RenderPasses/VolumetricReSTIR/README.md`](Source/RenderPasses/VolumetricReSTIR/README.md).

## To Use the Denoisers

The denoisers require external SDKs. Under Falcor 9.0 they are located as follows:

- **CUDA** — installed system-wide and detected by CMake (tested with CUDA 12.8).
- **OptiX** — copy the SDK's `include/` folder into `external\packman\optix\`, so that
  `external\packman\optix\include\optix.h` exists (tested with **OptiX SDK 9.1.0**).
- **Intel Open Image Denoise (OIDN)** — set the `FALCOR_OIDN_DIR` CMake cache variable to your OIDN
  installation directory (tested with **OIDN v2.3.3**).
- **NRD** — v4.17.3 is built from source into `external\nrd-4\` (see the NRDPass README); without it, packman's
  v3.1 is used.
- **DLSS Ray Reconstruction** — the DLSS SDK `v310.9.1` is vendored into `external\dlss-310.9.1\` (see the
  DLSSPass README).

Each is gated in CMake (`FALCOR_HAS_CUDA`, `FALCOR_HAS_OPTIX`, `FALCOR_HAS_OIDN`, `FALCOR_HAS_NRD4`,
`FALCOR_HAS_DLSSD`); the project builds without them, just without those passes.

> **Note on OptiX versions:** the SDK and the GPU driver must agree on the OptiX ABI
> (8.1 → 93, 9.0 → 105, 9.1 → 118). A driver older than the SDK fails at `optixInit()` with
> `OPTIX_ERROR_UNSUPPORTED_ABI_VERSION`. OptiX 9.1 was validated on driver 610.74.

## Credits and License

Built on **[NVIDIA Falcor](https://github.com/NVIDIAGameWorks/Falcor)** 9.0, licensed under the
BSD 3-Clause license — see [`LICENSE.md`](LICENSE.md); all upstream copyright notices are retained.
The bundled NVIDIA RTX SDKs (DLSS, RTXDI, NRD) are under their own licenses, also covered there.

- **Volumetric ReSTIR**: *Fast Volume Rendering with Spatiotemporal Reservoir Resampling*,
  Lin, Kettunen, Bitterli, Pantaleoni, Yuksel, Wyman — SIGGRAPH Asia 2021.
- **ReSTIR mutations**: *Decorrelating ReSTIR Samplers via MCMC Mutations*, Sawhney, Lin, Kettunen, Bitterli,
  Ramamoorthi, Wyman, Pharr — ACM TOG 2024.
- Volumes use **NVIDIA GVDB Voxels**; denoising uses the **OptiX AI denoiser**,
  **[Intel Open Image Denoise](https://www.openimagedenoise.org/)**, **NVIDIA NRD** and **DLSS Ray Reconstruction**.
