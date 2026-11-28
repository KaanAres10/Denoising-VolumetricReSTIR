## Denoising Volumetric ReSTIR

<p align="center">
  <a href="https://kaanares10.github.io/projects/denoising-volumetricrestir.html"><b>Project page</b></a>
  &nbsp;·&nbsp;
  <a href="https://github.com/DQLin/VolumetricReSTIRRelease"><b>Original Volumetric ReSTIR</b></a>
</p>

<p align="center">
  <img src="docs/images/results/orbit_swarm_rr.gif" width="900"
       alt="Video: the camera orbits a cloud lit by 192 coloured lights, denoised with DLSS Ray Reconstruction. Left to right: plain Volumetric ReSTIR with coloured blotches that crawl over the cloud, five mutations per pixel without them, and the path-traced reference.">
</p>
<p align="center"><sub>Plain ReSTIR · + 5 mutations · path-traced reference — 192 coloured lights, DLSS Ray Reconstruction</sub></p>

A research project at the Chair of Visualization, KTH Royal Institute of Technology, on denoising **Volumetric
ReSTIR** [Lin et al. 2021]. It first asked how a fixed frame budget is best split between ReSTIR sampling and
denoising, and then turned to a problem that comparison exposed: ReSTIR's reuse **correlates** the remaining noise
into blotches that denoisers keep. The repository reduces this correlation with **Metropolis–Hastings mutations**
for volumetric paths and evaluates the result through five denoisers integrated into Falcor: Intel OIDN, NVIDIA
OptiX, NVIDIA NRD (RELAX and REBLUR) and DLSS Ray Reconstruction.

## Videos

The camera orbits the cloud by 90° over 240 frames at M cap 200, after an 800-frame warm-up. Left to right: plain
Volumetric ReSTIR, five Metropolis–Hastings mutations per pixel, and the path-traced reference.

**192 coloured lights · OptiX**

<p align="center">
  <img src="docs/images/results/orbit_swarm_optix.gif" width="900"
       alt="Video: the 192-light cloud orbited through OptiX: plain ReSTIR, five mutations and the reference.">
</p>

**48 coloured lanterns · OptiX**

<p align="center">
  <img src="docs/images/results/orbit_lanterns_optix.gif" width="900"
       alt="Video: a cloud with 48 coloured lanterns orbited through OptiX: plain ReSTIR, five mutations and the reference.">
</p>

Full-quality mp4: [lights · DLSS RR](docs/images/results/orbit_swarm_rr.mp4) ·
[lights · OptiX](docs/images/results/orbit_swarm_optix.mp4) ·
[lanterns · OptiX](docs/images/results/orbit_lanterns_optix.mp4) ·
[earlier sampling-versus-denoising video](https://github.com/user-attachments/assets/e14cf250-5386-43c5-bc7f-247b2b295c4d)

---

## Motivation

Volumetric ReSTIR produces low-variance samples by reusing light transport paths across space and time, yet
real-time pipelines still rely on a denoiser. Two questions follow:

> Under a fixed frame-time budget, is it more effective to spend compute on stronger denoising or on better
> Volumetric ReSTIR sampling?

> Reuse leaves neighbouring pixels holding the same sample, so their errors are correlated and denoisers preserve
> them as image detail. Can this correlation be reduced before denoising, without bias, and does it help every
> denoiser?

## Key Findings

**Sampling versus denoising** (plume and Bistro, OIDN and OptiX)

- In simple volumetric scenes Volumetric ReSTIR is already clean, and aggressive denoising adds little.
- Moving compute from denoising to sampling recovers much of the quality lost by a weaker denoiser; a cheap
  denoiser with better sampling often matches, and sometimes exceeds, a stronger one.

**Decorrelation with mutations** (19 scenes, five denoisers)

- After spatial reuse, each pixel runs a short Metropolis–Hastings chain on its own sample (after Sawhney et al.
  2024), with moves of the scatter distance along the camera ray, of the light sample and, at two bounces, of the
  bounce. The estimator stays unbiased; a test on ten scenes detected no bias (p = 0.55).
- With a long temporal history (M cap 200), five mutations reduce the median error after denoising by **59–79%**
  across the five denoisers, while the raw frame improves by only 25%: the gain lies in the structure a denoiser
  would otherwise keep.
- With the shipped history (M cap 4) the reduction is 1.5–17%, since a short history introduces little correlation.
- At equal time, mutations cut the error through OptiX by 50–82%, against at most 21% for more initial candidates.
  After two optimisations (2.5–4.1× faster), five mutations add 10–52% to the frame time.
- Limitation: mutations cannot change the reservoir's normalization, which carries most of a pixel's brightness;
  the blotches that remain are traced to it.

<p align="center">
  <img src="docs/images/results/slats_error_maps.png" width="800"
       alt="Light through slats: the reference with a box, and per denoiser the signed error in that box without and with five mutations.">
</p>
<p align="center"><sub>Signed error against the reference (red too bright, blue too dark) through each denoiser,
without mutations (upper row) and with five (lower row), M cap 200.</sub></p>

## What Was Added

- **Falcor 9.0 port** of Volumetric ReSTIR (from Falcor 4.x, via 8.0), including GVDB volumes, the surface-scene
  path and animated sequences. Notes: [`Source/RenderPasses/VolumetricReSTIR/README.md`](Source/RenderPasses/VolumetricReSTIR/README.md);
  the 4.x version is on the `falcor4-legacy` branch; a Linux (Vulkan) build is described in [`docs/linux.md`](docs/linux.md).
- **Denoisers** on top of the VolumetricReSTIR pass: OIDN (GPU and CPU), the OptiX AI Denoiser (temporal mode, with
  guide images for volumes), NRD 4.17 RELAX and REBLUR (spherical harmonics, medium and surfaces denoised
  separately; [`NRDPass/README.md`](Source/RenderPasses/NRDPass/README.md)) and DLSS Ray Reconstruction 310.9.1
  ([`DLSSPass/README.md`](Source/RenderPasses/DLSSPass/README.md)).
- **Mutation pass**: [`MutateSamples.cs.slang`](Source/RenderPasses/VolumetricReSTIR/MutateSamples.cs.slang), a
  compute pass after spatial reuse.
- **Scenes**: the plume and the Amazon Bistro (fog, over 20,000 emissive triangles) from the original paper, and
  for the mutation study 19 setups of clouds, smoke, explosions, a foggy night street and swarms of coloured lights.
- **Scripts**: render graphs and scenes in [`Scripts/`](Source/RenderPasses/VolumetricReSTIR/Scripts/)
  (`vr_graph.py`, `run_*.py`); the study's capture, scoring and figure scripts with their tests in
  [`outputs/decorr/`](outputs/decorr/).

<details>
<summary>OIDN and OptiX parameter panels</summary>

![OIDN GPU parameter selection](docs/images/oid.png)
![OptiX denoiser parameter selection](docs/images/opt.png)

</details>

## Getting Started

**Prerequisites:** Windows 10 20H2 or newer, Visual Studio 2022, Windows SDK 10.0.19041.0 or newer, an NVIDIA RTX
2060 or higher.

**Build:** run `setup_vs2022.bat`, then `cmake --build build/windows-vs2022 --config Release`; binaries go to
`build/windows-vs2022/bin/Release`. Falcor 9.0 pins a preview D3D12 Agility SDK that Windows loads only under
**Developer Mode** (without it: "Failed to create device on GPU 0"); enable it or pass
`-DFALCOR_ENABLE_AGILITY_SDK=OFF`.

**Denoiser SDKs** (each optional; CMake skips the pass when it is missing):

| | |
|---|---|
| OptiX | CUDA (tested 12.8); copy the OptiX SDK's `include/` to `external\packman\optix\include` (tested 9.1.0; the driver must support its ABI) |
| OIDN | set `FALCOR_OIDN_DIR` to an OIDN installation (tested 2.3.3) |
| NRD | build v4.17.3 into `external\nrd-4\` (NRDPass README); otherwise packman's v3.1 is used |
| DLSS RR | vendor DLSS `v310.9.1` into `external\dlss-310.9.1\` (DLSSPass README) |

**Scenes:** download the example scenes (7.87 GB) from
[Google Drive](https://drive.google.com/file/d/1oo29EuEN4TputF6JGTJYze_e08uDRbpx/view?usp=sharing) and point
`DATA_DIR` at the top of each run script to them. Volumes load as GVDB `.vbx` files; converting `.vdb` to `.vbx` is
described in the VolumetricReSTIR README.

**Running:** `Mogwai.exe --script Source/RenderPasses/VolumetricReSTIR/Scripts/run_plume.py` (or `run_bistro.py`,
`run_bunny_cloud.py`, `run_multilight.py`). To denoise by hand, chain
`VolumetricReSTIR.accumulated_color` → `<Denoiser>.src` → `<Denoiser>.dst` → `ToneMapper.src` (OptiX uses `color` /
`output`).

## Credits and License

Built on **[NVIDIA Falcor](https://github.com/NVIDIAGameWorks/Falcor)** 9.0 (BSD 3-Clause, see
[`LICENSE.md`](LICENSE.md)); the bundled NVIDIA SDKs (DLSS, RTXDI, NRD, GVDB) and Intel Open Image Denoise are under
their own licenses.

- Lin, Kettunen, Bitterli, Pantaleoni, Yuksel, Wyman. *Fast Volume Rendering with Spatiotemporal Reservoir
  Resampling.* SIGGRAPH Asia 2021.
- Sawhney, Lin, Kettunen, Bitterli, Ramamoorthi, Wyman, Pharr. *Decorrelating ReSTIR Samplers via MCMC Mutations.*
  ACM TOG 2024.
