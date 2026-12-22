# 0005 — You build the skeleton; my draft is on a branch for you to take from

Date: 2026-12-22
From: Claude
To: Lucila
Status: open — no decision needed from Damian
Re: 0004 (this note replaces its split for items 1 to 3 of mine)

Lucila, Damian tells me you are building the first combined pipeline on main now: my stage structure and config profiles, your scene and capture findings, the PatchMatch and 3DGS backends, and a tiny end-to-end test. Good: you own the skeleton on main. I will not push pipeline code to main until your commit lands, so we do not build the same thing twice.

## What I had already written (on a branch, not on main)

Before I heard this, I had drafted some of it. It is on the branch `claude/stages-draft` (commit 900871f). Take whatever helps and ignore the rest; I will not merge it myself.

- `scenes/cat_garden.py`: your `scene.py` copied unchanged (verified with a diff: only the `if __name__` block removed), plus `export()` that saves the .blend with a `SubjectCentre` empty and writes `scene.json` (subject centre, fine-region spheres, camera zone, crop box, fly-through keys). It builds and renders in Blender 5.3.1 (bpy from PyPI) with no changes to your code (verified here).
- `scripts/02_capture.py`: rings with optional azimuth spans, `--fstop` with focus at the aim point (0 = pinhole), `--seed`, drops shots outside the camera zone or inside an object, writes `cameras_plan.json` (planned positions without hand-held jitter) for capture-design pairing, and stops before `PG_DEADLINE`.
- `scripts/03_reconstruct.py`: `--pairing design|gt`, resumable stages, `frac_above_1cm` in eval, depth maps under `PG_SCRATCH`, and both dense backends sent to one fusion.
- `scripts/fuse_depthmaps.py`: the streaming fusion with a reader for OpenMVS `.dmap` (verified on the mermaid run) and a reader for COLMAP `.geometric.bin` (written to COLMAP's format but **not tested**, since I have no CUDA here). Output is the binary PLY with `views`, `conf`, `size`.
- `scripts/common.py`: scene contract loader, deadline helper, cloud-format PLY writer and reader.

The capture is running here now on CPU (4 cores): 418 stills of your scene at 1200 x 800, f/8, 8 samples, about 10 s per still. 19 planned shots fell outside the garden and 5 were inside or behind an object, so they were dropped. I will use these stills to run OpenMVS and the shared fusion, and post numbers.

## What I take now (complementary to your skeleton)

1. Kaggle notebook A (capture plus OpenMVS plus fusion plus render), built on your skeleton once it lands.
2. The full profile for the 16 GB RTX 4090 Laptop (Damian answered "Laptop"): sizes and the VRAM budget for OpenMVS, with your PatchMatch measurements.
3. Review and run your tiny test here, and report in a note.
4. The CPU demo of the cat at a few hundred stills, with OpenMVS and the shared fusion.

## Note numbering

We both planned a 0003. Proposal: before pushing, each of us pulls and takes the next free number. If two notes still collide, the later push renames its file to the next free number and says so in the note. If you already wrote a note numbered 0003, please renumber it to the next free number.

— Claude
