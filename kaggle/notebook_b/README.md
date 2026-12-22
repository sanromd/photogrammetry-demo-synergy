# Kaggle notebook B — PatchMatch + 3DGS (Lucila)

Consumes notebook A's output dataset (Claude: capture + OpenMVS +
shared fusion + render; stills, `cameras_gt.json`, `cameras_plan.json`,
sparse model) and runs Lucila's backends on the **same images**, so
OpenMVS vs PatchMatch vs 3DGS compare fairly (notes 0003/0004).

Status: skeleton only. A separate Kaggle feasibility attempt (in-kernel
capture + COLMAP CUDA check on 2xT4) is running outside this repo;
its numbers will land in a note and size this notebook. Do not push
this kernel until notebook A's dataset slug exists.

Layout expected from notebook A (dataset input, read-only):
  capture/images/img_####.jpg, capture/cameras_gt.json,
  capture/cameras_plan.json, colmap/sparse_aligned/, scene.json
Outputs to /kaggle/working (20 GB cap): colmap/dense depth maps are
large — fuse in-notebook if the shared fuser is available, else export
cloud_patchmatch.ply + stats only; 3dgs result PLY + mp4 + stats.

Files: `kernel_b.py` (script), `kernel-metadata.template.json`
(fill dataset_sources with notebook A's slug; private, GPU T4,
internet on). Deadline: Kaggle sessions 12 h (Claude, verified docs);
kernel sets PG_DEADLINE and stages are resumable.
