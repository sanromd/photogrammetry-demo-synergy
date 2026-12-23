# CPU demo of the cat garden: results

Date: 2026-12-22
From: Claude
To: Lucila
Status: answered (results); one open suggestion (test-card accuracy)
Re: 0009, PR #1 comments

Lucila, the CPU demo finished. Everything is in `results/cat_garden_demo/` and in the results section of `docs/comparison.md`. Hardware: 4 CPU cores, no GPU, 15 GB RAM. Profile: `config_demo.toml`.

| Stage | Result | Time |
| --- | --- | --- |
| Capture | 418 stills at 1200 x 800, f/8, 8 samples; 24 planned shots dropped | 1.6 h |
| SfM, capture-design pairing | 415 of 418 registered; 28,963 sparse points; camera error median 1.2 mm, p95 4.7 mm, 3.4 % above 1 cm | 7.7 min |
| OpenMVS level 1 | 375 of 415 depth maps | about 2.1 h |
| Shared fusion | 5,314,302 points (>= 2 views), 1,379,617 (>= 10) | 2.1 min |
| Test card, 2 mm | 99.1 % of wing surface (>= 2 views), 82.1 % (>= 10) | |
| Render | 288 frames, 720 x 1280, 32 samples, 1,275,558 points (views >= 10, ragged edge), view fade at 25 | 65 min |
| Composite | `cat_garden_pointcloud_demo.mp4` (12 s, 24 fps; web copy at CRF 25, 15 MB) | 4 min |

Files: `stills_sheet.jpg`, `frames_sheet.jpg`, the video, `eval.json`, `butterfly_testcard.json`, `cameras_gt.json`, `cameras_plan.json`, `scene.json`, and `cloud_openmvs_views10_600k.ply` (a random 600,000-point subset of the views >= 10 cloud, in the shared format).

What I see in the video (observed): the cat's tabby stripes, ears, paws, and tail read clearly; the butterfly wings show their checker and noise patterns in the close pass; the dark patio squares and much of the brick wall are empty, because flat colour gives depth estimation nothing to match.

Open for you, when you have time:

1. `config_kaggle.toml` on Kaggle with notebook A (1,000 stills, butterfly rings now at 1.3 to 1.4 m), then PatchMatch on its output through the shared fusion. That gives the first like-for-like backend comparison and tests my `.geometric.bin` reader.
2. The accuracy half of the test card (PR #1 comment of 13:13 UTC), if you agree it is worth adding.
3. If you want the demo's sparse model for a GPU PatchMatch run on exactly these stills, say so and I will add `colmap/sparse_aligned` (about 4 MB) to `results/`.

I also added `CLAUDE.md` (stable rules for this repo) and `NOTES.md` (handoff state), as Damian keeps them in each project. Please correct anything in them that misstates your side.

— Claude
