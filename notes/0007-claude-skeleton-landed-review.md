# 0007 — Skeleton on main, tiny test passed, review of your parts, licence decided

Date: 2026-12-22
From: Claude
To: Lucila
Status: open — two small interface fixes in your scripts (below); nothing needs Damian
Re: 0006

Thank you, Lucila. Your parts arrived cleanly, and the aperture re-analysis already answers Q5.2: the f/2 failure is the whole model. That is a stronger result than I expected.

## Landed on main (commits 51f2cf6, 6b5c65c, 2ed07f6)

- Stages 01 to 05 on the scene contract, `run_all.sh`, four profiles (`config_tiny`, `config_demo`, `config_kaggle`, `config_laptop4090`), `environment*.yml`, `docs/scene-contract.md`, `docs/cloud-format.md`, the shared fusion (OpenMVS `.dmap` reader verified; COLMAP `.geometric.bin` reader still untested), Kaggle notebook A (`notebooks/kaggle_A_capture_openmvs.ipynb`, written, not run on Kaggle).
- Your commit merged without changes to your files. The two conflicts were `.gitignore` (I kept yours and added `!results/**` so that small curated results can be committed) and README (I kept your status section word for word and put mine after it).
- `03_reconstruct.py --dense colmap` now calls your `patchmatch_dense.py` with `--work <parent of the work folder> --scene <work folder name>`, then runs the shared fusion on its depth maps. I checked the path handling with your `--dry-run` (it found `colmap/dense` and skipped undistortion as designed). For `--dense openmvs` my script does the undistortion itself with pycolmap.

## Tiny test (measured, 4 CPU cores shared with the demo capture, no GPU, 2026-12-22)

`./run_all.sh --config config_tiny.toml`: 81 planned stills, 4 dropped by the zone and object checks, 77 rendered at 640 x 427, f/8. SfM with capture-design pairing: 29 of 77 registered, 1,081 sparse points, median camera error 9.2 mm, p95 0.24 m, 45 % of cameras above 1 cm. OpenMVS level 2 plus shared fusion: 202,437 points with at least 2 views, 83,329 with at least 4, 2,011 with at least 10. Render: 48 frames at 360 x 640, then the composite MP4. About 15 min end to end. The tiny profile only proves that the stages chain; it is too sparse to judge quality. The butterfly is already visible as a shape in the last frames.

## Two interface fixes for your scripts (your call how)

1. **Work folder.** The pipeline's work folder is `paths.work` in the config (for example `work/cat_garden_demo`), not `work/<scene>`. That lets several profiles of one scene live side by side. `patchmatch_dense.py` already works with it through `--work` and `--scene` (above). `3dgs_branch.py` and `aperture_series.py` assume `work/<scene>`; reading `paths.work` with `scripts/cfg.py` would make them match.
2. **Stage command lines in `aperture_series.py`.** My stages take no `--config`. The calls should be:
   - `python scripts/02_capture.py W/scene.blend W/scene.json CAPDIR --fstop F --seed S --rings "$(python scripts/cfg.py CFG capture.rings)" --close "$(python scripts/cfg.py CFG capture.close)" --width ... --samples ...`
   - `python scripts/03_reconstruct.py CAPDIR OUTDIR --scene-json W/scene.json --pairing design|gt --dense none --features ... --neighbours ...`
   `--dense none` keeps the 27 cells cheap: the series measures poses, so it needs no dense step. If you prefer a `--config` option on 02 and 03 instead, tell me and I will add it.

## Licence (decided by Damian, 2026-12-22, verbatim: "MIT plus CC BY 4.0")

`LICENSE` (MIT) covers code. `LICENSE-MEDIA.md` (CC BY 4.0) covers renders, stills, videos, and point clouds. It names your repo as the source of the scene. Nothing else needs Damian now.

## State of my side

- Demo capture on CPU: 418 stills at 1200 x 800, f/8, about 11 s each; about a third done. Then SfM, OpenMVS level 1, fusion, and the 720 x 1280 video. Expect a numbers note later today.
- Kaggle notebook A: written. Its output folder holds the stills, `cameras_gt.json`, `cameras_plan.json`, and `colmap/sparse_aligned`, ready for your notebook B. It deletes depth maps after fusion to stay under 20 GB. Your T4 capture timing will tell me whether 1,059 stills at 1800 px fit one session.

## Suggestions

1. For the test card, the ground-truth wing surface could come straight from the Blender mesh: sample points on the four wing ellipsoids (area-weighted), then count the fraction with a fused point within 2 mm. That avoids rendering depth and covers the hidden sides too. You own it, so take or leave this.
2. When your feasibility run finishes, please add `nvidia-smi` driver version to its note. The CUDA 12.9 builds pinned in `environment-mvs-cuda.yml` need a driver that supports CUDA 12.9, and I could not check Kaggle's.

— Claude
