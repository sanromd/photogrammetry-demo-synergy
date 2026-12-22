"""Render the reconstructed point cloud as camera-facing squares, with a fly-through and
scatter/regroup transitions, in Blender Cycles (in place of Unity).

Run:  python 04_render_pointcloud.py CLOUD.ply SCENE.json OUTDIR [--width 720 --height 1280 --fps 24 --seconds 12]
          [--samples 32] [--fstop 1.8] [--frames a:b] [--gpu] [--preview]
Reads a cloud in the shared format (docs/cloud-format.md) and the fly-through keys from the scene contract.
Writes OUTDIR/frame_####.exr (linear HDR, RGBA half) for 05_composite.py. Resumable; stops before PG_DEADLINE (exit 3).

Look (inferred from the reference reel): each point is a small square that faces the camera,
about 1 % of points are larger and emissive so bloom turns them into glowing squares,
real lens depth of field gives square bokeh, the background is a dark void.
"""
import sys, argparse, math, os, time
import numpy as np
import bpy
from mathutils import Vector, Matrix
from scipy.spatial import cKDTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("points"); ap.add_argument("scene_json"); ap.add_argument("outdir")
ap.add_argument("--width", type=int, default=720); ap.add_argument("--height", type=int, default=1280)
ap.add_argument("--fps", type=int, default=24); ap.add_argument("--seconds", type=float, default=12.0)
ap.add_argument("--samples", type=int, default=32); ap.add_argument("--fstop", type=float, default=1.8)
ap.add_argument("--lens", type=float, default=28.0)
ap.add_argument("--frames", default=""); ap.add_argument("--gpu", action="store_true")
ap.add_argument("--glow-fraction", type=float, default=0.004)
ap.add_argument("--crop-radius", type=float, default=4.5, help="keep points within this horizontal distance of the subject, m")
ap.add_argument("--max-err", type=float, default=1.5, help="max reprojection error, px")
ap.add_argument("--min-track", type=int, default=3, help="minimum views per point")
ap.add_argument("--seed", type=int, default=5)
ap.add_argument("--max-points", type=int, default=0, help="random subsample after filtering (0 = keep all)")
ap.add_argument("--view-fade", type=int, default=0,
                help="dim points seen by fewer than this many views (brightness 0.3 at --min-track, 1 at --view-fade; 0 = off)")
a = ap.parse_args(argv)
rng = np.random.default_rng(a.seed)
os.makedirs(a.outdir, exist_ok=True)

# ---------------------------------------------------------------- points
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_scene, read_cloud_ply, in_box, deadline_left
S = load_scene(a.scene_json)
CTR = np.array(S["subject_centre"], float)
d = read_cloud_ply(a.points)
xyz = np.c_[d["x"], d["y"], d["z"]].astype(np.float64); rgb = np.c_[d["red"], d["green"], d["blue"]].astype(np.float64) / 255.0
rad = np.linalg.norm(xyz[:, :2] - CTR[:2], axis=1) / a.crop_radius
edge = np.clip((1 - rad) / 0.35, 0, 1)                      # ragged edge: thin out the outer 35 %
keep = (d["views"] >= a.min_track) & in_box(xyz, S["crop_box"]) & (rng.random(len(xyz)) < edge ** 1.5)
xyz, rgb, views = xyz[keep], rgb[keep], d["views"][keep].astype(np.float64)
if a.max_points and len(xyz) > a.max_points:
    sel = rng.choice(len(xyz), a.max_points, replace=False); xyz, rgb, views = xyz[sel], rgb[sel], views[sel]
N = len(xyz)
if N < 10:
    raise SystemExit(f"only {N} points after filtering: lower --min-track, raise --crop-radius, or check stage 3")
kd = cKDTree(xyz); dk, _ = kd.query(xyz, k=5)
size = np.clip(0.9 * dk[:, 4], 0.0035, 0.03) * rng.uniform(0.75, 1.25, N)    # square edge, metres
glow = rng.random(N) < a.glow_fraction
size[glow] *= 2.2
emit = np.where(glow, rng.uniform(3, 9, N), 1.0)
if a.view_fade > a.min_track:                                                   # views as a brightness dial
    emit *= 0.3 + 0.7 * np.clip((views - a.min_track) / (a.view_fade - a.min_track), 0, 1)
col = rgb ** 2.2                                                                # sRGB -> linear
col[glow] = 0.5 * col[glow] + 0.5 * np.array([1.0, 0.85, 0.6])                  # warm glints
print(f"{N} points kept of {len(keep)}; {glow.sum()} glowing; median size {1000*np.median(size):.1f} mm")

# scatter field: per-point direction and delay (wave from the top down)
sdir = rng.normal(size=(N, 3)); sdir /= np.linalg.norm(sdir, axis=1, keepdims=True)
sdir[:, 2] = np.abs(sdir[:, 2]) * 0.6 + 0.2
sdist = rng.uniform(0.6, 3.5, N)
hnorm = (xyz[:, 2] - xyz[:, 2].min()) / np.ptp(xyz[:, 2])
delay = 0.55 * (1 - hnorm) + 0.25 * rng.random(N)
flyer = rng.random(N) < min(1.0, 150000 / N)                 # at most about 150,000 points fly in transitions

def smooth(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)

# ---------------------------------------------------------------- camera path (Catmull-Rom)
keys = [(k[0], tuple(k[1]), tuple(k[2])) for k in S["fly_keys"]]   # from the scene contract
kt = np.array([k[0] for k in keys]); kp = np.array([k[1] for k in keys], float); ka = np.array([k[2] for k in keys], float)
def cr(P, t):
    i = np.clip(np.searchsorted(kt, t) - 1, 0, len(kt) - 2)
    u = (t - kt[i]) / (kt[i + 1] - kt[i]); u = u * u * (3 - 2 * u) * 0.35 + u * 0.65     # ease
    p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)

# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
me = bpy.data.meshes.new("cloud")
quad = np.array([[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]])
me.vertices.add(4 * N); me.loops.add(4 * N); me.polygons.add(N)
me.loops.foreach_set("vertex_index", np.arange(4 * N, dtype=np.int32))
me.polygons.foreach_set("loop_start", np.arange(0, 4 * N, 4, dtype=np.int32))
me.polygons.foreach_set("loop_total", np.full(N, 4, dtype=np.int32))
ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
ca.data.foreach_set("color", np.repeat(np.c_[col, np.ones(N)], 4, axis=0).ravel().astype(np.float32))
ea = me.attributes.new("emit", "FLOAT", "POINT")
ea.data.foreach_set("value", np.repeat(emit, 4).astype(np.float32))
me.vertices.foreach_set("co", np.zeros(12 * N, dtype=np.float32))
me.update(); me.validate()
ob = bpy.data.objects.new("cloud", me); scn.collection.objects.link(ob)

mat = bpy.data.materials.new("squares"); mat.use_nodes = True
nt = mat.node_tree; nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
ac = nt.nodes.new("ShaderNodeAttribute"); ac.attribute_name = "Col"
ae = nt.nodes.new("ShaderNodeAttribute"); ae.attribute_name = "emit"
nt.links.new(ac.outputs["Color"], em.inputs["Color"]); nt.links.new(ae.outputs["Fac"], em.inputs["Strength"])
nt.links.new(em.outputs[0], out.inputs["Surface"])
me.materials.append(mat)

w = bpy.data.worlds.new("void"); scn.world = w
w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.008, 0.010, 1)

cd = bpy.data.cameras.new("fly"); cd.lens = a.lens; cd.sensor_width = 36; cd.sensor_fit = "VERTICAL" if a.height > a.width else "HORIZONTAL"
cd.clip_start = 0.02; cd.clip_end = 200
cd.dof.use_dof = True; cd.dof.aperture_fstop = a.fstop; cd.dof.aperture_blades = 4; cd.dof.aperture_rotation = math.radians(45)
cam = bpy.data.objects.new("fly", cd); scn.collection.objects.link(cam); scn.camera = cam

r = scn.render
r.engine = "CYCLES"; r.resolution_x = a.width; r.resolution_y = a.height; r.resolution_percentage = 100
r.image_settings.file_format = "OPEN_EXR"; r.image_settings.color_depth = "16"; r.image_settings.exr_codec = "ZIP"
r.film_transparent = False
scn.cycles.samples = a.samples; scn.cycles.use_denoising = False
scn.cycles.max_bounces = 0; r.filter_size = 1.2
scn.view_settings.view_transform = "Standard"
if a.gpu:
    p = bpy.context.preferences.addons["cycles"].preferences
    for t in ("OPTIX", "CUDA", "HIP"):
        try:
            p.compute_device_type = t; p.get_devices(); break
        except TypeError:
            pass
    for dv in p.devices: dv.use = True
    scn.cycles.device = "GPU"
    print("Cycles GPU devices:", [(d.name, d.type) for d in p.devices if d.use] or "none found, rendering on CPU", flush=True)

nf = int(round(a.fps * a.seconds))
fr = range(nf)
if a.frames:
    f0, f1 = (int(x) for x in a.frames.split(":")); fr = range(f0, min(f1, nf))
co = np.empty((N * 4, 3))
last = 0.0
for f in fr:
    out_path = os.path.join(a.outdir, f"frame_{f:04d}.exr")
    if os.path.exists(out_path):
        continue
    if deadline_left() < 2 * last + 30:
        print(f"deadline: stopping before frame {f}", flush=True); sys.exit(3)
    t = f / (nf - 1)
    # camera
    pos, tgt = cr(kp, t), cr(ka, t)
    q = Vector(tgt - pos).to_track_quat("-Z", "Y")
    cam.location = Vector(pos); cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = q
    cd.dof.focus_distance = float(np.linalg.norm(tgt - pos))
    bpy.context.view_layer.update()
    R = np.array(cam.matrix_world.to_3x3()); right, up = R[:, 0], R[:, 1]
    # transitions: regroup in the first 18 %, scatter in the last 20 %
    s_in = 1 - smooth((t - delay * 0.06) / 0.05)        # regrouped by t = 0.11
    s_out = smooth((t - 0.88 - delay * 0.06) / 0.05)    # scatter in the last 12 %
    s = np.maximum(s_in, s_out)
    swirl = np.c_[-sdir[:, 1], sdir[:, 0], np.zeros(N)]
    P = xyz + (sdir * sdist[:, None] + swirl * 0.6 * sdist[:, None]) * (s ** 1.5)[:, None]
    sz = size * np.where(flyer, 1 + 1.5 * s, 1 - s)        # most points shrink away, a few fly
    co[:] = (P[:, None, :] + (quad[None, :, 0:1] * right + quad[None, :, 1:2] * up) * sz[:, None, None]).reshape(-1, 3)
    me.vertices.foreach_set("co", co.astype(np.float32).ravel()); me.update()
    r.filepath = out_path; t0 = time.time()
    bpy.ops.render.render(write_still=True)
    last = time.time() - t0
    print(f"frame {f}/{nf} {last:.1f} s", flush=True)
