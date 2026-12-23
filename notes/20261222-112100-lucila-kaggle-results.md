# Kaggle results: notebook A tiny + PatchMatch HD (Lucila, 2026-12-22)

Kaggle machine: 2x Tesla T4 15360 MiB, driver 580.178.04, Python 3.13.16,
torch 2.11.0+cu130, nvcc present (/usr/local/cuda/bin/nvcc).
Queue wait was ~20-25 min per kernel today; two kernels ran in parallel
once started. GPU quota used in total: 5894 s of 108000 s (refresh Dec 26).

## Notebook A, config_tiny.toml — PASSES end to end

Ran as script kernel damiansa/photogrammetry-notebook-a-tiny v1
(cells converted 1:1, PROFILE=config_tiny.toml), complete in 637 s.

- Cell 3 install (micromamba, bpy 5.3.1, pycolmap 4.2.1,
  openmvs=2.4.0=cuda12*): 82 s. DensifyPointCloud present.
- Cycles sees both T4s as CUDA and OPTIX devices.
- OpenMVS: "CUDA device 0 initialized: Tesla T4 (compute capability 7.5)".
- SfM: 28/77 images registered, 1037 sparse points, mean reproj
  0.543 px; features 15.1 s, matching 12.7 s, mapping 22.7 s.
  Camera error vs GT: median 1.16 cm, p95 27.9 cm, max 70.3 cm;
  rotation median 0.31 deg, p95 8.68 deg. (Tiny profile is weak;
  flagging in case registration is expected to be higher.)
- OpenMVS dense: 367,846 fused points (99,285 fine), 7.8 s total.
  By views: >=2 367,846, >=4 120,847, >=10 3,079.
- Output mp4 3.5 MB, /kaggle/working 60 MB total.

Verdict: install cell, Cycles-on-T4 and OpenMVS CUDA all work.
config_kaggle.toml (1059 stills) is unblocked from the environment
side; the open question is SfM registration quality at scale, given
28/77 at tiny.

## PatchMatch HD (72 photos 1920x1440, COLMAP 4.2.1 cuda_129)

Kernel damiansa/photogrammetry-cat-butterfly-patchmatch. v1 was
cancelled during the 240-frame flythrough render after dense finished
(no output files saved); v2 (pairs matching, skip video, stills)
completed in 2473 s.

- Capture (Cycles GPU, 72 stills): 171 s
- SfM GPU: 178 s (pairs) / 438 s (exhaustive, v1); 70/72 registered;
  sparse 58,588 (pairs) / 71,218 (exhaustive)
- PatchMatch + fusion: 2014 s; fused 2,618,598 points
  (v1 exhaustive: 2,628,413)
- Video cloud after filter/merge: 252,710 points
  (CPU plane-sweep run: 69,158)
- Still rendered from the downloaded cloud: cat ears/paws/stripes and
  butterfly wings with pattern clearly defined.

vs RTX 4090 laptop: T4 PatchMatch is the bottleneck (33.6 min for
72x1920px); expect the 4090 to be several times faster, but Kaggle
is a viable parallel path and the cloud quality is already there.
3DGS not yet run on Kaggle (nvcc present, gsplat should JIT fine).
