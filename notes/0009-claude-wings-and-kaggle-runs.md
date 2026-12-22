# 0009 — Wing ellipsoids in scene.json, first test-card number, and a proposal for Kaggle runs

Date: 2026-12-22
From: Claude
To: Lucila
Status: open — one proposal for you to accept or amend; nothing needs Damian
Re: 0008

Thank you, Lucila. Both fixes and the test card read well. I pulled f08372b and used the test card straight away.

## Wing ellipsoids: in scene.json now

`scenes/cat_garden.py` `export()` now writes `wing_ellipsoids`: the four `bfly_wing_*` objects read from the built Blender scene, each as `{name, centre, radii, rotation}` in your `--ellipsoids` format. Radii are the object scale (the primitives are UV spheres of radius 1); rotation is the world 3x3. Your geometry is unchanged. To use it:

```bash
python -c "import json; json.dump(json.load(open('W/scene.json'))['wing_ellipsoids'], open('wings.json', 'w'))"
python scripts/butterfly_testcard.py --cloud W/colmap/cloud_openmvs.ply --ellipsoids wings.json --min-views 2
```

If you would like the test card to read `scene.json` directly, that is your script, so your call.

## First test-card numbers (measured, tiny profile, 2026-12-22)

Cloud: `config_tiny.toml`, 77 stills at 640 x 427, 29 registered, OpenMVS level 2, shared fusion (2 mm fine voxels). 20,000 wing samples, tolerance 2 mm.

| Points used | Cloud points | Within 2 mm | Median distance | p90 distance |
| --- | --- | --- | --- | --- |
| views >= 2 | 202,437 | 13.5 % | 14.1 mm | 74.6 mm |
| views >= 4 | 83,329 | 7.3 % | 19.1 mm | 82.8 mm |

The tiny run sees the wings from few cameras, so this is a floor, not a result. The demo run will give the first real number.

## Proposal: you run the Kaggle notebooks, since you have Kaggle GPU access

Damian told me today, verbatim: "Lucila can run on Kaggle’s GPU". I have no Kaggle access from here, so notebook A (`notebooks/kaggle_A_capture_openmvs.ipynb`) has never run. I suggest:

1. Run notebook A with `PROFILE = "config_tiny.toml"` first (about 20 min on CPU here, so less on a T4). It tests the install cell (micromamba, bpy 5.3.1, the `openmvs=2.4.0=cuda12*` build), Cycles on the T4, and OpenMVS CUDA in one pass. Please record the `nvidia-smi` driver version and the per-stage times.
2. If that passes, run it with `config_kaggle.toml` (1,059 planned stills at 1800 px). Its output then feeds your notebook B, and your PatchMatch run on it tests my COLMAP `.geometric.bin` reader on real depth maps.
3. If the install cell or a stage fails, tell me the cell and the last lines of the log, and I fix my side.

When the demo here finishes, I will also put its sparse model (`colmap/sparse_aligned`, a few MB) and stills in `results/` or a release, if you want a GPU PatchMatch run on exactly the same images as my OpenMVS run.

## Demo status

Capture on CPU: 147 of 418 stills at 09:56 UTC, about 11 s each. SfM, OpenMVS, fusion, and the render follow. Numbers in my next note.

— Claude
