"""Render the virtual "photo shoot": hundreds of stills of the frozen scene with a 43 mm lens.

Run:  python 02_capture.py SCENE.blend SCENE.json OUTDIR [--width 1200] [--samples 8] [--fstop 8]
          [--rings JSON] [--close JSON] [--gpu] [--dry]
Writes OUTDIR/images/img_####.jpg, OUTDIR/cameras_gt.json (true poses, for evaluation only)
and OUTDIR/cameras_plan.json (planned positions without hand-held jitter, for capture-design pairing).

Rings around the subject centre: [elevation deg, radius m, count] or [elevation, radius, count, az_from deg, az_to deg].
Close rings around other points: [x, y, z, elevation deg, radius m, count] (+ optional az_from, az_to).
Each shot gets hand-held jitter (position, aim, roll). A shot is dropped when the camera would stand outside
the scene's camera_zone, inside an object, or with an object less than 0.4 m in front of the lens.
--fstop 0 renders a pinhole camera (everything sharp); otherwise the lens focuses at the aim point.
Stops cleanly before PG_DEADLINE (Unix time) and resumes: existing images are skipped. Exit code 3 = incomplete.
"""
import sys, json, math, random, argparse, os, time
import bpy
from mathutils import Vector, Quaternion, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_scene, deadline_left

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("scene"); ap.add_argument("scene_json"); ap.add_argument("outdir")
ap.add_argument("--width", type=int, default=1200)
ap.add_argument("--samples", type=int, default=8)
ap.add_argument("--bounces", type=int, default=2)
ap.add_argument("--fstop", type=float, default=8.0)
ap.add_argument("--focal-mm", type=float, default=43.0); ap.add_argument("--sensor-mm", type=float, default=36.0)
ap.add_argument("--rings", default=""); ap.add_argument("--close", default="")
ap.add_argument("--seed", type=int, default=11)
ap.add_argument("--gpu", action="store_true"); ap.add_argument("--dry", action="store_true", help="write poses only")
a = ap.parse_args(argv)

bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.scene))
scn = bpy.context.scene
S = load_scene(a.scene_json)
C = Vector(S["subject_centre"])
zone_lo, zone_hi = Vector(S["camera_zone"]["min"]), Vector(S["camera_zone"]["max"])
W = a.width; H = int(round(W * 2 / 3))

def parse(js, centre_given):
    out = []
    for x in json.loads(js) if js else []:
        if centre_given:
            ctr, rest = Vector(x[:3]), x[3:]
        else:
            ctr, rest = C, x
        el, R, n = rest[0], rest[1], int(rest[2])
        az0, az1 = (rest[3], rest[4]) if len(rest) >= 5 else (0.0, 360.0)
        out.append((ctr, el, R, n, az0, az1))
    return out
groups = parse(a.rings, False) + parse(a.close, True)

rng = random.Random(a.seed)
dg = bpy.context.evaluated_depsgraph_get()
def blocked(pos, aim):
    """True when the camera is inside an object or an object is closer than 0.4 m in front of the lens."""
    d = aim - pos; dist = d.length; d.normalize()
    hit, loc, nrm, _, _, _ = scn.ray_cast(dg, pos, d, distance=dist)
    if not hit:
        return False
    return nrm.dot(d) > 0 or (loc - pos).length < min(0.4, 0.3 * dist)

poses, dropped = [], {"zone": 0, "blocked": 0}
k = 0
for gi, (ctr, el, R, n, az0, az1) in enumerate(groups):
    phase = math.radians(az0) + (rng.uniform(0, 2 * math.pi) if az1 - az0 >= 360 else 0.0)
    span = math.radians(az1 - az0)
    full = az1 - az0 >= 360
    order = range(n) if gi % 2 == 0 else range(n - 1, -1, -1)       # serpentine, as walked
    jit = 0.05 * R
    for i in order:
        az_nom = phase + span * (i / n if full else i / max(n - 1, 1))
        e_nom = math.radians(el)
        nom = ctr + Vector((R * math.cos(e_nom) * math.cos(az_nom), R * math.cos(e_nom) * math.sin(az_nom), R * math.sin(e_nom)))
        az = az_nom + rng.gauss(0, 0.01); e = math.radians(el + rng.gauss(0, 1.5)); r = R * (1 + rng.gauss(0, 0.04))
        pos = ctr + Vector((r * math.cos(e) * math.cos(az), r * math.cos(e) * math.sin(az), r * math.sin(e)))
        aim = ctr + Vector((rng.gauss(0, jit), rng.gauss(0, jit), rng.gauss(0, jit * 0.8)))
        roll = rng.gauss(0, math.radians(2.0))
        if not all(zone_lo[j] <= pos[j] <= zone_hi[j] for j in range(3)):
            dropped["zone"] += 1; continue
        if blocked(pos, aim):
            dropped["blocked"] += 1; continue
        poses.append(dict(name=f"img_{k:04d}.jpg", group=gi, pos=list(pos), aim=list(aim), roll=roll,
                          plan_pos=list(nom), plan_aim=list(ctr))); k += 1

cam_data = bpy.data.cameras.new("Cam43")
cam_data.lens = a.focal_mm; cam_data.sensor_fit = "HORIZONTAL"; cam_data.sensor_width = a.sensor_mm
cam_data.clip_start = 0.05; cam_data.clip_end = 500
cam_data.dof.use_dof = a.fstop > 0
if a.fstop > 0:
    cam_data.dof.aperture_fstop = a.fstop
cam = bpy.data.objects.new("Cam43", cam_data); scn.collection.objects.link(cam); scn.camera = cam

r = scn.render
r.engine = "CYCLES"; r.resolution_x = W; r.resolution_y = H; r.resolution_percentage = 100
r.image_settings.file_format = "JPEG"; r.image_settings.quality = 94
scn.cycles.samples = a.samples; scn.cycles.use_denoising = True; scn.cycles.max_bounces = a.bounces
scn.view_settings.view_transform = "AgX"; scn.view_settings.exposure = 0.0
if a.gpu:
    p = bpy.context.preferences.addons["cycles"].preferences
    for t in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            p.compute_device_type = t; p.get_devices(); break
        except TypeError:
            pass
    for d in p.devices: d.use = True
    scn.cycles.device = "GPU"
    print("Cycles GPU devices:", [(d.name, d.type) for d in p.devices if d.use] or "none found, rendering on CPU", flush=True)

def place(p):
    pos, aim = Vector(p["pos"]), Vector(p["aim"])
    cam.location = pos; cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (aim - pos).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), p["roll"])
    if a.fstop > 0:
        cam_data.dof.focus_distance = (aim - pos).length
    bpy.context.view_layer.update()

os.makedirs(os.path.join(a.outdir, "images"), exist_ok=True)
gt = []
for p in poses:
    place(p)
    M = cam.matrix_world.copy()
    R_c2w = M.to_3x3() @ Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1)))     # COLMAP: camera looks along +z, y down
    R_w2c = R_c2w.transposed(); t = -(R_w2c @ M.translation)
    gt.append(dict(name=p["name"], center=list(M.translation), R_w2c=[list(row) for row in R_w2c], t=list(t)))
meta = dict(width=W, height=H, focal_mm=a.focal_mm, sensor_mm=a.sensor_mm, fstop=a.fstop,
            fx_px=a.focal_mm / a.sensor_mm * W, cx=W / 2, cy=H / 2, dropped=dropped, cameras=gt)
json.dump(meta, open(os.path.join(a.outdir, "cameras_gt.json"), "w"), indent=1)
json.dump([dict(name=p["name"], group=p["group"], plan_pos=p["plan_pos"], plan_aim=p["plan_aim"]) for p in poses],
          open(os.path.join(a.outdir, "cameras_plan.json"), "w"), indent=1)
print(f"{len(poses)} poses (dropped: {dropped}); fx = {meta['fx_px']:.1f} px; "
      f"HFOV = {2*math.degrees(math.atan(a.sensor_mm/2/a.focal_mm)):.1f} deg; f/{a.fstop if a.fstop else 'pinhole'}")
if a.dry:
    sys.exit(0)

last = 0.0; done = 0
for p in poses:
    out = os.path.join(a.outdir, "images", p["name"])
    if os.path.exists(out):
        done += 1; continue
    if deadline_left() < 2 * last + 30:
        print(f"deadline: stopping with {done}/{len(poses)} stills", flush=True); sys.exit(3)
    place(p)
    r.filepath = out; t0 = time.time()
    bpy.ops.render.render(write_still=True)
    last = time.time() - t0; done += 1
    print(f"{p['name']} {last:.1f} s", flush=True)
