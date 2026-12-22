"""Small helpers shared by the stages: scene contract, deadline, and the cloud-format PLY writer."""
import json, os, time
import numpy as np

def load_scene(path):
    return json.load(open(path))

def deadline_left():
    """Seconds left before PG_DEADLINE (Unix time), or infinity when it is not set."""
    d = os.environ.get("PG_DEADLINE")
    return float("inf") if not d else float(d) - time.time()

def out_of_time(margin_s=0.0):
    return deadline_left() < margin_s

def in_box(P, box):
    lo, hi = np.array(box["min"]), np.array(box["max"])
    return np.all((P >= lo) & (P <= hi), axis=-1)

def near_spheres(P, spheres, scale=1.0):
    """True for points within any sphere [x, y, z, r] (radius times scale)."""
    m = np.zeros(len(P), bool)
    for x, y, z, r in spheres:
        m |= np.linalg.norm(P - [x, y, z], axis=1) < r * scale
    return m

def write_cloud_ply(fn, xyz, rgb, views, size=None, normals=None, conf=None):
    """Binary little-endian PLY in the shared cloud format (docs/cloud-format.md)."""
    n = len(xyz)
    fields = [("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("red", "u1"), ("green", "u1"), ("blue", "u1"), ("views", "<u2")]
    if normals is not None: fields += [("nx", "<f4"), ("ny", "<f4"), ("nz", "<f4")]
    if conf is not None: fields += [("conf", "<f4")]
    if size is not None: fields += [("size", "<f4")]
    v = np.empty(n, dtype=fields)
    v["x"], v["y"], v["z"] = xyz.T
    v["red"], v["green"], v["blue"] = rgb.T
    v["views"] = np.minimum(views, 65535)
    if normals is not None: v["nx"], v["ny"], v["nz"] = normals.T
    if conf is not None: v["conf"] = conf
    if size is not None: v["size"] = size
    tname = {"<f4": "float", "u1": "uchar", "<u2": "ushort"}
    hdr = "ply\nformat binary_little_endian 1.0\n" + f"element vertex {n}\n" + "".join(f"property {tname[t]} {k}\n" for k, t in fields) + "end_header\n"
    with open(fn, "wb") as f:
        f.write(hdr.encode()); f.write(v.tobytes())

def read_cloud_ply(fn):
    with open(fn, "rb") as f:
        props, n, binary = [], 0, False
        while True:
            line = f.readline().decode().strip()
            if line.startswith("format"): binary = "binary_little_endian" in line
            elif line.startswith("element vertex"): n = int(line.split()[-1])
            elif line.startswith("property"):
                t, k = line.split()[1:3]
                props.append((k, {"float": "<f4", "uchar": "u1", "ushort": "<u2", "double": "<f8", "int": "<i4", "uint": "<u4"}[t]))
            elif line == "end_header": break
        if binary:
            return np.frombuffer(f.read(np.dtype(props).itemsize * n), dtype=np.dtype(props), count=n)
        return np.loadtxt(f, dtype=np.dtype(props), max_rows=n)
