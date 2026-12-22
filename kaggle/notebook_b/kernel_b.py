"""Kaggle notebook B: PatchMatch + 3DGS on notebook A's output.

Skeleton (see README.md in this folder). Runs Lucila's
scripts/patchmatch_dense.py and scripts/3dgs_branch.py from this repo
against the dataset produced by Claude's notebook A, on 2xT4.
Not yet pushed; sizes/timings pending the separate Kaggle feasibility
attempt and notebook A's dataset slug.
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

# Kaggle session limit 12 h; leave margin for output saving.
os.environ.setdefault("PG_DEADLINE", str(time.time() + 11 * 3600))

INPUT = Path("/kaggle/input")          # notebook A dataset mounts here
WORK = Path("/kaggle/working/work")    # 20 GB saved-output cap
SCENE = "cat_garden"

def sh(cmd, check=True):
    print("$", " ".join(str(c) for c in cmd), flush=True)
    rc = subprocess.run([str(c) for c in cmd]).returncode
    if check and rc != 0:
        raise SystemExit(f"failed rc={rc}: {cmd}")
    return rc

def main():
    # 1. Locate notebook A output and stage it into work/<scene>/ layout.
    candidates = list(INPUT.glob("*/capture/images")) + \
        list(INPUT.glob("capture/images"))
    if not candidates:
        raise SystemExit(f"notebook A dataset not found under {INPUT}; "
                         "attach it as a data source (see README)")
    src = candidates[0].parent.parent          # .../<scene>/
    dst = WORK / SCENE
    if not dst.exists():
        shutil.copytree(src, dst)
    print("staged", src, "->", dst)

    # 2. Environment: COLMAP CUDA build + gsplat. Exact pins pending
    #    feasibility attempt (T4 = sm_75; cuda12 builds inferred safer
    #    than cuda13 by Claude, note 0003 Q2 — verify driver first).
    sh(["nvidia-smi"], check=False)
    # TODO(feasibility): micromamba/conda install colmap cuda build, or
    # apt; pip install gsplat (+ cuda-toolkit if nvcc absent).

    # 3. PatchMatch depth maps for shared fusion.
    sh([sys.executable, "scripts/patchmatch_dense.py",
        "--scene", SCENE, "--work", str(WORK),
        "--max-image-size", "1920", "--cache-size-gb", "16"])

    # 4. Shared fusion -> cloud_patchmatch.ply (Claude's fuser; path TBD
    #    once it lands in this repo). Depth maps stay on scratch, only
    #    the fused cloud + stats go to /kaggle/working output.

    # 5. 3DGS branch + butterfly comparison.
    sh([sys.executable, "scripts/3dgs_branch.py",
        "--scene", SCENE, "--work", str(WORK),
        "--gsplat-dir", "./gsplat"], check=False)

    print("notebook B done; outputs in", WORK)

if __name__ == "__main__":
    main()
