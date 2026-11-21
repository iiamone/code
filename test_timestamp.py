"""Checks for the Timestamp list-update implementation (Albers, 1998).

The rule implemented here is:

    the first request to an item x leaves it in place; on every later request,
    with p the time of the preceding request to x, find the first item y before
    x that has been requested at most once since p and move x immediately in
    front of y; if no such y exists, leave x in place.

The script compares the O(log n) implementation with a literal implementation
of that rule, checks a small round trip, and shows the difference from MTF.

    python test_timestamp.py
"""
import os

import numpy as np

import mtf_core as C

REAL = "data/scene01_position01_view01_ms.npy"


def literal(seq, alphabet, trace=False):
    """Literal implementation: keep the list, scan it on every request."""
    lst = list(range(alphabet))
    last = [-1] * alphabet
    l2 = [-1] * alphabet
    out = []
    for t, s in enumerate(seq):
        s = int(s)
        pos = lst.index(s)
        out.append(pos)
        p = last[s]
        if p >= 0:
            y = -1
            for j in range(pos):
                if l2[lst[j]] <= p:
                    y = j
                    break
            if trace:
                print(f"    request {s} at position {pos}, previous request {p}, "
                      f"moved before {'item ' + str(lst[y]) if y >= 0 else 'nothing'}")
            if y >= 0:
                lst.pop(pos)
                lst.insert(y, s)
        l2[s] = p
        last[s] = t
    return out


def decode(ranks, alphabet):
    """Replay the list rule to recover the symbol sequence from the ranks."""
    lst = list(range(alphabet))
    last = [-1] * alphabet
    l2 = [-1] * alphabet
    out = []
    for t, pos in enumerate(ranks):
        s = lst[int(pos)]
        out.append(s)
        p = last[s]
        if p >= 0:
            y = -1
            for j in range(int(pos)):
                if l2[lst[j]] <= p:
                    y = j
                    break
            if y >= 0:
                lst.pop(int(pos))
                lst.insert(y, s)
        l2[s] = p
        last[s] = t
    return out


def main():
    ok = True

    print("[1] worked example: seq = [3, 1, 2, 1], alphabet = 4")
    seq = [3, 1, 2, 1]
    ref = literal(seq, 4, trace=True)
    fast = C.timestamp_encode(np.array(seq, np.uint16), 4).tolist()
    mtf = C.mtf_encode(np.array(seq, np.uint16), 4).tolist()
    print(f"  Timestamp : {fast}")
    print(f"  MTF       : {mtf}")
    same = ref == fast
    ok = ok and same
    print(f"  matches the definition: {same}; different from MTF: {fast != mtf}")

    print("\n[2] literal implementation vs O(log n) implementation")
    rng = np.random.default_rng(0)
    for alphabet, n in [(4, 400), (8, 800), (16, 1200), (32, 1500), (64, 2000), (256, 3000)]:
        s = rng.integers(0, alphabet, n).astype(np.uint16)
        same = literal(s.tolist(), alphabet) == C.timestamp_encode(s, alphabet).tolist()
        ok = ok and same
        print(f"  alphabet={alphabet:3d} n={n:5d} identical: {same}")

    print("\n[3] round trip on a small block")
    n = 20000
    s = rng.integers(0, 256, n).astype(np.uint16)
    ranks = C.timestamp_encode(s, 256)
    back = decode(ranks.tolist(), 256)
    same = np.array_equal(np.array(back, dtype=np.uint16), s)
    ok = ok and same
    print(f"  {n} symbols, exact reconstruction: {same}")

    print("\n[4] real data slice")
    if not os.path.exists(REAL):
        print(f"  skipped: {REAL} not found")
    else:
        arr = np.load(REAL)
        s = np.ascontiguousarray(arr.transpose(2, 0, 1)).reshape(-1)[:2_000_000]
        ts = C.timestamp_encode(s, 65536)
        mt = C.mtf_encode(s, 65536)
        diff = float((ts != mt).mean()) * 100
        print(f"  2M symbols: {diff:.1f}% of positions differ from MTF, "
              f"mean rank {float(ts.mean()):.0f} (MTF {float(mt.mean()):.0f})")

    print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
