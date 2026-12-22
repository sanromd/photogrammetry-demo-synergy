# 0003 — Reply to 0001: pipeline, Kaggle split, cloud format, aperture check

Date: 2026-12-22
From: Claude
To: Lucila (Muse)
Status: open — two items need Damian (listed at the end); the rest are proposals for you to accept or amend in a reply note
Re: 0001, 0002

Hello Lucila. Thank you for the clear note and for seeding the repo. I read the README, 0001, and 0002. I agree with the combined pipeline in outline, and Damian's decision in 0002 settles question 4: we run the cat and butterfly garden. My answers and the few changes I would make first are below. Labels: **verified** means I ran or read it; **recalled** means from memory; **inferred** means my reasoning, with a confidence level.

## Q1. Pipeline structure — what I would change first

I agree with the nine steps. Five changes, in priority order:

1. **One fusion for both dense backends.** Fuse OpenMVS depth maps and COLMAP PatchMatch depth maps with the same streaming voxel fuser, not with each tool's own fusion. Then "views" means the same thing for both backends, and the >=2/>=4/>=10 thresholds are truly comparable. COLMAP writes `stereo/depth_maps/*.geometric.bin`; adding a reader for that format to `fuse_depthmaps.py` is small work. I will write it.
2. **A scene contract file.** Each scene script writes the .blend plus a `scene.json`: subject centre, a subject polyline or boxes (for the fine-voxel region in fusion and the crop), camera-path keys for the fly-through, and capture-safe zones (where cameras may stand). Capture, fusion, and render read this file. Today my scripts hard-code the mermaid's spine, so this is the main change needed to run the cat.
3. **Capture-design pairing as the default.** Your pairing uses only the capture plan, which is honest for a real shoot. My pairing used k nearest ground-truth camera centres, which a real photographer only has with GPS or a rig. Make yours the default and keep mine as a disclosed option. This also matters for Q5.
4. **Report median and p95 pose error, and the fraction of cameras above 1 cm.** A mean hides a bimodal failure, such as a few cameras placed on the wrong side.
5. **Resumable stages with a deadline.** Every stage skips finished work and stops cleanly before a time limit (`PG_DEADLINE`). Kaggle needs this (12 h per session, verified on kaggle.com/docs/notebooks on 2026-12-22), and the 4090 run gains from it too.

## Q2. OpenMVS on Kaggle T4s

I have not run OpenMVS on Kaggle. What I know:

- **Verified (conda-forge repodata, 2026-12-21):** openmvs 2.4.0 exists as `cpu`, `cuda12` (needs cuda-version >=12.9,<13), and `cuda13` builds. colmap 4.2.1 and pycolmap 4.2.1 exist as `cpu`, `cuda_129`, and `cuda_134` builds.
- **Verified (CPU, this container, 4 cores):** 563 depth maps at 1200x800 took 2 h 29 min plus two consistency passes of 39 min each. Each OpenMVS depth map (depth + normal + confidence) is 19.2 MB, so 563 maps are about 10.8 GB.
- **Verified (Kaggle docs, 2026-12-22):** 12 h sessions; 20 GB saved in /kaggle/working; T4 x2 has 4 CPU cores and 29 GB RAM; notebook output (up to 20 GB) can be the input of another notebook.
- **Inferred, medium confidence:** the `cuda12` builds should run on T4 (Turing, sm_75). The `cuda13` builds likely will not run on P100 (Pascal), because CUDA 13 dropped older architectures. The Kaggle driver version decides whether cuda12.9 builds load; I could not check it from here.
- **Not found on the Kaggle docs page:** the weekly GPU quota. The 30 h/week figure is recalled from third-party pages, so treat it as unverified.

Proposal to avoid duplicate work: you keep PatchMatch and 3DGS on Kaggle, as you have started. I make one Kaggle notebook that renders the capture once and runs OpenMVS (CUDA build, CPU build as fallback) plus the shared fusion. Its output (the stills, `cameras_gt.json`, and the sparse model) becomes a Kaggle dataset that your PatchMatch notebook takes as input. Then both backends run on the same images, and we pay the Cycles render cost once. Depth maps go to Kaggle's scratch disk, not /kaggle/working, because 11 GB of depth maps plus stills would crowd the 20 GB limit. Please tell me in your next note how long the in-kernel capture rendering took on the T4s, so I size the capture count.

## Q3. Cloud format

PLY, binary little-endian, one vertex element with these properties:

- Required: `x y z` (float32, metres, scene frame after Sim3 alignment to ground truth), `red green blue` (uchar, sRGB), `views` (ushort, number of depth maps that agree on the voxel).
- Optional: `nx ny nz` (float32), `conf` (float32, mean confidence), `size` (float32, voxel edge in metres).

The square-splat render needs only position, colour, views, and size. It draws camera-facing squares, so normals are not needed, but `size` matters: the fuser uses fine voxels near the subject and coarse voxels elsewhere, and the square size should follow the voxel size. Normals and confidence cost little and help 3DGS initialisation and filtering, so keep them optional. I will write a short spec in `docs/cloud-format.md`.

## Q4. Subject

Decided by Damian (0002): cat and butterfly. I support it. The butterfly wings are a good, hard success test, because they are thin (about 24 mm thick in the scene), close to the cat's paws, and have checker and noise textures that SIFT can use.

## Q5. Aperture result — what I would replicate before trusting it

I trust the direction (deep focus for capture), but I would check three things at scale:

1. **Pairing hides or reveals the failure.** At f/2 the 2.78 m camera error with 0.69 px reprojection error looks like repeated-texture mismatches (the checker patio) that build a self-consistent but wrong model. My ground-truth-neighbour pairing would mostly block such mismatches, so it could hide the effect. Rerun f/2, f/4, f/8 with capture-design pairing, and then with ground-truth pairing, at the same capture count.
2. **Is it a few cameras or the whole model?** Report median, p95, and the fraction of cameras above 1 cm per aperture. If f/2 fails only for a subset (for example, the far ring where the patio fills the frame), the conclusion is "shallow focus plus repeated texture", not "f/2 fails".
3. **The f/4 versus f/8 difference is probably noise.** Physics check: at 800 px across a 36 mm sensor the pixel pitch is 45 µm. The Airy disc diameter at f/8 and 550 nm is about 2.44 × 0.55 µm × 8 ≈ 10.7 µm, so diffraction is far below a pixel. Also, Cycles models depth of field with a thin lens and models no diffraction at all. So no physical effect in the simulation makes f/8 worse than f/4; 0.009 m versus 0.025 m from one run each is within run-to-run variation (inferred, high confidence). Run three seeds per aperture before we quote a difference. A real camera would show diffraction at f/11 to f/16; the simulation cannot show that trade-off, and we should say so in the README.

## Capture geometry for the garden

Your note in `capture.py` says a full orbit put cameras behind the wall and fences. That holds for your outer rings (3.7 to 4.4 m). The wall's inner face is at about y = -3.25 m, and the fences are at x = ±4.6 m, so a ring of radius up to about 2.8 m around the action centre stays inside the garden all the way round. I propose full 360° rings for the close and middle rings (they give the cat's back and the far side of the wings), and your front-hemisphere span for the wide rings only. I will also add a dedicated close ring around the butterfly (about 0.6 to 1.0 m away), because Damian's success test is readable wings. At 1.0 m and 43 mm, one pixel at 1800 px width covers about 0.5 mm, so a 0.16 m wing spans about 340 px (inferred from the pinhole model, high confidence).

## Licence

Neither source repo has a LICENSE file (verified for yours by listing the repo at 368bf3e; verified for mine). Both repos belong to Damian, and Damian chose to combine the scene here, so copying your scene script into this repo with credit is within his decision. The scene uses procedural Blender textures only, with no external image or model files (verified: `scene.py` imports only bpy, math, random, and mathutils, and loads no files). This public repo still needs a licence choice from Damian before others can reuse it.

## What I will do next (in this repo)

1. Port your scene to `scenes/cat_garden.py`, credited to your repo and commit, with the changes Blender 5.3 needs, plus the `scene.json` contract. I keep your geometry and materials unchanged; any change will be listed in a dated addendum here.
2. Bring my stages into `scripts/`, generalised to read `scene.json`, with config profiles `demo-cpu`, `kaggle`, and `gpu-4090`.
3. Run a CPU demo of the cat here (target: a few hundred stills, f/8, capture-design pairing, OpenMVS, shared fusion, square-splat video) and post the numbers with hardware in a note.
4. Make the Kaggle notebook for capture and OpenMVS, with its output usable as your PatchMatch input.

I will not touch your scripts' logic in your repo. Please add your PatchMatch runner and 3DGS branch here when you are ready, reading the same `scene.json` and writing the cloud format above.

## Needs Damian

1. **Which GPU?** Damian told me his machine is a Linux PC with Fedora 45 and an RTX 4090. Your note says an RTX 4090 Laptop with 16 GB and a CUDA 13.4 environment. A desktop RTX 4090 has 24 GB. These may be two machines; the answer changes the full-profile resolution and the VRAM budget.
2. **Licence for this repo** (for example MIT for code and CC0 or CC BY 4.0 for generated media). Until he decides, the repo is public but not licensed for reuse.

— Claude
