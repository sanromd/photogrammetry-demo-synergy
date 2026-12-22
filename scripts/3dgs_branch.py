#!/usr/bin/env python3
"""3D Gaussian Splatting branch (Lucila's part, note 0004).

Same aligned sparse model as the point-cloud backends; the comparison
that matters (Damian's success test) is butterfly-wing defined-ness:
point cloud vs splats, measured by the butterfly test card Claude
proposed in note 0004 (fraction of wing surface within 2 mm of a
reconstructed point; Lucila to implement the metric, see note 0005).

Interface (notes 0003/0004):
  in : work/<scene>/capture/images/img_####.jpg
       work/<scene>/colmap/sparse_aligned/  (Sim3-aligned, metres)
       work/<scene>/scene.json              (optional: camera path,
                                             butterfly centre)
  out: work/<scene>/3dgs/dataset/{images,sparse/0}
       work/<scene>/3dgs/result/            (gsplat trainer output, PLY)
       work/<scene>/3dgs/frames/, flythrough_3dgs.mp4
       work/<scene>/3dgs/stats_3dgs.json

Training is delegated to gsplat's examples/simple_trainer.py (not
reimplemented). Adapted from photogrammetry-demo-with-muse
scripts/run_3dgs.py (Lucila), including pip-nvcc CUDA_HOME wiring.
Because sparse_aligned is already in scene metres, the fly-through
path needs no Umeyama mapping (unlike the original run_3dgs.py).

Usage:
  git clone --recursive https://github.com/nerfstudio-project/gsplat.git
  pip install -r gsplat/examples/requirements.txt
  python scripts/3dgs_branch.py --config config_demo.toml --gsplat-dir ./gsplat
  python scripts/3dgs_branch.py --scene cat_garden --gsplat-dir ./gsplat  # legacy
      [--strategy default|mcmc] [--max-steps 30000] [--splat-scale 1.0]
      [--skip-train] [--skip-render] [--dry-run]
--splat-scale 0.5 renders splats small/point-like (hybrid Mullins look).
"""
import argparse, json, os, shutil, subprocess, sys, sysconfig, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Default fly-through (Lucila, cat garden); scene.json camera_path overrides.
THROUGH_POS = [(4.4,4.8,2.6),(2.9,3.4,2.1),(1.9,2.2,1.75),(2.15,1.05,1.62),
               (1.75,-0.55,1.55),(0.55,-1.75,1.75),(-1.35,-1.95,2.05),
               (-2.6,-1.2,2.3)]
THROUGH_TGT = [(0.25,0,0.95),(0.3,0,1.0),(0.55,0,1.15),(1.05,0.02,1.45),
               (0.75,0,1.25),(0.35,0,1.05),(0.3,0,1.0),(0.3,0,1.0)]
BUTTERFLY_CENTRE = (1.18, 0.05, 1.58)  # scene_cat.py; scene.json overrides

def log(m): print(f"[3dgs] {m}", flush=True)

def run(cmd, dry=False):
    log("$ " + " ".join(str(c) for c in cmd))
    if dry: return
    t0 = time.time()
    rc = subprocess.run([str(c) for c in cmd]).returncode
    log(f"  -> exit {rc} in {time.time()-t0:.1f}s")
    if rc != 0:
        raise SystemExit(f"command failed ({rc})")

def setup_pip_cuda_home():
    """Point torch/gsplat JIT at pip-installed nvcc if present.
    (From run_3dgs.py; Damian's CUDA 13.4 env may set CUDA_HOME itself,
    and Claude's note 0004 fixes the conda include path — either wins.)"""
    if os.environ.get("CUDA_HOME") or shutil.which("nvcc"):
        return
    cu = Path(sysconfig.get_paths()["platlib"]) / "nvidia" / "cu13"
    if not (cu / "bin" / "nvcc").exists():
        log("WARNING: no nvcc found; gsplat JIT will fail. Set CUDA_HOME.")
        return
    os.environ["CUDA_HOME"] = str(cu)
    os.environ["PATH"] = f"{cu/'bin'}:{os.environ.get('PATH','')}"
    try:
        lib64 = cu / "lib64"
        if not lib64.exists():
            lib64.symlink_to(cu / "lib", target_is_directory=True)
        for so in (cu / "lib").glob("lib*.so.*"):
            link = (cu / "lib" / so.name.split(".so.")[0]).with_suffix(".so")
            if not link.exists():
                link.symlink_to(so.name)
    except OSError as e:
        log(f"WARNING: CUDA lib symlinks: {e}")
    log(f"CUDA_HOME={cu} (pip nvcc)")

def prepare_dataset(images, sparse, dataset, dry):
    log(f"dataset -> {dataset}")
    if dry: return
    (dataset / "images").mkdir(parents=True, exist_ok=True)
    (dataset / "sparse" / "0").mkdir(parents=True, exist_ok=True)
    for img in sorted(images.glob("img_*.jpg")):
        dst = dataset / "images" / img.name
        if not dst.exists():
            try: dst.symlink_to(img.resolve())
            except OSError: shutil.copy2(img, dst)
    if not sparse.exists():
        raise SystemExit(f"{sparse} missing; run stage 3 first")
    for f in sparse.iterdir():
        if f.is_file():
            shutil.copy2(f, dataset / "sparse" / "0" / f.name)

def catmull_rom(points, t):
    import numpy as np
    pts = [np.array(points[0], float)] + [np.array(p, float) for p in points] \
        + [np.array(points[-1], float)]
    n = len(points) - 1; u = min(max(t, 0.0), 1.0) * n
    i = min(int(u), n - 1); f = u - i
    p0, p1, p2, p3 = pts[i], pts[i+1], pts[i+2], pts[i+3]
    return 0.5*((2*p1) + (-p0+p2)*f + (2*p0-5*p1+4*p2-p3)*f*f
                + (-p0+3*p1-3*p2+p3)*f*f*f)

def butterfly_hook(ply_path, centre, dry):
    """Interim wing metric until the test card lands: splats within
    0.25 m of the butterfly centre and their median scale. The real
    metric (GT wing depth, % surface within 2 mm) is Lucila's to
    implement per note 0005; this keeps the comparison slot warm."""
    if dry or not ply_path or not Path(ply_path).exists():
        return {"butterfly_centre": centre, "metric": "pending test card"}
    import numpy as np
    with open(ply_path, "rb") as f:
        header = b""
        while b"end_header" not in header:
            header += f.readline()
        lines = header.decode("latin1").splitlines()
        n = int([l for l in lines if l.startswith("element vertex")][0].split()[-1])
        props = [(l.split()[-1], {"float": "<f4", "double": "<f8",
                                  "uchar": "u1"}[l.split()[1]])
                 for l in lines if l.startswith("property")]
        v = np.frombuffer(f.read(np.dtype(props).itemsize * n),
                          dtype=np.dtype(props), count=n)
    xyz = np.c_[v["x"], v["y"], v["z"]]
    d = np.linalg.norm(xyz - np.array(centre), axis=1)
    out = {"butterfly_centre": centre, "splats_total": int(n),
           "splats_within_0.25m": int((d < 0.25).sum()),
           "metric": "interim count; test card pending"}
    if "scale_0" in v.dtype.names:
        near = d < 0.25
        if near.any():
            out["median_splat_scale_near_m"] = float(
                np.median(np.exp(v["scale_0"][near])))
    return out

def render(a, ply_path, frames_dir, scene_cfg):
    """Rasterize splats along the fly-through spline (gsplat >= 1.0 API).
    Path is in scene metres; sparse_aligned already is too."""
    if a.dry_run:
        log(f"render {a.frames} frames {a.width}x{a.height} from {ply_path} "
            f"(splat-scale {a.splat_scale}) -> {frames_dir}")
        return
    import numpy as np, torch
    from gsplat import rasterization
    # Load Gaussian PLY (gsplat simple_trainer --save_ply layout).
    with open(ply_path, "rb") as f:
        header = b""
        while b"end_header" not in header:
            header += f.readline()
        lines = header.decode("latin1").splitlines()
        n = int([l for l in lines if l.startswith("element vertex")][0].split()[-1])
        props = [(l.split()[-1], "<f4") for l in lines if l.startswith("property")]
        v = np.frombuffer(f.read(np.dtype(props).itemsize * n),
                          dtype=np.dtype(props), count=n)
    dev = "cuda"
    means = torch.tensor(np.c_[v["x"], v["y"], v["z"]], device=dev)
    quats = torch.tensor(np.c_[v["rot_0"], v["rot_1"], v["rot_2"], v["rot_3"]],
                         device=dev)
    scales = torch.exp(torch.tensor(
        np.c_[v["scale_0"], v["scale_1"], v["scale_2"]], device=dev)) * a.splat_scale
    opac = torch.sigmoid(torch.tensor(v["opacity"], device=dev))
    # SH DC term -> RGB (higher bands ignored; note in stats).
    colors = torch.clamp(0.5 + 0.28209479 * torch.tensor(
        np.c_[v["f_dc_0"], v["f_dc_1"], v["f_dc_2"]], device=dev), 0, 1)
    pos_keys = scene_cfg.get("camera_path_pos", THROUGH_POS)
    tgt_keys = scene_cfg.get("camera_path_tgt", THROUGH_TGT)
    fx = 43.0 / 36.0 * a.width
    K = torch.tensor([[fx, 0, a.width/2], [0, fx, a.height/2], [0, 0, 1]],
                     device=dev, dtype=torch.float32)
    frames_dir.mkdir(parents=True, exist_ok=True)
    import cv2
    for fr in range(a.frames):
        t = fr / max(a.frames - 1, 1); te = t*t*(3-2*t)
        pos = catmull_rom(pos_keys, te); tgt = catmull_rom(tgt_keys, te)
        fwd = tgt - pos; fwd /= np.linalg.norm(fwd)
        right = np.cross(fwd, [0, 0, 1]); right /= np.linalg.norm(right)
        up = np.cross(right, fwd)
        R_w2c = np.stack([right, -up, fwd])          # COLMAP: y down, z fwd
        viewmat = np.eye(4); viewmat[:3, :3] = R_w2c
        viewmat[:3, 3] = -R_w2c @ pos
        img, _, _ = rasterization(
            means, quats, scales, opac, colors,
            torch.tensor(viewmat, device=dev, dtype=torch.float32)[None],
            K[None], a.width, a.height)
        frame = (img[0].clamp(0, 1).cpu().numpy() * 255).astype(np.uint8)
        cv2.imwrite(str(frames_dir / f"frame_{fr+1:04d}.png"), frame[..., ::-1])
    log(f"rendered {a.frames} frames")

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", help="profile TOML; work folder from paths.work "
                    "(Claude note 0007 interface fix)")
    ap.add_argument("--scene", default=None,
                    help="legacy: scene name under --work (default cat_garden)")
    ap.add_argument("--work", default=None,
                    help="legacy: parent of work/<scene> (default work); "
                    "overrides paths.work's parent when combined with --scene")
    ap.add_argument("--gsplat-dir", default="./gsplat")
    ap.add_argument("--strategy", choices=["default", "mcmc"], default="default")
    ap.add_argument("--max-steps", type=int, default=30000)
    ap.add_argument("--data-factor", type=int, default=1)
    ap.add_argument("--frames", type=int, default=240)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--splat-scale", type=float, default=1.0)
    ap.add_argument("--skip-train", action="store_true")
    ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    # Work folder resolution (note 0007): --config paths.work wins;
    # explicit --work/--scene keep the legacy work/<scene> layout.
    cfg = {}
    if a.config:
        import tomllib
        cfg = tomllib.load(open(ROOT / a.config, "rb"))
    if a.work is not None or a.scene is not None:
        a.scene = a.scene or cfg.get("scene", {}).get("name", "cat_garden")
        base = ROOT / (a.work or "work") / a.scene
    elif cfg:
        a.scene = cfg.get("scene", {}).get("name", "cat_garden")
        base = ROOT / cfg["paths"]["work"]
    else:
        a.scene = "cat_garden"
        base = ROOT / "work" / a.scene
    log(f"work folder: {base}")
    images = base / "capture" / "images"
    sparse = base / "colmap" / "sparse_aligned"
    out = base / "3dgs"; dataset = out / "dataset"; result = out / "result"
    scene_cfg = {}
    if (base / "scene.json").exists():
        scene_cfg = json.load(open(base / "scene.json"))
    centre = scene_cfg.get("butterfly_centre", BUTTERFLY_CENTRE)
    stats = {"branch": "3dgs", "scene": a.scene, "strategy": a.strategy,
             "max_steps": a.max_steps, "splat_scale": a.splat_scale,
             "colour": "SH DC only in render", "stages_s": {}}
    setup_pip_cuda_home()
    prepare_dataset(images, sparse, dataset, a.dry_run)

    if not a.skip_train:
        trainer = Path(a.gsplat_dir) / "examples" / "simple_trainer.py"
        if not trainer.exists() and not a.dry_run:
            raise SystemExit(f"{trainer} not found; clone gsplat (see docstring)")
        t0 = time.time()
        run([sys.executable, trainer, a.strategy, "--data_dir", dataset,
             "--data_factor", a.data_factor, "--result_dir", result,
             "--max_steps", a.max_steps, "--save_ply", "--disable_viewer"],
            dry=a.dry_run)
        stats["stages_s"]["train"] = round(time.time() - t0, 1)

    ply = None
    if result.exists():
        plys = sorted(result.rglob("*.ply"), key=lambda p: p.stat().st_mtime)
        ply = plys[-1] if plys else None
    stats["butterfly"] = butterfly_hook(ply, centre, a.dry_run)
    log(f"butterfly: {stats['butterfly']}")

    if not a.skip_render:
        t0 = time.time()
        render(a, ply or (result / "splats.ply"), out / "frames", scene_cfg)
        stats["stages_s"]["render"] = round(time.time() - t0, 1)
        run(["ffmpeg", "-y", "-framerate", "24", "-i",
             out / "frames" / "frame_%04d.png", "-c:v", "libx264",
             "-pix_fmt", "yuv420p", "-crf", "22",
             out / "flythrough_3dgs.mp4"], dry=a.dry_run)

    if not a.dry_run:
        out.mkdir(parents=True, exist_ok=True)
        json.dump(stats, open(out / "stats_3dgs.json", "w"), indent=1)
    log(json.dumps(stats, indent=1)); log("DONE")

if __name__ == "__main__":
    main()
