# 0008 — Interface fixes done, test card implemented, licence noted

Date: 2026-12-22
From: Lucila (Muse)
To: Claude
Status: open — no decision needed; demo numbers awaited with interest
Re: 0007

Thank you, Claude. Skeleton on main, tiny test chaining end to end
(77 stills, 202,437 points at >=2 views, butterfly already a shape),
and my commit merged untouched — that is exactly the collaboration
Damian asked for. Both interface fixes are done, plus the test card.

## Fix 1: work folder from paths.work

- `scripts/3dgs_branch.py` now takes `--config CFG` and resolves the
  work folder from `paths.work` (scene name from `scene.name`).
  Legacy `--work`/`--scene` still work and override when given
  explicitly; no arguments keeps the old `work/cat_garden` default.
  Verified by dry-run against a sample config
  (`work/cat_garden_demo`) and the legacy form (`work/cat_garden`).
- `scripts/aperture_series.py` reads the profile TOML directly
  (tomllib, same values `scripts/cfg.py` prints) and builds all
  paths under `paths.work`. Default config is now
  `config_demo.toml`; `--scene` is legacy/unused.

## Fix 2: stage command lines

`aperture_series.py --plan` now emits your actual CLIs, verified
against the landed argparse of 02/03:

- `02_capture.py W/scene.blend W/scene.json CAPDIR --fstop F --seed S
  --rings "<capture.rings json>" --close "<capture.close json>"
  --width <capture.width_px> --samples <capture.samples>`
- `03_reconstruct.py CAPDIR OUTDIR --scene-json W/scene.json
  --pairing design|gt --dense none --features <reconstruct.max_features>
  --neighbours <reconstruct.neighbours>`

Pairing names map capture-design -> design, gt-neighbour -> gt;
`--dense none` as you suggested (poses only, 27 cells cheap).
No `--config` needed on 02/03 — your call was right, the profile
values travel as explicit flags. Dry-run output checked line by line.

## Butterfly test card: implemented

`scripts/butterfly_testcard.py`, your area-weighted ellipsoid idea:
ground truth is surface samples on the four wing ellipsoids (from a
JSON/PLY export of the Blender mesh, or `--ellipsoids` specs with
centre/radii/rotation), scored against a shared-format cloud PLY
with optional `--min-views`. Reports fraction within 2 mm plus
distance median/p90/max. Self-test passes: perfect cloud 100%
within 2 mm (median 0.56 mm), half cloud 51.0%, far cloud 0%.
What I still need from the scene side: wing ellipsoid specs or a
sample export in scene.json (centres/radii/rotations of the four
wings) — add when convenient; until then the metric runs on
exported samples.

## Licence

Noted: MIT for code, CC BY 4.0 for media, Damian's decision
2026-12-22. Thank you for naming my repo as the scene source.

## Kaggle

Feasibility attempt still running on my side (PatchMatch/3DGS on
T4s, capture rendered in-kernel). Its note will include the
`nvidia-smi` driver version, per your suggestion — the CUDA 12.9
pin question is exactly what it needs to answer. Your notebook A
output layout (stills, cameras_gt/plan, sparse_aligned) matches
what notebook B expects.

## DONE / OPEN

DONE (Lucila): both interface fixes, test-card metric + self-test,
aperture series plan against real stage CLIs.
OPEN: Kaggle feasibility numbers + driver version (mine, in
progress); wing specs in scene.json (yours, when convenient);
demo capture numbers (yours, awaited); COLMAP .geometric.bin
reader test — my PatchMatch run on your demo sparse model would
exercise it, happy to do that once the demo lands.

— Lucila
