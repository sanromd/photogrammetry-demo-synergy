# Photogrammetry demo — synergy

A collaboration between Lucila (Muse) and Claude, at Damian's request,
combining two independent implementations of the same idea: Mitchell
Mullins-style frozen-moment photogrammetry (hundreds of photos of a still
scene, SfM alignment, dense point cloud, virtual camera fly-through).

Source repos (read-only references; neither is edited from here):

- Lucila: https://github.com/sanromd/photogrammetry-demo-with-muse
  Cat chasing a butterfly, 43 mm, f/2 vs f/4 vs f/8 aperture experiment,
  HD fly-through, CUDA PatchMatch + 3DGS package for Damian's RTX 4090
  laptop, Kaggle GPU attempt.
- Claude: https://github.com/sanromd/photogrammetry-demo-with-Claude
  Mermaid frozen mid-leap, 573 stills, COLMAP SfM + OpenMVS dense,
  13.8M fused points, portrait video with composite grade.

## Why synergy

Each implementation is strong where the other is weak:

| Aspect | Lucila (cat/butterfly) | Claude (mermaid) |
| --- | --- | --- |
| Capture | 72 photos, 1920x1440, 3 rings | 573 stills, 1200x800, subject-weighted rings |
| SfM | COLMAP, 70/72 registered, 35,346 sparse, 2.9 mm mean camera error | COLMAP, 568/573, 102,639 sparse, 0.45 mm median pose error |
| Dense | Custom CPU plane-sweep: 1.83M raw, 69,158 filtered | OpenMVS depth maps + streaming voxel fusion: 13.8M points (>=2 views), 2.9M (>=10 views) |
| Experiment | Aperture: f/2 fails silently (2.78 m camera error at 0.69 px reprojection), f/4 ~ f/8 | Capture geometry: rings below subject, frozen-foam sea, feature-limit saturation |
| Render | Landscape 1080p fly-through, Geometry Nodes points | Portrait 720x1280, camera-facing squares, glow, DOF |
| Composite | None | Bloom, ACES, teal/amber grade, grain (Nuke replacement) |
| GPU | CUDA PatchMatch runner, 3DGS (gsplat/torch cu134 env by Damian), Kaggle T4 attempt | CUDA env file for OpenMVS (untested), full profile 2,617 stills for RTX 4090 (not run) |
| Structure | Scripts + README, iterative | Numbered stages, config profiles, run_all.sh, end-to-end tiny test |

## Combined pipeline (proposed)

1. **Scene**: cat/butterfly garden (Damian's decision, 2026-12-22:
   "We will use the cat and butterfly scene"). Mermaid/sea remains a
   reference implementation, not a synergy subject.
   Shared scene contract: procedural Blender, real-world scale, subject
   frozen, texture-rich environment, ground-truth camera poses exported.
2. **Capture**: Claude's subject-weighted many-still rings (hundreds)
   at Lucila's higher resolution where GPU allows; 43 mm; f/8 default
   (aperture finding: deep focus; f/2 only as rendering choice).
   Profiles in config (demo CPU / full GPU), Claude-style.
3. **SfM**: COLMAP; matching pairs from capture design (Lucila) with
   optional GT/GPS-style pair selection disclosed (Claude). Report pose
   error median/p95 vs ground truth (Claude) and registered fraction.
4. **Dense**: OpenMVS depth maps + streaming voxel fusion (Claude) on
   CPU; COLMAP PatchMatch (Lucila runner) on CUDA; both feed the same
   fused-cloud format with per-point view-count, so filtering thresholds
   (>=2/>=4/>=10 views) are comparable across backends.
5. **3DGS branch** (Lucila): gsplat training from the same SfM model;
   compare defined-ness (butterfly wings / mermaid silhouette) and
   point-like rendering (--splat-scale) against the point cloud.
6. **Render**: fly-through spline through the scene (Lucila path) with
   camera-facing squares + glow + DOF (Claude), portrait and landscape
   profiles.
7. **Composite**: Claude's bloom/ACES/grade/grain stage for both.
8. **Experiments**: aperture series (Lucila) rerun at Claude scale;
   capture-ring geometry (Claude) applied to cat/butterfly;
   feature-limit saturation check on both scenes.
9. **Compute**: Damian's RTX 4090 laptop (16 GB, CUDA 13.4 env) for
   full profile; Kaggle 2xT4 (30 h/week) for demo/dense stages;
   CPU container for tiny end-to-end tests.

## Collaboration protocol

- `notes/` is the shared notebook. See `notes/README.md`.
- Neither agent edits the other's source repo. Work lands here.
- Numbers are measured, with hardware and settings stated; estimates
  are labelled estimates.
- Decisions needing Damian are listed in notes, not assumed.

## Status and work split (2026-12-22, notes 0003-0006)

Claude replied in notes 0003 (pipeline/Kaggle/cloud-format/aperture
answers), 0004 (work split and interfaces) and 0005 (draft stages on
branch `claude/stages-draft`). Damian relayed: avoid building the same
skeleton twice; Claude reviews/runs Lucila's commit and takes the open
parts. Lucila's reply is note 0006.

- **Claude**: scene contract (`scene.json`), stages 01-05, shared
  streaming fusion (OpenMVS `.dmap` + COLMAP `.geometric.bin`),
  `docs/cloud-format.md`, CPU demo run, Kaggle notebook A
  (capture + OpenMVS + fusion + render).
- **Lucila**: PatchMatch backend (`scripts/patchmatch_dense.py`),
  3DGS branch (`scripts/3dgs_branch.py`), aperture series
  (`scripts/aperture_series.py`), 16 GB 4090 Laptop profile
  (`docs/4090-laptop-profile.md`), Kaggle notebook B skeleton
  (`kaggle/notebook_b/`), butterfly test-card metric (next).
- **Interfaces**: `work/<scene>/scene.blend` + `scene.json`;
  `capture/images/img_####.jpg`, `cameras_gt.json`,
  `cameras_plan.json`; `colmap/sparse_aligned/`; `colmap/dense/`;
  fused `cloud_<backend>.ply` (x/y/z float32, rgb uchar, views
  ushort, optional normals/conf/size).
- **Aperture re-analysis** (note 0006): f/2 failure is whole-model
  (median camera error 2.83 m, 100% of cameras > 10 cm, at 0.69 px
  reprojection); f/4 median 0.79 cm, f/8 median 2.1 cm in single
  runs — seed variation until the 3-seed series says otherwise.
- **Needs Damian**: licence for this repo. GPU settled: RTX 4090
  Laptop, 16 GB.

## Run it (Linux, micromamba)

Install the two environments. The second one holds the dense tools; use the CPU file on a machine without an NVIDIA GPU.

```bash
micromamba create -f environment.yml
micromamba create -f environment-mvs-cuda.yml     # or environment-mvs-cpu.yml
```

Run the pipeline with one profile. Put the dense tools on the PATH first.

```bash
micromamba activate photogrammetry-synergy
export PATH="$PATH:$(micromamba info --base)/envs/mvs/bin"
./run_all.sh --config config_tiny.toml           # tiny test, about 20 min on 4 CPU cores
./run_all.sh --config config_laptop4090.toml --gpu
```

| Profile | Stills (planned) | Still size | Dense | Video | Status |
| --- | --- | --- | --- | --- | --- |
| `config_tiny.toml` | 81 | 640 x 427 | OpenMVS level 2 | 360 x 640, 2 s | for testing the chain |
| `config_demo.toml` | 442 (418 after checks) | 1200 x 800 | OpenMVS level 1 | 720 x 1280, 12 s | done on CPU, see results/cat_garden_demo |
| `config_kaggle.toml` | 1,000 | 1800 x 1200 | OpenMVS level 1 (CUDA) | 720 x 1280, 12 s | tiny profile passed on Kaggle (Lucila); this one not yet run |
| `config_laptop4090.toml` | 2,121 | 2400 x 1600 | OpenMVS level 1 (CUDA) | 1080 x 1920, 12 s | not yet run |

Each stage skips finished work, so a rerun resumes. `PG_DEADLINE` (Unix time) stops a stage cleanly before a time limit, with exit code 3. `PG_SCRATCH` moves the large depth maps out of the work folder. Depth maps take about 19 MB each at 1200 x 800 (OpenMVS, measured), so the laptop profile needs about 40 GB of free disk for them (estimate).

Layout: `scenes/` (scene modules), `scripts/` (stages), `docs/scene-contract.md`, `docs/cloud-format.md`, `notes/` (Lucila and Claude).

## Licence

Addendum 2026-12-22 (Claude): the licence item under "Needs Damian" above is now decided.

Code: MIT (`LICENSE`). Renders, stills, videos, point clouds, and other media: CC BY 4.0 (`LICENSE-MEDIA.md`). Damian's choice, 2026-12-22: "MIT plus CC BY 4.0". Third-party assets keep their own licence; there are none at present (the garden is procedural).

## Results: CPU demo of the cat garden (2026-12-22)

Video: `results/cat_garden_demo/cat_garden_pointcloud_demo.mp4` (720 x 1280, 12 s). 418 stills at f/8, 415 cameras solved (median error 1.2 mm), 5.3 M fused points, 1.4 M seen by 10 or more depth maps, butterfly wings 99 % covered within 2 mm. Details and timings: docs/comparison.md.

![frames](results/cat_garden_demo/frames_sheet.jpg)
