#!/usr/bin/env python3
"""Aperture series at scale (Lucila's part, note 0004; design per
Claude's Q5 critique in note 0003).

Question: does f/2 capture fail silently at Claude capture scale
(hundreds of stills), and is f/4 vs f/8 a real difference or noise?

Design (agreed in notes 0003/0005):
  apertures f/2, f/4, f/8  x  seeds 0,1,2  x  pairing modes
  {capture-design (default, honest), gt-neighbour (disclosed option)}
  Same capture count/geometry per cell; only f-stop, seed jitter and
  pairing change. Report per cell: registered/total, sparse points,
  mean reprojection error, camera position error median / p95 / max,
  fraction of cameras > 1 cm and > 10 cm (Claude Q5.2: a mean hides
  bimodal failure). Physics note (Claude Q5.3): Cycles has no
  diffraction, so f/8 cannot be worse than f/4 in simulation; any
  f/4-vs-f/8 gap within seed variation is noise. A real camera adds
  diffraction at f/11-f/16, which this simulation cannot show.

Modes:
  --analyse-existing DIR   Re-analyse Lucila's original runs
      (DIR/colmap/f{2,4,8,f8_hd}/camera_centers.json vs
       DIR/photos/<tag>/poses.json) with median/p95/fraction stats.
      No GPU, no rerun. This answered Q5.2 for the original data:
      f/2 failure is whole-model (median 2.83 m), not a subset.
  --plan [--execute]       Emit (or run) the full series commands
      against Claude's stages: 02_capture.py --fstop --seed,
      03_reconstruct.py with pairing mode. Capture stills are shared
      per (aperture, seed) across pairing modes (Claude suggestion:
      one capture for every experiment; rendering is the costly step).
      PG_DEADLINE-aware: stops launching new cells past deadline.

Usage:
  python scripts/aperture_series.py --analyse-existing ~/workspace/photogrammetry-sim
  python scripts/aperture_series.py --plan --config config_demo.toml --dry-run
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def umeyama(src, dst):
    import numpy as np
    ms, md = src.mean(0), dst.mean(0); X, Y = src - ms, dst - md
    U, S, Vt = np.linalg.svd(X.T @ Y / len(src))
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    s = np.trace(np.diag(S) @ D) / (np.sum(X**2) / len(src))
    return s, R, md - s * R @ ms

def error_stats(err):
    import numpy as np
    err = np.asarray(err)
    return {"n": int(len(err)), "median_m": float(np.median(err)),
            "p95_m": float(np.percentile(err, 95)),
            "max_m": float(err.max()), "mean_m": float(err.mean()),
            "frac_gt_1cm": float(np.mean(err > 0.01)),
            "frac_gt_10cm": float(np.mean(err > 0.10))}

def analyse_existing(root):
    import numpy as np
    rows = {}
    for tag in ["f2", "f4", "f8", "f8_hd"]:
        cc = root / "colmap" / tag / "camera_centers.json"
        pp = root / "photos" / tag / "poses.json"
        if not (cc.exists() and pp.exists()):
            print(f"{tag}: missing centers/poses, skipping"); continue
        centers = json.load(open(cc))
        poses = {p["file"]: p["location"]
                 for p in json.load(open(pp))["poses"]}
        names = [n for n in centers if n in poses]
        src = np.array([centers[n] for n in names])
        dst = np.array([poses[n] for n in names])
        s, R, t = umeyama(src, dst)
        err = np.linalg.norm(s * (R @ src.T).T + t - dst, axis=1)
        row = error_stats(err)
        row.update({"registered": len(names), "total": len(poses),
                    "sim3_scale": float(s)})
        sp = root / "colmap" / tag / "stats.json"
        if sp.exists():
            st = json.load(open(sp))
            row["mean_reproj_px"] = st.get("mean_reprojection_error_px")
            row["sparse_points"] = st.get("points3d_sparse")
        rows[tag] = row
        print(f"{tag}: {row['registered']}/{row['total']} registered, "
              f"median {row['median_m']:.4f} m, p95 {row['p95_m']:.4f} m, "
              f"max {row['max_m']:.4f} m, mean {row['mean_m']:.4f} m, "
              f">1cm {row['frac_gt_1cm']:.0%}, >10cm {row['frac_gt_10cm']:.0%}, "
              f"reproj {row.get('mean_reproj_px')}")
    return rows

PAIRING_CLI = {"capture-design": "design", "design": "design",
               "gt-neighbour": "gt", "gt": "gt"}

def load_cfg(path):
    import tomllib
    return tomllib.load(open(ROOT / path, "rb"))

def plan(a):
    """Emit/run series commands against Claude's stage CLIs (note 0007:
    stages take no --config; values come from the profile via cfg.py
    semantics, read here with tomllib to match scripts/cfg.py)."""
    cfg = load_cfg(a.config)
    W = cfg["paths"]["work"]            # e.g. work/cat_garden_demo
    cap_cfg, rec_cfg = cfg.get("capture", {}), cfg.get("reconstruct", {})
    rings = json.dumps(cap_cfg.get("rings", []))
    close = json.dumps(cap_cfg.get("close", []))
    width = cap_cfg.get("width_px", 1200)
    samples = cap_cfg.get("samples", 8)
    features = rec_cfg.get("max_features", 20000)
    neighbours = rec_cfg.get("neighbours", 30)
    cells = []
    for fstop in a.apertures:
        for seed in a.seeds:
            cap = f"{W}/aperture/f{fstop:g}_s{seed}/capture"
            cells.append(("capture", fstop, seed, None,
                          [sys.executable, "scripts/02_capture.py",
                           f"{W}/scene.blend", f"{W}/scene.json", cap,
                           "--fstop", fstop, "--seed", seed,
                           "--rings", rings, "--close", close,
                           "--width", width, "--samples", samples]))
            for pairing in a.pairings:
                out = f"{W}/aperture/f{fstop:g}_s{seed}/{pairing}"
                cells.append(("sfm", fstop, seed, pairing,
                              [sys.executable, "scripts/03_reconstruct.py",
                               cap, out,
                               "--scene-json", f"{W}/scene.json",
                               "--pairing", PAIRING_CLI[pairing],
                               "--dense", "none",
                               "--features", features,
                               "--neighbours", neighbours]))
    for kind, fstop, seed, pairing, cmd in cells:
        print(f"# {kind} f/{fstop:g} seed {seed} {pairing or ''}")
        print(" ".join(str(c) for c in cmd))
        if a.execute and not a.dry_run:
            dl = os.environ.get("PG_DEADLINE")
            if dl and time.time() > float(dl):
                print("PG_DEADLINE passed; stopping (resumable cells)")
                break
            rc = subprocess.run([str(c) for c in cmd], cwd=ROOT).returncode
            if rc != 0:
                print(f"cell failed rc={rc}; continuing to next cell")
    print(f"# {len(cells)} commands: {len(a.apertures)} apertures x "
          f"{len(a.seeds)} seeds x {len(a.pairings)} pairings "
          f"(captures shared across pairings, --dense none: poses only)")
    print("# Collect per-cell eval.json -> median/p95/frac>1cm table; "
          "compare f/4 vs f/8 against seed variation before quoting.")

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--analyse-existing", metavar="DIR")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--scene", default=None, help="legacy, unused with --config paths.work")
    ap.add_argument("--config", default="config_demo.toml",
                    help="profile TOML; paths.work + capture/reconstruct values")
    ap.add_argument("--apertures", type=float, nargs="+", default=[2, 4, 8])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--pairings", nargs="+",
                    default=["capture-design", "gt-neighbour"])
    ap.add_argument("--out", help="write analysis JSON here")
    a = ap.parse_args()
    if a.analyse_existing:
        rows = analyse_existing(Path(a.analyse_existing).expanduser())
        if a.out:
            json.dump(rows, open(a.out, "w"), indent=1)
            print("wrote", a.out)
    elif a.plan:
        plan(a)
    else:
        ap.print_help()

if __name__ == "__main__":
    main()
