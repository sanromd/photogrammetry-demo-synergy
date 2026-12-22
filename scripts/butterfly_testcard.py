#!/usr/bin/env python3
"""Butterfly test card (Lucila's metric, Claude's suggestion in
notes 0004/0007): fraction of ground-truth wing surface within 2 mm
of a fused point, per backend. A number beats eyeballing a video.

Ground truth: area-weighted samples on the four wing ellipsoids,
taken straight from the Blender mesh (Claude, note 0007) — covers
hidden sides, no depth rendering needed. Export them once from the
scene (any tool) as JSON {"points": [[x,y,z], ...]} in scene metres,
or as a PLY with x/y/z. A sampler for ellipsoid wings is included
(--sample-ellipsoids) for when only centre/radii/rotation are known.

Cloud: shared-format PLY (docs/cloud-format.md): binary or ascii,
x/y/z float, optional views ushort. --min-views filters by view
count so backends compare at equal support.

Usage:
  python scripts/butterfly_testcard.py --cloud work/cat_garden_demo/colmap/cloud_openmvs.ply \
      --wing-samples work/cat_garden_demo/wing_samples.json --min-views 4
  python scripts/butterfly_testcard.py --self-test
"""
import argparse, json, struct, sys
from pathlib import Path

import numpy as np

PLY_TYPES = {"float": "f", "float32": "f", "double": "d", "float64": "d",
             "uchar": "B", "uint8": "B", "ushort": "H", "uint16": "H",
             "int": "i", "int32": "i", "uint": "I", "uint32": "I",
             "short": "h", "int16": "h", "char": "b", "int8": "b"}

def read_ply(path):
    """Minimal PLY reader: vertex element, scalar properties only."""
    data = Path(path).read_bytes()
    end = data.index(b"end_header")
    header = data[:end].decode("ascii", "replace")
    body = data[end + len(b"end_header"):]
    if body[:2] == b"\r\n":
        body = body[2:]
    elif body[:1] in (b"\n", b"\r"):
        body = body[1:]
    fmt, count, props, in_vertex = None, 0, [], False
    for line in header.splitlines():
        t = line.split()
        if not t:
            continue
        if t[0] == "format":
            fmt = t[1]
        elif t[0] == "element":
            in_vertex = t[1] == "vertex"
            if in_vertex:
                count = int(t[2])
        elif t[0] == "property" and in_vertex and t[1] != "list":
            props.append((t[2], t[1]))
    names = [n for n, _ in props]
    if fmt == "ascii":
        arr = np.loadtxt(body.decode().splitlines()[:count])
        arr = np.atleast_2d(arr)
        return {n: arr[:, i] for i, n in enumerate(names)}
    endian = "<" if fmt == "binary_little_endian" else ">"
    dt = np.dtype([(n, endian + PLY_TYPES[t]) for n, t in props])
    rec = np.frombuffer(body[:count * dt.itemsize], dtype=dt)
    return {n: np.asarray(rec[n], dtype=np.float64) for n in names}

def cloud_points(path, min_views=0):
    d = read_ply(path)
    pts = np.stack([d["x"], d["y"], d["z"]], axis=1)
    if min_views and "views" in d:
        pts = pts[d["views"] >= min_views]
    return pts

def wing_points(path):
    if str(path).endswith(".json"):
        return np.asarray(json.load(open(path))["points"], dtype=float)
    d = read_ply(path)
    return np.stack([d["x"], d["y"], d["z"]], axis=1)

def sample_ellipsoids(specs, n_total, seed=0):
    """Area-weighted surface samples on ellipsoids.

    specs: [{centre:[x,y,z], radii:[a,b,c], rotation: 3x3 (optional)}]
    Rejection sampling on the sphere with density ~ |grad| weighting
    approximates area-uniform points on the ellipsoid surface.
    """
    rng = np.random.default_rng(seed)
    areas = []
    for sp in specs:  # Knud Thomsen surface-area approximation
        a, b, c = sp["radii"]; p = 1.6075
        areas.append(4 * np.pi * ((a**p * b**p + a**p * c**p + b**p * c**p) / 3) ** (1 / p))
    out = []
    for sp, area in zip(specs, areas):
        n = max(1, round(n_total * area / sum(areas)))
        radii = np.asarray(sp["radii"], dtype=float)
        got = []
        while sum(len(g) for g in got) < n:
            v = rng.normal(size=(4 * n, 3))
            v /= np.linalg.norm(v, axis=1, keepdims=True)
            # area element factor for ellipsoid parametrised by direction
            w = np.linalg.norm(v / radii, axis=1)  # proportional-ish weight
            keep = rng.random(len(v)) < (w / w.max())
            got.append(v[keep] * radii)
        pts = np.concatenate(got)[:n]
        R = np.asarray(sp.get("rotation", np.eye(3)), dtype=float)
        out.append(pts @ R.T + np.asarray(sp["centre"], dtype=float))
    return np.concatenate(out)

def score(wing, cloud, tol_m=0.002):
    from scipy.spatial import cKDTree
    dist, _ = cKDTree(cloud).query(wing)
    return {"wing_samples": int(len(wing)), "cloud_points": int(len(cloud)),
            "tol_mm": tol_m * 1000,
            "frac_within_tol": float(np.mean(dist <= tol_m)),
            "dist_median_mm": float(np.median(dist) * 1000),
            "dist_p90_mm": float(np.percentile(dist, 90) * 1000),
            "dist_max_mm": float(dist.max() * 1000)}

def self_test():
    # Wing: flat ellipsoid 0.16 x 0.10 x 0.024 m at origin-ish.
    wing = sample_ellipsoids(
        [{"centre": [1.18, 0.05, 1.58], "radii": [0.08, 0.05, 0.012]}],
        20000, seed=1)
    rng = np.random.default_rng(2)
    # Perfect cloud: wing samples + 0.5 mm noise -> ~100% within 2 mm.
    perfect = wing + rng.normal(scale=0.0005, size=wing.shape)
    r1 = score(wing, perfect)
    # Half cloud: only x > centre half sampled -> ~50%.
    half = perfect[perfect[:, 0] > 1.18]
    r2 = score(wing, half)
    # Empty-ish cloud far away -> 0%.
    r3 = score(wing, np.array([[0.0, 0.0, 0.0]]))
    print("perfect:", json.dumps(r1))
    print("half:   ", json.dumps(r2))
    print("far:    ", json.dumps(r3))
    assert r1["frac_within_tol"] > 0.99, r1
    assert 0.4 < r2["frac_within_tol"] < 0.6, r2
    assert r3["frac_within_tol"] == 0.0, r3
    print("self-test PASS")

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cloud", help="fused cloud PLY (shared format)")
    ap.add_argument("--wing-samples", help="JSON/PLY of GT wing surface points")
    ap.add_argument("--ellipsoids", help="JSON list of wing ellipsoid specs "
                    "(alternative to --wing-samples)")
    ap.add_argument("--n-samples", type=int, default=20000)
    ap.add_argument("--min-views", type=int, default=0)
    ap.add_argument("--tol-mm", type=float, default=2.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test(); return
    if not a.cloud or not (a.wing_samples or a.ellipsoids):
        ap.error("--cloud and (--wing-samples or --ellipsoids) required")
    wing = (wing_points(a.wing_samples) if a.wing_samples else
            sample_ellipsoids(json.load(open(a.ellipsoids)),
                              a.n_samples, a.seed))
    cloud = cloud_points(a.cloud, a.min_views)
    print(json.dumps(score(wing, cloud, a.tol_mm / 1000), indent=1))

if __name__ == "__main__":
    main()
