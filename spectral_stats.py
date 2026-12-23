"""Spectral-penalty measurement used in REPORT.md §3.2.

For each cube we measure the order-0 entropy of a horizontal neighbour difference
(spatial dH) and of an adjacent-band difference (spectral dH); their difference is the
spectral penalty used to explain the sign of the 3D-Hilbert effect.  The mosaic dataset
is averaged over its eight scenes; CAVE and Pavia each contain one cube.

    python spectral_stats.py [cube.npy ...]
"""
import glob
import os
import sys

import numpy as np


def entropy(x):
    x = np.asarray(x).ravel().astype(np.int64)
    x = x - x.min()
    counts = np.bincount(x)
    p = counts[counts > 0] / x.size
    return float(-(p * np.log2(p)).sum())


def measure(path):
    a = np.load(path)
    if a.dtype != np.uint16:
        a = a.astype(np.uint16)
    h, w, c = a.shape
    sub = a[::4]                                  # every 4th row keeps the estimate honest
    spatial = entropy(np.diff(sub, axis=1))
    spectral = entropy(np.diff(sub, axis=2))
    step = max(1, (h * w) // 20000)               # subsample pixels for the correlations
    px = a.reshape(-1, c)[::step].astype(np.float32)
    cors = []
    for b in range(c - 1):
        x, y = px[:, b], px[:, b + 1]
        sx, sy = x.std(), y.std()
        cors.append(float(np.corrcoef(x, y)[0, 1]) if sx > 0 and sy > 0 else 0.0)
    eq = float((a[:, :, 1:] == a[:, :, :-1]).mean()) * 100.0
    return spatial, spectral, float(np.mean(cors)), eq


def dataset_of(name):
    base = os.path.basename(name)
    if base.startswith("scene"):
        return "MS-mosaic"
    if base.startswith("glass"):
        return "CAVE"
    if base.startswith("pavia"):
        return "Pavia"
    return "other"


def main(paths):
    groups = {}
    for p in paths:
        groups.setdefault(dataset_of(p), []).append(p)
    print(f"{'Dataset':10s} {'Cubes':>5s} {'Spatial dH':>11s} {'Spectral dH':>12s} "
          f"{'Penalty':>9s} {'Adjacent r':>11s} {'Exact-eq %':>10s}")
    for ds in ("MS-mosaic", "CAVE", "Pavia"):
        files = sorted(groups.get(ds, []))
        if not files:
            continue
        sp, se, r, eq = [], [], [], []
        for f in files:
            a, b, c, d = measure(f)
            sp.append(a)
            se.append(b)
            r.append(c)
            eq.append(d)
            print(f"  {os.path.basename(f):36s} spatial={a:6.3f} spectral={b:6.3f} "
                  f"penalty={b - a:+.3f}")
        print(f"{ds:10s} {len(files):5d} {np.mean(sp):11.2f} {np.mean(se):12.2f} "
              f"{np.mean(se) - np.mean(sp):+9.2f} {np.mean(r):11.3f} {np.mean(eq):10.2f}")
    print("\n(MS-mosaic rows are means over the listed scenes; CAVE and Pavia each have one cube.)")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        args = sorted(glob.glob("data/scene*.npy")) + sorted(glob.glob("data/glass*.npy")) + \
               sorted(glob.glob("data/pavia*.npy"))
    if not args:
        print("usage: python spectral_stats.py cube1.npy [cube2.npy ...]")
        raise SystemExit(2)
    main(args)
