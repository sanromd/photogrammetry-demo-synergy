"""Structure-from-motion on the virtual stills with COLMAP (pycolmap), in place of Metashape.

Run:  python 03_reconstruct.py CAPDIR WORKDIR --scene-json SCENE.json [--features 20000] [--neighbours 30]
          [--pairing design|gt] [--mapper incremental|global] [--dense none|openmvs|colmap] [--dense-level 1]
Reads CAPDIR/images/*.jpg and CAPDIR/cameras_gt.json.
Writes WORKDIR/database.db, WORKDIR/sparse/0, WORKDIR/sparse_aligned, WORKDIR/cloud_sparse.ply, WORKDIR/eval.json.

Intrinsics are fixed to the known 43 mm / 36 mm sensor values (PINHOLE, no distortion),
as a photographer would enter EXIF focal length. Poses are NOT given to the solver.
Pairing (which image pairs to match):
  --pairing design (default): from the capture plan only (cameras_plan.json: where the photographer meant to stand,
      without hand-held jitter), as a real shoot would know it. Same idea as Lucila's capture-design pairs.
  --pairing gt: from the true camera centres (like GPS-tagged spatial matching). Disclosed option.
Ground-truth poses are otherwise used only to evaluate and to align the result to the scene frame (Sim3).
Stage 3 is resumable: features, matches, and the sparse model are reused when present.
--dense openmvs runs OpenMVS DensifyPointCloud (CPU or CUDA build; `DensifyPointCloud` and `InterfaceCOLMAP` on PATH).
--dense colmap runs Lucila's scripts/patchmatch_dense.py (COLMAP PatchMatch, needs a CUDA build of `colmap`); fusion is the shared one.
Both dense backends are fused by fuse_depthmaps.py into WORKDIR/cloud_<backend>.ply (docs/cloud-format.md).
Dense output: WORKDIR/points_dense.npz, in the same metric frame as the sparse points.
"""
import argparse, json, os, shutil, subprocess, sys, time
import numpy as np
import pycolmap

ap = argparse.ArgumentParser()
ap.add_argument("capdir"); ap.add_argument("workdir")
ap.add_argument("--features", type=int, default=20000)
ap.add_argument("--neighbours", type=int, default=30)
ap.add_argument("--dense", default="none", choices=["none", "openmvs", "colmap"])
ap.add_argument("--dense-level", type=int, default=1, help="OpenMVS --resolution-level: 0 full, 1 half, 2 quarter")
ap.add_argument("--dense-max-points", type=int, default=6000000, help="random subsample of the dense cloud for rendering")
ap.add_argument("--mapper", default="incremental", choices=["incremental", "global"])
ap.add_argument("--pairing", default="design", choices=["design", "gt"])
ap.add_argument("--scene-json", required=True)
ap.add_argument("--fusion-args", default="", help="extra arguments for fuse_depthmaps.py")
a = ap.parse_args()
os.makedirs(a.workdir, exist_ok=True)
img_dir = os.path.join(a.capdir, "images")
gt = json.load(open(os.path.join(a.capdir, "cameras_gt.json")))
names = [c["name"] for c in gt["cameras"] if os.path.exists(os.path.join(img_dir, c["name"]))]
gt_by = {c["name"]: c for c in gt["cameras"]}
db = os.path.join(a.workdir, "database.db")
T = {}

# 1. Features
t0 = time.time()
if not os.path.exists(db):
    ro = pycolmap.ImageReaderOptions()
    ro.camera_model = "PINHOLE"
    ro.camera_params = f"{gt['fx_px']},{gt['fx_px']},{gt['cx']},{gt['cy']}"
    eo = pycolmap.FeatureExtractionOptions()
    eo.sift.max_num_features = a.features
    eo.sift.first_octave = -1            # upsample once: more, smaller features
    eo.sift.peak_threshold = 0.0045
    eo.max_image_size = 3200
    pycolmap.extract_features(db, img_dir, image_names=names, camera_mode=pycolmap.CameraMode.SINGLE,
                              reader_options=ro, extraction_options=eo)
T["features_s"] = time.time() - t0

# 2. Pairs: k nearest camera centres with similar viewing direction
if a.pairing == "gt":
    C = np.array([gt_by[n]["center"] for n in names])
    D = np.array([np.array(gt_by[n]["R_w2c"])[2] for n in names])   # optical axis in world
else:
    plan = {p["name"]: p for p in json.load(open(os.path.join(a.capdir, "cameras_plan.json")))}
    C = np.array([plan[n]["plan_pos"] for n in names])
    D = np.array([plan[n]["plan_aim"] for n in names]) - C
    D /= np.linalg.norm(D, axis=1, keepdims=True)
pairs = set()
for i in range(len(names)):
    d = np.linalg.norm(C - C[i], axis=1); cosang = D @ D[i]
    score = d + 3.0 * (1 - cosang)
    for j in np.argsort(score)[1:a.neighbours + 1]:
        pairs.add(tuple(sorted((names[i], names[j]))))
pair_file = os.path.join(a.workdir, "pairs.txt")
with open(pair_file, "w") as f:
    f.writelines(f"{p} {q}\n" for p, q in sorted(pairs))
print(f"{len(names)} images, {len(pairs)} pairs")

# 3. Matching and geometric verification
t0 = time.time()
mo = pycolmap.FeatureMatchingOptions(); mo.guided_matching = False
po = pycolmap.ImportedPairingOptions(); po.match_list_path = pair_file
if not os.path.exists(os.path.join(a.workdir, "matches_done")):
    pycolmap.match_image_pairs(db, matching_options=mo, pairing_options=po)
    open(os.path.join(a.workdir, "matches_done"), "w").close()
T["matching_s"] = time.time() - t0

# 4. Incremental SfM (intrinsics held fixed)
t0 = time.time()
sp = os.path.join(a.workdir, "sparse")
done_sparse = os.path.exists(os.path.join(a.workdir, "sparse_done"))
if not done_sparse:
    shutil.rmtree(sp, ignore_errors=True); os.makedirs(sp)
opt = pycolmap.IncrementalPipelineOptions()
opt.ba_refine_focal_length = False; opt.ba_refine_principal_point = False; opt.ba_refine_extra_params = False
opt.triangulation.min_angle = 1.0
if done_sparse:
    recs = {int(d): pycolmap.Reconstruction(os.path.join(sp, d)) for d in os.listdir(sp) if d.isdigit()}
elif a.mapper == "global":                     # GLOMAP-style global SfM, much faster for thousands of images
    recs = pycolmap.global_mapping(db, img_dir, sp)
else:
    recs = pycolmap.incremental_mapping(db, img_dir, sp, options=opt)
open(os.path.join(a.workdir, "sparse_done"), "w").close()
T["mapping_s"] = time.time() - t0
rec = max(recs.values(), key=lambda r: r.num_reg_images())
print(rec.summary())

# 5. Evaluate against ground truth: Sim(3) from solved to true camera centres
reg = [im for im in rec.images.values() if im.has_pose]
rn = [im.name for im in reg]
sim = pycolmap.align_reconstruction_to_locations(rec, rn, np.array([gt_by[n]["center"] for n in rn]),
                                                 min_common_images=3, ransac_options=pycolmap.RANSACOptions(max_error=0.05))
rec.transform(sim)                               # now in Blender world metres
pos_err, ang_err = [], []
for im in reg:
    g = gt_by[im.name]
    cw = im.cam_from_world()
    pos_err.append(np.linalg.norm(np.array(im.projection_center()) - np.array(g["center"])))
    Rest = cw.rotation.matrix(); Rgt = np.array(g["R_w2c"])
    dR = Rest @ Rgt.T                                   # angle from the skew part: precise near 0
    ang_err.append(np.degrees(np.arctan2(np.linalg.norm([dR[2, 1] - dR[1, 2], dR[0, 2] - dR[2, 0], dR[1, 0] - dR[0, 1]]) / 2, (np.trace(dR) - 1) / 2)))
pos_err, ang_err = np.array(pos_err), np.array(ang_err)

pts = np.array([p.xyz for p in rec.points3D.values()])
rgb = np.array([p.color for p in rec.points3D.values()], dtype=np.uint8)
err = np.array([p.error for p in rec.points3D.values()])
trk = np.array([p.track.length() for p in rec.points3D.values()])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import write_cloud_ply
keep = err <= 1.5                                   # sparse cloud in the shared format; views = track length
write_cloud_ply(os.path.join(a.workdir, "cloud_sparse.ply"), pts[keep].astype(np.float32), rgb[keep], trk[keep])
ev = dict(images_total=len(names), images_registered=len(reg), pairing=a.pairing, pairs=len(pairs), points=int(len(pts)),
          mean_track_length=float(trk.mean()), mean_reproj_error_px=float(err.mean()),
          sim3_scale=float(sim.scale),
          cam_pos_err_m=dict(median=float(np.median(pos_err)), p95=float(np.percentile(pos_err, 95)), max=float(pos_err.max()),
                             frac_above_1cm=float((pos_err > 0.01).mean())),
          cam_rot_err_deg=dict(median=float(np.median(ang_err)), p95=float(np.percentile(ang_err, 95)), max=float(ang_err.max())),
          timing_s=T)
json.dump(ev, open(os.path.join(a.workdir, "eval.json"), "w"), indent=1)
print(json.dumps(ev, indent=1))

fuse = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fuse_depthmaps.py")
out_ply = os.path.join(a.workdir, f"cloud_{a.dense}.ply")
if a.dense != "none" and os.path.exists(out_ply):
    print(f"exists: {out_ply} (delete it to fuse again)")
elif a.dense != "none":
    # Depth maps can be large (OpenMVS: about 19 MB each at 1200 x 800); PG_SCRATCH puts them outside the
    # saved output folder (for Kaggle: /kaggle/temp or /tmp, not /kaggle/working).
    dd = os.path.abspath(os.path.join(os.environ.get("PG_SCRATCH", a.workdir), "dense")); rec_dir = os.path.join(a.workdir, "sparse_aligned")
    os.makedirs(rec_dir, exist_ok=True); rec.write(rec_dir)
    t0 = time.time()
    if a.dense == "openmvs" and not os.path.exists(os.path.join(dd, "images")):
        pycolmap.undistort_images(dd, rec_dir, img_dir)                   # PINHOLE: a plain copy, plus the stereo layout
    if a.dense == "openmvs":
        run = lambda *c: subprocess.run(list(c), check=True, cwd=dd)
        if not os.path.exists(os.path.join(dd, "scene.mvs")):
            run("InterfaceCOLMAP", "-i", ".", "-o", "scene.mvs", "--image-folder", "images", "-w", dd)
        # Depth maps only (--fusion-mode 1). OpenMVS reuses depth maps that exist, so a rerun resumes.
        # OpenMVS's own fusion ran out of 16 GB of memory on 568 maps, so the shared fusion is used instead.
        if not os.path.exists(os.path.join(dd, "depthmaps_done")):
            run("DensifyPointCloud", "scene.mvs", "--resolution-level", str(a.dense_level), "--fusion-mode", "1", "-w", dd)
            open(os.path.join(dd, "depthmaps_done"), "w").close()
        src_fmt = "openmvs"
    else:
        # Lucila's PatchMatch runner (scripts/patchmatch_dense.py): undistortion and PatchMatch with the flags
        # measured on the RTX 4090 Laptop. It works in WORK/colmap/dense, where WORK = the parent of WORKDIR.
        if not os.path.exists(os.path.join(dd, "depthmaps_done")):
            base = os.path.dirname(os.path.abspath(a.workdir))
            if dd != os.path.join(os.path.abspath(a.workdir), "dense"):
                raise SystemExit("--dense colmap keeps depth maps in WORKDIR/dense: unset PG_SCRATCH")
            subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "patchmatch_dense.py"),
                            "--work", os.path.dirname(base), "--scene", os.path.basename(base)], check=True)
            open(os.path.join(dd, "depthmaps_done"), "w").close()
        src_fmt = "colmap"
    subprocess.run([sys.executable, fuse, dd, out_ply, "--format", src_fmt, "--scene-json", a.scene_json,
                    *a.fusion_args.split()], check=True)
    nd = int(open(out_ply, "rb").read(400).split(b"element vertex ")[1].split(b"\n")[0])
    ev["dense"] = dict(method=a.dense, level=a.dense_level, points=nd, seconds=time.time() - t0)
    json.dump(ev, open(os.path.join(a.workdir, "eval.json"), "w"), indent=1)
