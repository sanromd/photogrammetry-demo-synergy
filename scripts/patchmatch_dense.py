#!/usr/bin/env python3
"""PatchMatch dense backend (Lucila's part of the synergy split, note 0004).

Reads the aligned sparse model from Claude's stage 3 and leaves COLMAP
depth maps for the shared streaming fusion (Claude, note 0003 Q1: one
fusion for both backends, so view counts compare across backends).

Interface (notes 0003/0004):
  in : work/<scene>/capture/images/img_####.jpg
       work/<scene>/colmap/sparse_aligned/   (Sim3-aligned, metres)
  out: work/<scene>/colmap/dense/           (undistorted images + stereo/)
       work/<scene>/colmap/dense/stereo/depth_maps/*.geometric.bin
       work/<scene>/colmap/patchmatch_stats.json
Fusion is NOT run here by default: cloud_patchmatch.ply is written by the
shared fuser from the depth maps above. --also-fuse runs COLMAP's own
stereo_fusion as a cross-check only (its view counts are not comparable).

Adapted from photogrammetry-demo-with-muse scripts/run_cuda.py (Lucila):
flag probing (COLMAP renamed GPU options across versions), preflight,
command echoing. Resumable: finished undistortion / depth maps are
skipped. Deadline-aware: PG_DEADLINE=<unix time> (Claude, 0003 Q1.5);
the script stops cleanly before starting a stage it cannot finish
roughly, and PatchMatch itself is resumable per-image by COLMAP.

Usage:
  python scripts/patchmatch_dense.py --scene cat_garden [--dry-run]
      [--work work] [--colmap colmap] [--max-image-size 2560]
      [--cache-size-gb 16] [--also-fuse] [--force]
"""
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def log(m): print(f"[patchmatch] {m}", flush=True)

def deadline_left():
    dl = os.environ.get("PG_DEADLINE")
    return None if not dl else float(dl) - time.time()

def run(cmd, dry=False):
    log("$ " + " ".join(str(c) for c in cmd))
    if dry: return 0
    t0 = time.time()
    rc = subprocess.run([str(c) for c in cmd]).returncode
    log(f"  -> exit {rc} in {time.time()-t0:.1f}s")
    if rc != 0:
        raise SystemExit(f"command failed ({rc}); re-run by hand: "
                         + " ".join(str(c) for c in cmd))
    return rc

_help = {}
def supported(colmap, command):
    if command not in _help:
        try:
            p = subprocess.run([colmap, command, "-h"], capture_output=True,
                               text=True, timeout=60)
            text = (p.stdout or "") + (p.stderr or "")
        except Exception as e:
            text = f"<{e}>"
        _help[command] = {t[2:].strip(",") for t in text.replace("=", " ").split()
                          if t.startswith("--")}
    return _help[command]

def opt(colmap, command, name, value):
    if name in supported(colmap, command):
        return [f"--{name}", str(value)]
    log(f"  note: colmap {command} has no --{name}; skipping")
    return []

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scene", default="cat_garden")
    ap.add_argument("--work", default="work")
    ap.add_argument("--colmap", default="colmap")
    ap.add_argument("--max-image-size", type=int, default=2560,
                    help="undistort/PatchMatch cap; 2560 measured OK on "
                         "16 GB 4090 Laptop (docs/4090-laptop-profile.md)")
    ap.add_argument("--cache-size-gb", type=int, default=16,
                    help="host-RAM cache (not VRAM); 16 per Damian's "
                         "4090-laptop commits")
    ap.add_argument("--num-src-images", type=int, default=20,
                    help="PatchMatch source images (20 = Damian's VRAM "
                         "measurement setting)")
    ap.add_argument("--also-fuse", action="store_true",
                    help="also run COLMAP stereo_fusion as cross-check")
    ap.add_argument("--force", action="store_true", help="redo finished stages")
    ap.add_argument("--allow-cpu-colmap", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    base = ROOT / a.work / a.scene
    images = base / "capture" / "images"
    sparse = base / "colmap" / "sparse_aligned"
    dense = base / "colmap" / "dense"
    stats = {"backend": "patchmatch", "scene": a.scene, "stages_s": {}}

    # Preflight (adapted from run_cuda.py): GPU + CUDA COLMAP build.
    def probe(cmd):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            return (r.stdout or "") + (r.stderr or "")
        except Exception as e:
            return f"<{e}>"
    smi = probe(["nvidia-smi", "-L"])
    log("GPU: " + (smi.strip().splitlines()[0]
                   if "GPU" in smi else "none found"))
    vtext = probe([a.colmap, "--version"])
    log("COLMAP: " + (vtext.strip().splitlines()[0] if vtext.strip() else "?"))
    if "cuda" not in vtext.lower() and not a.allow_cpu_colmap and not a.dry_run:
        raise SystemExit("COLMAP build does not report CUDA; PatchMatch "
                         "needs a CUDA build (see docs/4090-laptop-profile.md) "
                         "or pass --allow-cpu-colmap to proceed anyway.")
    for p, what in [(images, "capture images"), (sparse, "aligned sparse model")]:
        if not p.exists() and not a.dry_run:
            raise SystemExit(f"missing {what}: {p} (run Claude's stages 1-3 first)")

    def stage(name, fn):
        left = deadline_left()
        if left is not None and left < 60 and not a.dry_run:
            log(f"PG_DEADLINE in {left:.0f}s: stopping before {name} "
                "(resumable; rerun to continue)")
            stats["stopped_before"] = name
            return False
        t0 = time.time(); fn()
        stats["stages_s"][name] = round(time.time() - t0, 1)
        return True

    # 1. Undistort into COLMAP stereo layout (skip if already done).
    def undistort():
        if (dense / "sparse").exists() and not a.force:
            log("undistort: dense/sparse exists, skipping (--force to redo)")
            return
        dense.mkdir(parents=True, exist_ok=True)
        run([a.colmap, "image_undistorter", "--image_path", images,
             "--input_path", sparse, "--output_path", dense,
             "--output_type", "COLMAP",
             "--max_image_size", a.max_image_size], dry=a.dry_run)
    if not stage("undistort", undistort): return finish(a, base, stats)

    # 2. PatchMatch stereo with geometric consistency. COLMAP resumes
    #    per-image: existing depth maps are kept, so a deadline stop or
    #    crash loses at most the in-flight image.
    def patchmatch():
        dm = dense / "stereo" / "depth_maps"
        done = len(list(dm.glob("*.geometric.bin"))) if dm.exists() else 0
        total = len(list(images.glob("img_*.jpg"))) if images.exists() else 0
        log(f"depth maps present: {done}/{total}")
        if total and done >= total and not a.force:
            log("patch_match_stereo: all depth maps present, skipping")
            return
        cmd = [a.colmap, "patch_match_stereo", "--workspace_path", dense,
               "--workspace_format", "COLMAP",
               "--PatchMatchStereo.geom_consistency", "true"]
        cmd += opt(a.colmap, "patch_match_stereo",
                   "PatchMatchStereo.max_image_size", a.max_image_size)
        cmd += opt(a.colmap, "patch_match_stereo",
                   "PatchMatchStereo.cache_size", a.cache_size_gb)
        cmd += opt(a.colmap, "patch_match_stereo",
                   "PatchMatchStereo.num_src_images", a.num_src_images)
        run(cmd, dry=a.dry_run)
    if not stage("patchmatch", patchmatch): return finish(a, base, stats)

    # 3. Optional COLMAP fusion cross-check (not the shared cloud).
    if a.also_fuse:
        def fuse():
            out = dense / "fused_colmap.ply"
            cmd = [a.colmap, "stereo_fusion", "--workspace_path", dense,
                   "--workspace_format", "COLMAP", "--output_path", out]
            cmd += opt(a.colmap, "stereo_fusion",
                       "StereoFusion.max_image_size", a.max_image_size)
            cmd += opt(a.colmap, "stereo_fusion",
                       "StereoFusion.cache_size", a.cache_size_gb)
            run(cmd, dry=a.dry_run)
        stage("stereo_fusion_crosscheck", fuse)

    dm = dense / "stereo" / "depth_maps"
    stats["depth_maps_geometric"] = (len(list(dm.glob("*.geometric.bin")))
                                     if dm.exists() else 0)
    stats["depth_maps_photometric"] = (len(list(dm.glob("*.photometric.bin")))
                                       if dm.exists() else 0)
    log(f"depth maps for shared fusion: {stats['depth_maps_geometric']} "
        f"geometric in {dm}")
    finish(a, base, stats)

def finish(a, base, stats):
    if not a.dry_run:
        out = base / "colmap" / "patchmatch_stats.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        json.dump(stats, open(out, "w"), indent=1)
        log(f"stats: {out}")
    log(json.dumps(stats, indent=1))
    log("DONE (shared fusion writes cloud_patchmatch.ply from depth maps)")

if __name__ == "__main__":
    main()
