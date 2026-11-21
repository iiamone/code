"""Self-checks for the Numba 3D Hilbert implementation.

  1. cross-check every index against a direct numpy transcription of
     Skilling's algorithm (independent code path)
  2. Hamiltonian-path test on 2^3 .. 16^3 cubes
  3. bijection test on a real data block, plus a throughput probe

    python test_hilbert.py
"""
import itertools
import time

import numpy as np

import mtf_core as C


# --------------------------------------------------------------------------
# reference implementation (Skilling 2004), numpy, used only for the check
# --------------------------------------------------------------------------
def _gray2binary(gray):
    shift = 2 ** (int(np.ceil(np.log2(gray.shape[-1]))) - 1)
    while shift > 0:
        padded = np.zeros_like(gray)
        padded[..., shift:] = gray[..., :-shift]
        gray = np.logical_xor(gray, padded)
        shift //= 2
    return gray


def ref_index(coords, bits):
    """Hilbert index of (N, 3) integer coordinates inside a 2^bits cube."""
    n = coords.shape[0]
    raw = np.reshape(coords.astype(">u8").view(np.uint8), (n, 3, 8))
    g = np.unpackbits(raw, axis=-1)[..., -bits:]
    for bit in range(bits):
        for dim in range(3):
            mask = g[:, dim, bit]
            not_mask = np.logical_not(mask)[:, None]
            g[:, 0, bit + 1:] = np.logical_xor(g[:, 0, bit + 1:], mask[:, None])
            flip = np.logical_and(not_mask,
                                  np.logical_xor(g[:, 0, bit + 1:], g[:, dim, bit + 1:]))
            g[:, dim, bit + 1:] = np.logical_xor(g[:, dim, bit + 1:], flip)
            g[:, 0, bit + 1:] = np.logical_xor(g[:, 0, bit + 1:], flip)
    bits_flat = np.reshape(np.swapaxes(g, 1, 2), (n, bits * 3))
    h = _gray2binary(bits_flat)
    weight = (1 << np.arange(3 * bits - 1, -1, -1)).astype(np.uint64)
    return (h.astype(np.uint64) * weight).sum(axis=1)


def check_against_reference(bits, samples=3000, seed=0):
    rng = np.random.default_rng(seed)
    m = 1 << bits
    coords = rng.integers(0, m, size=(samples, 3))
    ref = ref_index(coords.astype(np.uint64), bits)
    mine = C.hilbert3d_index(coords[:, 0].astype(np.int32),
                             coords[:, 1].astype(np.int32),
                             coords[:, 2].astype(np.int32), bits)
    ok = bool(np.array_equal(ref, mine))
    print(f"  bits={bits}: matches reference -> {ok}")
    return ok


def check_hamiltonian(bits):
    m = 1 << bits
    n = m ** 3
    pts = np.array(list(itertools.product(range(m), range(m), range(m))),
                   dtype=np.int32)
    idx = C.hilbert3d_index(pts[:, 0], pts[:, 1], pts[:, 2], bits)
    if np.unique(idx).size != n:
        return False, "index is not a bijection"
    order = np.argsort(idx, kind="stable")
    p = pts[order]
    steps = np.abs(np.diff(p, axis=0)).sum(axis=1)
    if steps.max() != 1:
        return False, f"max manhattan step {steps.max()}"
    if not np.all(p[0] == 0):
        return False, "does not start at a corner"
    return True, "ok"


if __name__ == "__main__":
    print("[1] reference cross-check")
    all_ok = all(check_against_reference(b) for b in (2, 3, 4))

    print("[2] Hamiltonian path")
    for b in (1, 2, 3, 4):
        ok, why = check_hamiltonian(b)
        all_ok = all_ok and ok
        print(f"  {2**b}^3 = {8**b:6d} cells -> {ok} ({why})")

    print("[3] real data block")
    for path in ("data/scene01_position01_view01_ms.npy",):
        try:
            arr = np.load(path, mmap_mode="r")
        except OSError:
            print(f"  {path} not found, skipped")
            continue
        h, w, c = arr.shape
        t = time.perf_counter()
        order = C.hilbert3d_order(h, w, c)
        dt = time.perf_counter() - t
        ok = bool(np.array_equal(np.sort(order), np.arange(h * w * c)))
        all_ok = all_ok and ok
        print(f"  {h}x{w}x{c} = {h*w*c:,} voxels -> bijection {ok}, {dt:.1f} s")

    print("[4] throughput")
    rng = np.random.default_rng(1)
    n = 2_000_000
    xs = rng.integers(0, 2160, n).astype(np.int32)
    ys = rng.integers(0, 1440, n).astype(np.int32)
    zs = rng.integers(0, 16, n).astype(np.int32)
    C.hilbert3d_index(xs[:1000], ys[:1000], zs[:1000], 12)
    t = time.perf_counter()
    C.hilbert3d_index(xs, ys, zs, 12)
    rate = n / (time.perf_counter() - t) / 1e6
    print(f"  {rate:.1f} M voxels/s -> 49.7 M in about {49.7 / rate:.1f} s")

    print("ALL CHECKS PASSED" if all_ok else "SOME CHECKS FAILED")
    if not all_ok:
        raise SystemExit(1)

