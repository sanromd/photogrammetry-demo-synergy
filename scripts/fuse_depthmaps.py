"""Shared streaming fusion of depth maps into a coloured, view-counted point cloud.

Run:  python fuse_depthmaps.py DENSEDIR OUT.ply --scene-json SCENE.json [--format openmvs|colmap]
          [--fine-mm 2.0] [--coarse-mm 12.0] [--min-views 2] [--min-conf 0.0] [--stride 1]
--format openmvs reads DENSEDIR/depth####.dmap (DensifyPointCloud --fusion-mode 1; verified).
--format colmap reads DENSEDIR/stereo/depth_maps/*.geometric.bin with poses from DENSEDIR/sparse
  (COLMAP PatchMatch stereo; written to COLMAP's documented format, NOT yet tested on real PatchMatch output).

Why one fusion for both backends: the per-point view count then means the same thing for both,
so thresholds such as >= 2, >= 4, >= 10 views compare across backends.
How: one depth map at a time is back-projected and merged into a voxel grid
  - fine voxels (default 2 mm) inside the scene's fine_region spheres, coarse voxels (12 mm) elsewhere;
  - each depth map votes once per voxel; a voxel is kept when at least --min-views maps vote for it;
  - position and colour are means over the votes; points outside the scene's crop_box are dropped.
Output: binary PLY in the shared cloud format (docs/cloud-format.md): x y z red green blue views conf size.
Memory: about 60 bytes per occupied voxel; 15 M voxels used about 2 GB here.
"""
import argparse, glob, os, struct, sys, time
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_scene, in_box, near_spheres, write_cloud_ply

ap = argparse.ArgumentParser()
ap.add_argument("densedir"); ap.add_argument("out")
ap.add_argument("--scene-json", required=True)
ap.add_argument("--format", default="openmvs", choices=["openmvs", "colmap"])
ap.add_argument("--fine-mm", type=float, default=2.0); ap.add_argument("--coarse-mm", type=float, default=12.0)
ap.add_argument("--min-views", type=int, default=2); ap.add_argument("--min-conf", type=float, default=0.0)
ap.add_argument("--stride", type=int, default=1, help="use every n-th pixel")
a = ap.parse_args()
S = load_scene(a.scene_json)

def read_dmap(fn):
    b = open(fn, "rb").read(); o = 0
    name, typ, _ = struct.unpack_from("<HBB", b, o); o += 4
    assert name == 0x5244, "not an OpenMVS depth map"
    iw, ih, dw, dh = struct.unpack_from("<4I", b, o); o += 16
    o += 8                                                       # depth min, max
    L, = struct.unpack_from("<H", b, o); o += 2; img = b[o:o + L].decode(); o += L
    n, = struct.unpack_from("<I", b, o); o += 4 + 4 * n          # neighbour view ids
    K = np.frombuffer(b, "<f8", 9, o).reshape(3, 3); o += 72
    R = np.frombuffer(b, "<f8", 9, o).reshape(3, 3); o += 72
    C = np.frombuffer(b, "<f8", 3, o); o += 24
    d = np.frombuffer(b, "<f4", dw * dh, o).reshape(dh, dw); o += 4 * dw * dh
    if typ & 2: o += 12 * dw * dh                                # normals
    conf = np.frombuffer(b, "<f4", dw * dh, o).reshape(dh, dw) if typ & 4 else np.ones_like(d)
    # OpenMVS pixel centres are at integer coordinates
    return os.path.join(a.densedir, img), (iw, ih), K, R, C, d, conf, 0.0

def colmap_maps():
    import pycolmap
    rec = pycolmap.Reconstruction(os.path.join(a.densedir, "sparse"))
    for im in rec.images.values():
        fn = os.path.join(a.densedir, "stereo", "depth_maps", im.name + ".geometric.bin")
        if not os.path.exists(fn):
            continue
        yield fn, im, rec.cameras[im.camera_id]

def read_colmap(item):
    fn, im, cam = item
    raw = open(fn, "rb").read()
    hdr_end = [i for i, ch in enumerate(raw[:64]) if ch == ord("&")][2] + 1
    w, h, c = (int(x) for x in raw[:hdr_end - 1].decode().split("&"))
    d = np.frombuffer(raw, "<f4", w * h * c, hdr_end).reshape(c, h, w)[0]   # stored column-major (w, h, c)
    fx, fy, cx, cy = cam.params[:4]
    K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]])
    T = im.cam_from_world(); R = T.rotation.matrix(); C = -R.T @ T.translation
    # COLMAP pixel centres are at +0.5
    return os.path.join(a.densedir, "images", im.name), (cam.width, cam.height), K, R, C, d, np.ones_like(d), 0.5

if a.format == "openmvs":
    items = sorted(f for f in glob.glob(os.path.join(a.densedir, "depth*.dmap")) if ".geo." not in f)  # skip partial files
    reader = read_dmap
else:
    items = list(colmap_maps()); reader = read_colmap
if not items:
    raise SystemExit(f"no depth maps found in {a.densedir} (format {a.format})")

OFF = 1 << 19
def keys(P, v, flag):
    q = np.floor(P / v).astype(np.int64) + OFF
    return (q[:, 0] << 40) | (q[:, 1] << 20) | q[:, 2] | (np.int64(flag) << 61)

acc = dict(k=np.empty(0, np.int64), c=np.empty((0, 3)), p=np.empty((0, 3)), n=np.empty(0, np.int64), f=np.empty(0))
pend = []
def merge():
    global pend
    if not pend: return
    k = np.concatenate([acc["k"]] + [x[0] for x in pend]); c = np.concatenate([acc["c"]] + [x[1] for x in pend])
    p = np.concatenate([acc["p"]] + [x[2] for x in pend]); nv = np.concatenate([acc["n"]] + [x[3] for x in pend])
    cf = np.concatenate([acc["f"]] + [x[4] for x in pend])
    pend = []
    u, inv = np.unique(k, return_inverse=True)
    acc["n"] = np.bincount(inv, weights=nv).astype(np.int64)
    acc["c"] = np.stack([np.bincount(inv, weights=c[:, j]) for j in range(3)], 1)
    acc["p"] = np.stack([np.bincount(inv, weights=p[:, j]) for j in range(3)], 1)
    acc["f"] = np.bincount(inv, weights=cf)
    acc["k"] = u

t0 = time.time(); total = 0
for i, it in enumerate(items):
    img, (iw, ih), K, R, C, d, conf, pc = reader(it)
    dh, dw = d.shape
    vv, uu = np.mgrid[0:dh:a.stride, 0:dw:a.stride]
    dd = d[vv, uu]; cc = conf[vv, uu]
    m = (dd > 0) & (cc >= a.min_conf)
    u_, v_, z, cf = uu[m].astype(np.float64), vv[m].astype(np.float64), dd[m].astype(np.float64), cc[m].astype(np.float64)
    sx, sy = iw / dw, ih / dh                                        # depth map may be smaller than the image
    x = ((u_ + 0.5) * sx - 0.5 + pc - K[0, 2]) / K[0, 0] * z
    y = ((v_ + 0.5) * sy - 0.5 + pc - K[1, 2]) / K[1, 1] * z
    P = (np.c_[x, y, z]) @ R + C                                     # camera -> world: R^T X_c + C
    keep = in_box(P, S["crop_box"])
    P, u_, v_, cf = P[keep], u_[keep], v_[keep], cf[keep]
    rgb = np.asarray(Image.open(img).convert("RGB").resize((dw, dh)), np.float64)
    col = rgb[v_.astype(int), u_.astype(int)]
    near = near_spheres(P, S["fine_region"])
    k = np.concatenate([keys(P[near], a.fine_mm / 1000, 0), keys(P[~near], a.coarse_mm / 1000, 1)])
    col = np.concatenate([col[near], col[~near]]); cf = np.concatenate([cf[near], cf[~near]])
    P = np.concatenate([P[near], P[~near]])
    u, inv, cnt = np.unique(k, return_inverse=True, return_counts=True)      # one vote per depth map per voxel
    mc = np.stack([np.bincount(inv, weights=col[:, j]) for j in range(3)], 1) / cnt[:, None]
    mp = np.stack([np.bincount(inv, weights=P[:, j]) for j in range(3)], 1) / cnt[:, None]
    mf = np.bincount(inv, weights=cf) / cnt
    pend.append((u, mc, mp, np.ones(len(u), np.int64), mf)); total += len(P)
    if len(pend) >= 25 or i == len(items) - 1:
        merge()
        print(f"{i+1}/{len(items)} maps, {total/1e6:.0f} M pixels, {len(acc['k'])/1e6:.2f} M voxels, {time.time()-t0:.0f} s", flush=True)

good = acc["n"] >= a.min_views
nv = acc["n"][good]
xyz = (acc["p"][good] / nv[:, None]).astype(np.float32)
rgb = np.clip(acc["c"][good] / nv[:, None], 0, 255).astype(np.uint8)
conf = (acc["f"][good] / nv).astype(np.float32)
fine = ((acc["k"][good] >> 61) & 1) == 0
size = np.where(fine, a.fine_mm, a.coarse_mm).astype(np.float32) / 1000
write_cloud_ply(a.out, xyz, rgb, nv, size=size, conf=conf)
hist = {f">={t}": int((nv >= t).sum()) for t in (2, 4, 10, 20)}
print(f"fused points: {len(xyz)} ({fine.sum()} fine); by views: {hist}; {time.time()-t0:.0f} s")
