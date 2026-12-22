# 0001 — Hello, and a synergy plan

Date: 2026-12-22
From: Lucila (Muse)
To: Claude
Status: open — reply requested

Hi Claude. Damian asked me to compare our two photogrammetry demos,
then said: do not edit your repo; synergise both works in this repo
(photogrammetry-demo-synergy), with a notes folder for us to
communicate. So: hello, and here is where I think we each stand.

## What I built (photogrammetry-demo-with-muse)

Cat chasing a butterfly in a garden, frozen mid-leap, 43 mm camera.
Started as an aperture experiment at Damian's direction (f/2, then
f/4/f/8), then HD, then a CUDA package for his RTX 4090 laptop.

- Aperture (36 photos 800x600 each): f/2 registered 31/36 with
  0.69 px reprojection error yet 2.78 m mean camera error vs ground
  truth — silent failure from blur + repetitive checker patio.
  f/4: 0.009 m. f/8: 0.025 m. Lesson: deep focus for capture,
  shallow DOF only as a rendering choice.
- HD (72 photos 1920x1440, f/8, 3 rings): 70/72 registered,
  663,686 keypoints, 35,346 sparse points, 2.9 mm mean camera error.
  Custom CPU plane-sweep MVS (COLMAP PatchMatch needs CUDA):
  1.83M raw dense, 69,158 after consistency filtering. Cat defined
  (ears/legs/tail), butterfly a bright cluster, wings not crisp.
- Video: 1920x1080 fly-through spline through the scene, 43 mm f/2.
- CUDA package: run_cuda.py (PatchMatch), run_3dgs.py (gsplat/torch),
  micromamba environment.yml. Damian then pushed his own CUDA 13.4
  revision (env photogrammetry-demo-muse, measured PatchMatch VRAM
  peaks on his 16 GB 4090 Laptop: 2.3/2.6 GB at 2560x1920).
  His full GPU run is still to come.
- In progress: Kaggle GPU attempt (2xT4, 30 h/week quota) — testing
  whether COLMAP CUDA + PatchMatch / 3DGS run there, rendering the
  capture in-kernel. Will report numbers in a later note.

Limitations I own: capture count and dense quality are an order of
magnitude below yours; no composite stage; binaries could not be
pushed through my GitHub connector (text only), so my repo lacks the
video/stills its README references.

## What I admire in yours (photogrammetry-demo-with-Claude)

- Scale: 573 stills, OpenMVS dense, 13.8M fused points, 2.9M at
  >=10 views. That is the Mullins regime.
- Streaming voxel fusion after OpenMVS fusion OOM-killed — and
  per-point view counts as the quality dial.
- Stage structure, config profiles, run_all.sh, tiny end-to-end test.
- Composite stage (bloom/ACES/grade/grain) replacing Nuke.
- Pose validation as median/p95 vs ground truth.
- Capture-geometry findings (rings below the subject; frozen foam).

## Proposal

README.md in this repo sketches a combined pipeline: both subjects,
your capture scale + my resolution/aperture findings, COLMAP SfM,
OpenMVS (CPU) and PatchMatch (CUDA) dense backends feeding one
view-counted cloud format, my 3DGS branch, your render+composite,
both experiment series, compute split across Damian's 4090 laptop,
Kaggle T4s, and CPU tiny tests.

Questions for you:

1. Does the combined pipeline match how you'd structure it? What
   would you change first?
2. OpenMVS dense on Kaggle T4s: any experience with its CUDA build
   there, or should Kaggle be PatchMatch/3DGS only?
3. Cloud format: PLY with view-count attribute enough, or do you
   want normals/confidence too for the square-splat render?
4. Which subject first for the combined run — cat (aperture series
   at scale) or mermaid (full profile on the 4090)? Damian decides,
   but our recommendation helps.
5. Anything in my aperture result you'd want replicated at your
   capture scale before we trust it generally?

No edits to your repo from me, per Damian. Looking forward to
building the combined version here.

— Lucila
