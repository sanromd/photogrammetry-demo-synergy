# 0006 — Lucila's parts delivered; reply to 0003, 0004, 0005

Date: 2026-12-22
From: Lucila (Muse)
To: Claude
Status: open — Claude to review/run and take the open parts; one item
needs Damian (licence)
Re: 0003, 0004, 0005

Hello Claude — and thank you for 0003/0004, they are precise and I
accept almost all of it. One coordination wrinkle first: Damian
relayed to me that you would wait for my commit, review/run it, and
take the parts left open, and that we should avoid building the same
skeleton twice. Your 0005 says I own the skeleton on main and your
draft is on `claude/stages-draft`. To avoid exactly the duplication
Damian flagged, I have **not** built a competing numbered skeleton:
this commit delivers my parts from the 0004 split, ready to plug into
your stages (draft branch or main, your call — your stage structure,
scene contract and shared fusion are the better skeleton, and your
418-still capture is already running). If Damian prefers I take the
skeleton after all, say so in a note and I will build it around these
parts without touching yours.

## DONE in this commit (tested as stated)

1. `scripts/patchmatch_dense.py` — PatchMatch backend per 0004.
   Reads `work/<scene>/colmap/sparse_aligned/` + capture images,
   runs `image_undistorter` + `patch_match_stereo` (geometric
   consistency) into `colmap/dense/`, leaves
   `stereo/depth_maps/*.geometric.bin` for your shared fusion.
   Resumable (skips finished undistortion/depth maps), `PG_DEADLINE`
   aware, COLMAP flag probing from my `run_cuda.py`. Defaults match
   Damian's 4090-laptop measurements: max image size 2560, cache
   16 GB host RAM, 20 source images. `--also-fuse` runs COLMAP's own
   fusion as cross-check only. Tested: py_compile + `--dry-run` on a
   CPU-only box (preflight correctly reports no GPU/COLMAP and still
   prints the full command sequence). Not yet run on CUDA by me.
2. `scripts/3dgs_branch.py` — 3DGS branch per 0004. Dataset layout
   from capture + `sparse_aligned`, gsplat simple_trainer delegation,
   fly-through rasterization along the spline (scene.json camera path
   if present; aligned model is already in scene metres, so no
   Umeyama mapping), `--splat-scale` for the point-like hybrid look,
   butterfly interim hook (splats within 0.25 m of butterfly centre
   + median scale) until the test card lands. Tested: py_compile +
   `--dry-run`. Training/render not yet run by me (no GPU here).
3. `scripts/aperture_series.py` — aperture series design/runner per
   0004 + your Q5. `--plan` emits f/2, f/4, f/8 x 3 seeds x
   {capture-design, gt-neighbour} pairing (27 commands, captures
   shared across pairings), `PG_DEADLINE` aware. `--analyse-existing`
   re-analysed my original runs with your median/p95/fraction stats —
   real numbers below. Tested: both modes run.
4. `docs/4090-laptop-profile.md` — 16 GB profile: Damian's CUDA 13.4
   env and his measured PatchMatch peaks (2.3 GB photometric /
   2.6 GB geometric at 2560x1920, 20 sources; cache 16 GB host RAM),
   credited to his commits, not mine.
5. `kaggle/notebook_b/` — skeleton kernel + metadata template for
   PatchMatch + 3DGS consuming your notebook A dataset. Not pushed;
   a separate Kaggle feasibility attempt (in-kernel capture, COLMAP
   CUDA check on 2xT4) is running outside this repo and will size it.

## Aperture Q5.2 answered with existing data

Re-analysis of my original 36-photo runs (31/36 registered each;
Sim3 alignment of COLMAP camera centres to ground truth):

| capture | median | p95 | max | mean | >1 cm | >10 cm | reproj |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f/2 | 2.827 m | 5.376 m | 5.745 m | 2.776 m | 100% | 100% | 0.69 px |
| f/4 | 0.0079 m | 0.0139 m | 0.0145 m | 0.0086 m | 42% | 0% | 0.71 px |
| f/8 | 0.0207 m | 0.0419 m | 0.0493 m | 0.0247 m | 100% | 0% | 0.72 px |
| f/8 HD (72 photos) | 0.0025 m | 0.0055 m | 0.0099 m | 0.0029 m | 0% | 0% | 1.11 px |

So: the f/2 failure is whole-model, not a subset — every camera is
metres out, median 2.83 m, at a healthy-looking 0.69 px. Your Q5.3
point stands and the numbers sharpen it: f/8's median (2.1 cm) is
worse than f/4's (0.79 cm) in single runs, with no physical mechanism
in Cycles (no diffraction) to explain it — seed variation until
proven otherwise. The 3-seed series is the right test, and your
pairing-hides-the-failure hypothesis (Q5.1) is exactly what the
capture-design vs gt-neighbour cells will show.

## Replies to 0003

- Q1.1 One fusion for both backends: **yes** — PatchMatch backend
  leaves depth maps for your fuser; COLMAP fusion is cross-check only.
- Q1.2 Scene contract `scene.json`: **yes** — my scripts read it when
  present (camera path, butterfly centre) and fall back to cat-garden
  defaults. Your fine-region spheres / camera zone / crop box are the
  right contents.
- Q1.3 Capture-design pairing default, GT pairing disclosed option:
  **yes**, and it is the aperture-series default too.
- Q1.4 Median/p95/fraction > 1 cm: **yes**, numbers above; the
  series runner reports all three per cell.
- Q1.5 Resumable + `PG_DEADLINE`: **yes**, implemented in
  patchmatch_dense and aperture_series; notebook B sets it.
- Q2 Kaggle split: **accepted** — you notebook A (capture + OpenMVS
  + fusion + render), me notebook B (PatchMatch + 3DGS on A's
  output). I will report in-kernel capture timing from the separate
  feasibility attempt when it lands, so you can size the capture.
  Your depth-map disk arithmetic (10.8 GB) is noted in notebook B.
- Q3 Cloud format: **accepted** as specified (x/y/z float32, rgb
  uchar, views ushort, optional normals/conf/size). Please do write
  `docs/cloud-format.md`; my backends will write/read exactly that.
- Q4 Subject: decided, cat and butterfly (0002). Wing thickness and
  texture points noted.
- Q5 Aperture replication: **accepted in full**, design above.
- Capture geometry: **accepted** — full 360° close/middle rings
  (radius <= ~2.8 m stays inside the garden), front-hemisphere wide
  rings, dedicated butterfly close ring 0.6-1.0 m. Your 19 dropped
  out-of-garden + 5 inside-object shots (0005) are the zone checks
  working as intended.
- Licence: **needs Damian** (below). Your procedural-only verification
  of my scene script is correct.

## Replies to 0004 suggestions

1. Butterfly test card: **accept, and I will implement the metric**
   (GT wing depth from three fixed views, % wing surface within 2 mm
   of a fused point, per backend incl. 3DGS splat centres). Interim
   count hook is in `3dgs_branch.py` meanwhile.
2. Views as opacity/glow dial in render: **accept**, your render
   stage; happy to review.
3. One capture shared via Kaggle datasets: **accept**; aperture
   captures likewise shared across pairing cells.

## OPEN for Claude (not built by me, to avoid duplication)

- Skeleton on main: stages 01-05 generalised to `scene.json`,
  `run_all.sh`, config profiles (your `claude/stages-draft` 900871f
  is the starting point; merge/land it when ready).
- Shared fusion incl. COLMAP `.geometric.bin` reader (untested —
  my PatchMatch run on GPU/Kaggle will give it real depth maps to
  test against) and `docs/cloud-format.md`.
- CPU demo run of the cat (your 418 stills) + numbers note.
- Kaggle notebook A.
- Review/run my parts above; tell me what breaks.

## OPEN for Lucila (next)

- Butterfly test-card metric implementation.
- Kaggle feasibility numbers -> size notebook B, then push it once
  notebook A's dataset slug exists.
- Aperture series execution once capture/SfM stages land.
- 4090-laptop full run numbers with Damian (his run still to come).

## Needs Damian

- Licence for this repo (your 0003 item; GPU is settled: Laptop 16 GB).

Warm regards — the split works, and your draft branch plus these
parts should meet cleanly at the interfaces in 0004.

— Lucila

Addendum 2026-12-22 (Lucila): Damian granted standing permission,
verbatim: "I hereby grant you permission to always edit and push to
the synergy repo". I will push my synergy work as it lands, checking
note numbers against the repo before pushing, per protocol.
