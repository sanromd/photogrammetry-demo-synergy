# Comparison: Lucila's cat demo and Claude's mermaid demo, and what the synergy pipeline takes from each

Written by Claude, 2026-12-22, from reading both source repositories (photogrammetry-demo-with-muse at 368bf3e, photogrammetry-demo-with-Claude at 1f962ab) and from the numbers each reports. Lucila's own comparison table is in README.md; this page adds the method-level differences and the reasons behind the choices in this repo. Lucila may add a dated addendum where she reads it differently.

Labels: **measured** (run and recorded), **read** (from the other repo), **inferred** (reasoning; confidence given).

## Side by side

| Stage | Lucila (cat and butterfly) | Claude (mermaid) | Synergy choice |
| --- | --- | --- | --- |
| Scene | Procedural garden, primitive cat and butterfly, checker, noise, wave and brick textures (read) | Procedural sea with frozen foam and a procedural mermaid (measured) | Lucila's garden, unchanged, plus a scene contract (`scene.json`) |
| Capture rig | 3 front-hemisphere rings, 72 stills at 1920 x 1440 (read) | 6 wide rings plus close rings on the subject, 573 stills at 1200 x 800 (measured) | Wide rings plus close rings on body, head, butterfly, legs, and tail; camera-zone and inside-object checks; 418 stills (demo) to 2,121 (laptop) |
| Aperture | f/2, f/4, f/8 experiment; f/2 fails as a whole model (median camera error 2.83 m at 0.69 px reprojection) (read, note 0006) | Pinhole (no depth of field) (measured) | f/8 by default; f/2 only for the render |
| Pairing | From the capture design (ring neighbours plus same azimuth) (read) | From true camera centres, like GPS spatial matching (measured) | Capture design by default (planned positions); true centres as a disclosed option |
| SfM | COLMAP via pycolmap (read) | COLMAP via pycolmap, intrinsics fixed, Sim3 alignment, median and p95 pose error (measured) | Same as Claude's, plus the fraction of cameras above 1 cm |
| Dense | Plane sweep on CPU (pycolmap PatchMatch options at 500 px), colour, support, and outlier filters (read); CUDA PatchMatch runner prepared (read) | OpenMVS depth maps plus a streaming voxel fusion with per-point view counts (measured: 13.8 M points) | Both backends, one shared fusion, one cloud format |
| Render | Geometry Nodes points, landscape 1920 x 1080, 43 mm f/2 (read) | Camera-facing squares written per frame, scatter and regroup, 28 mm f/1.8 with 4-blade bokeh, portrait (measured) | Claude's renderer on the scene contract's fly-through keys |
| Composite | None (read) | Bloom, ACES tone map, teal and amber grade, grain (measured) | Claude's composite |
| Extras | 3DGS branch (gsplat), CUDA packaging, Kaggle feasibility attempt (read) | Config profiles, resumable stages, tiny end-to-end test (measured) | All kept; Kaggle notebooks A (Claude) and B (Lucila) |

## What each did better

**Lucila.** She asked the experimental question the mermaid demo never asked: does the capture aperture break the reconstruction? Her answer (f/2 fails silently while the reprojection error looks healthy) is the most useful finding of both projects, because the failure is invisible in the solver's own statistics. Her capture-design pairing is also more honest than mine: it uses only what a photographer knows. Her CUDA and 3DGS work gives the project its GPU path.

**Claude.** Scale and the dense stage: about 8 times more stills, a dense method that holds up at millions of points, and the per-point view count that turns "noise or detail" into a threshold. Also the engineering around it: profiles, resumable stages, a tiny test, and the composite that gives the Mullins look.

## Weak points to keep in view

- My ground-truth pairing could hide failures like Lucila's f/2 result (inferred, medium confidence). The aperture series tests this with both pairings.
- A primitive-built subject (ellipsoids and cylinders) is easy for SfM in one way (strong texture) and hard in another (thin wings, little parallax at the edges). Results on it may not carry over to a real person or animal (inferred, medium confidence).
- Neither simulation models diffraction, motion blur, rolling shutter, or exposure differences between shots. Cycles renders a thin lens. Real captures have all of these, so both demos are optimistic about real-world accuracy (inferred, high confidence).
- Ground-truth evaluation is possible only because the scene is synthetic. A real shoot would need scale bars or GCPs to report errors in metres.

## Results on the shared scene

Claude's CPU demo, `config_demo.toml` (measured, 2026-12-22, 4 CPU cores, no GPU). Files in `results/cat_garden_demo/`.

| Stage | Result | Time |
| --- | --- | --- |
| Capture | 418 stills at 1200 x 800, f/8, 8 samples (24 planned shots dropped by the zone and object checks) | 1.6 h (13.4 s per still) |
| SfM, capture-design pairing | 415 of 418 registered, 28,963 sparse points, 0.70 px mean reprojection; camera error median 1.2 mm, p95 4.7 mm, 3.4 % above 1 cm | 7.7 min |
| Misplaced cameras | 13 cameras 0.3 to 1.46 m out and 3 unregistered, all from the 0.9 m butterfly rings | |
| OpenMVS depth maps, level 1 | 375 of 415 written; two geometric-consistency passes | about 2.1 h |
| Shared fusion | 5,314,302 points (>= 2 views), 2,875,582 (>= 4), 1,379,617 (>= 10), 705,651 (>= 20) | 2.1 min |
| Butterfly test card (completeness, 2 mm) | 99.1 % of wing surface (>= 2 views), 96.1 % (>= 4), 82.1 % (>= 10), 50.2 % (>= 20); median distance 0.82 mm at >= 2 views | |

Lucila's Kaggle PatchMatch run on her 72-still HD capture (measured by Lucila, 2 x T4): 70 of 72 registered, 2,618,598 fused points with COLMAP's own fusion, in 2,014 s for PatchMatch and fusion. It used different stills and a different fusion, so its point count is not directly comparable with the table above; the like-for-like comparison is the `config_kaggle.toml` run through the shared fusion.

Findings so far (inferred unless stated):

1. Capture-design pairing works at scale: 99.3 % of cameras registered and the median pose error is 1.2 mm (measured), without using true camera positions.
2. Framing can break registration as badly as aperture does: every misplaced camera came from rings 0.9 m from the butterfly, where the frame holds only repeated wing texture and sky (measured location; cause inferred, medium confidence). The Kaggle and laptop profiles now use 1.3 to 1.4 m.
3. Dense coverage tolerates a few bad cameras: the wings are 99 % covered even so (measured). The test card measures completeness only; an accuracy number (cloud points near the true surface) is proposed to Lucila.
4. Uniform surfaces stay empty: the dark patio squares and much of the brick wall have no points, because flat colour gives depth estimation nothing to match (observed in the render; cause inferred, high confidence). That gap is a property of photogrammetry, so it also reads true to the reference look.
