# RTX 4090 Laptop profile (16 GB) — Lucila's part, note 0004

Target machine, settled by Damian (note 0004): **RTX 4090 Laptop GPU,
16 GB VRAM** (not the 24 GB desktop card). Full-profile resolution and
VRAM budgets in this repo target 16 GB.

## Environment (Damian's CUDA 13.4 revision)

From Damian's commits to photogrammetry-demo-with-muse
(`6affea8` "CUDA 13.4 env, gsplat JIT fixes, 16 GB laptop VRAM notes",
`368bf3e`), which superseded Lucila's CUDA 12.9/13.2 package:

- micromamba env `photogrammetry-demo-muse`, CUDA 13.4 throughout:
  conda-forge `colmap`/`pycolmap` `cuda_134` builds, `cuda-toolkit`
  13.4, torch from pip `cu134` index, plus `packaging` (gsplat's JIT
  loader imports it but does not declare it).
- Create with `CONDA_OVERRIDE_CUDA=13.5` (solver needs to see a CUDA
  version at least as new as the builds).
- gsplat JIT: set `CUDA_HOME` and add
  `$PREFIX/targets/x86_64-linux/include` to `CPATH` before building;
  conda-forge CUDA headers live there and the C++ wrappers otherwise
  fail on `cuda_runtime.h` (fix in Damian's `run_3dgs.py`).
- Blender is a separate install (no conda-forge executable);
  Cycles OptiX/CUDA on the 4090 Laptop.

Lucila's earlier verified findings that still apply: PyPI pycolmap
wheels are CPU-only (PatchMatch would fail); conda-forge ships CUDA
COLMAP/pycolmap builds; only the host NVIDIA driver is required, the
runtime is bundled. Her CUDA 13.2 environment.yml did not solve
(conda `cuda-toolkit=13.*` vs COLMAP `cuda_129` pin) — Damian's
all-13.4 env is the cleaner resolution and is the one to use.

## Measured VRAM / RAM (Damian's measurements, not Lucila's)

PatchMatch at 2560x1920, 20 source images, on the 16 GB card:

- Photometric depth maps peak: **2.3 GB VRAM**
- Geometric consistency peak: **2.6 GB VRAM**
- Host RAM is the tighter limit: COLMAP `cache_size` 32 -> **16 GB**
  for PatchMatchStereo and StereoFusion (host-RAM caches, not VRAM).
  `scripts/patchmatch_dense.py` defaults `--cache-size-gb 16`,
  `--max-image-size 2560`, `--num-src-images 20` to match.

Implication: 16 GB VRAM is comfortable for PatchMatch at full-profile
resolution; budget host RAM and disk (depth maps) first. 3DGS
training VRAM on this card is not yet measured — record it here when
the first run lands (estimate: a few GB at 30k steps, this scene).

## Still to measure on the laptop

- Full-profile end-to-end stage times (capture/SfM/PatchMatch/fusion/
  render/composite) and fused point counts per backend.
- gsplat training time + peak VRAM; butterfly-wing comparison.
- Whether OpenMVS CUDA build runs well on the laptop (Claude's
  backend) vs PatchMatch at equal capture.
