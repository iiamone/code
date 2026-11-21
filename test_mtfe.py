"""Checks for MTFE: move a requested item to the front on every even request.

    MTFE rule: the first, third, fifth, ... request to x leaves it in place; the
    second, fourth, ... request moves it to the front.

    python test_mtfe.py
"""
import os

import numpy as np

import mtf_core as C

REAL = "data/scene01_position01_view01_ms.npy"


def literal(seq, alphabet, period=2):
    lst = list(range(alphabet))
    cnt = [0] * alphabet
    out = []
    for s in seq:
        s = int(s)
        pos = lst.index(s)
        out.append(pos)
        cnt[s] += 1
        if cnt[s] % period == 0:
            lst.pop(pos)
            lst.insert(0, s)
    return out


def main():
    ok = True

    print("[1] worked example: seq = [0, 1, 2, 3, 0, 1, 0, 1, 2], alphabet = 4")
    seq = [0, 1, 2, 3, 0, 1, 0, 1, 2]
    ref = literal(seq, 4)
    fast = C.mtfe_encode(np.array(seq, np.uint16), 4).tolist()
    print(f"  MTFE: {fast}   (MTF would be {C.mtf_encode(np.array(seq, np.uint16), 4).tolist()})")
    same = ref == fast
    ok = ok and same
    print(f"  matches the rule: {same}")

    print("\n[2] literal vs implementation, several alphabets")
    rng = np.random.default_rng(0)
    for alphabet, n in [(4, 400), (8, 800), (16, 1200), (32, 1500), (64, 2000), (256, 3000)]:
        s = rng.integers(0, alphabet, n).astype(np.uint16)
        same = literal(s.tolist(), alphabet) == C.mtfe_encode(s, alphabet).tolist()
        ok = ok and same
        print(f"  alphabet={alphabet:3d} n={n:5d} identical: {same}")

    print("\n[3] period = 1 reproduces MTF")
    s = rng.integers(0, 64, 5000).astype(np.uint16)
    same = bool(np.array_equal(C.mtf_period_encode(s, 64, 1), C.mtf_encode(s, 64)))
    ok = ok and same
    print(f"  identical: {same}")

    print("\n[4] round trip")
    n = 20000
    s = rng.integers(0, 256, n).astype(np.uint16)
    ranks = C.mtfe_encode(s, 256)
    back = C.mtfe_decode(ranks, 256)
    same = np.array_equal(back, s)
    ok = ok and same
    print(f"  {n} symbols, exact reconstruction: {same}")

    print("\n[5] real data slice")
    if not os.path.exists(REAL):
        print(f"  skipped: {REAL} not found")
    else:
        arr = np.load(REAL)
        s = np.ascontiguousarray(arr.transpose(2, 0, 1)).reshape(-1)[:2_000_000]
        m = C.mtfe_encode(s, 65536)
        t = C.mtf_encode(s, 65536)
        print(f"  2M symbols: mean rank MTFE {float(m.mean()):.0f} vs MTF {float(t.mean()):.0f}, "
              f"differ at {float((m != t).mean()) * 100:.1f}% of positions")

    print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
