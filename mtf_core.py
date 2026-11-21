"""Core list-update primitives (Numba-accelerated) used by run_pipeline.py.

Only numpy + numba are required.  All routines are exact (lossless): the
decoder inverts the encoder symbol-for-symbol.
"""
import numpy as np
from numba import njit, prange


@njit(cache=True)
def _bit_build(bit, n):
    for i in range(1, n + 1):
        j = i + (i & -i)
        if j <= n:
            bit[j] += bit[i]


@njit(cache=True)
def _bit_select(bit, size, k):
    """Smallest 0-based slot p with prefix_sum(p+1) >= k."""
    pos = 0
    step = 1
    while (step << 1) <= size:
        step <<= 1
    while step > 0:
        nxt = pos + step
        if nxt <= size and bit[nxt] < k:
            pos = nxt
            k -= bit[nxt]
        step >>= 1
    return pos  # 0-based slot


@njit(cache=True)
def mtf_encode(seq, alphabet):
    """Exact MTF ranks (uint16).  O(log n) per symbol via a Fenwick tree."""
    n = seq.size
    size = n + alphabet + 2
    bit = np.zeros(size + 1, dtype=np.int32)
    place = np.empty(alphabet, dtype=np.int64)
    for s in range(alphabet):
        p = n + s
        place[s] = p
        bit[p + 1] += 1
    _bit_build(bit, size)

    out = np.empty(n, dtype=np.uint16)
    front = n - 1
    for k in range(n):
        s = seq[k]
        p = place[s]
        i = p + 1
        r = 0
        while i > 0:
            r += bit[i]
            i -= i & -i
        out[k] = r - 1
        i = p + 1
        while i <= size:
            bit[i] -= 1
            i += i & -i
        place[s] = front
        i = front + 1
        while i <= size:
            bit[i] += 1
            i += i & -i
        front -= 1
    return out


@njit(cache=True)
def mtf_decode(ranks, alphabet):
    """Exact inverse of mtf_encode (used for the lossless round-trip check)."""
    n = ranks.size
    size = n + alphabet + 2
    bit = np.zeros(size + 1, dtype=np.int32)
    sym_at = np.empty(size + 1, dtype=np.uint16)
    for s in range(alphabet):
        p = n + s
        sym_at[p] = s
        bit[p + 1] += 1
    _bit_build(bit, size)
    out = np.empty(n, dtype=np.uint16)
    front = n - 1
    for k in range(n):
        r = ranks[k]
        p = _bit_select(bit, size, r + 1)
        s = sym_at[p]
        out[k] = s
        i = p + 1
        while i <= size:
            bit[i] -= 1
            i += i & -i
        sym_at[front] = s
        i = front + 1
        while i <= size:
            bit[i] += 1
            i += i & -i
        front -= 1
    return out


@njit(cache=True)
def transpose_encode(seq, alphabet):
    """Transpose (swap-with-predecessor) list update, O(1) per access."""
    n = seq.size
    prev = np.empty(alphabet, dtype=np.int32)
    nxt = np.empty(alphabet, dtype=np.int32)
    pos = np.empty(alphabet, dtype=np.int32)
    for i in range(alphabet):
        prev[i] = i - 1
        nxt[i] = i + 1
        pos[i] = i
    out = np.empty(n, dtype=np.uint16)
    for k in range(n):
        s = seq[k]
        p = pos[s]
        out[k] = p
        a = prev[s]
        if a >= 0:
            pp = prev[a]
            nn = nxt[s]
            if pp >= 0:
                nxt[pp] = s
            prev[s] = pp
            nxt[s] = a
            prev[a] = s
            nxt[a] = nn
            if nn < alphabet:
                prev[nn] = a
            pos[s] = p - 1
            pos[a] = p
    return out


@njit(cache=True)
def order0_entropy(seq, alphabet):
    counts = np.zeros(alphabet, dtype=np.int64)
    n = seq.size
    for i in range(n):
        counts[seq[i]] += 1
    h = 0.0
    for s in range(alphabet):
        c = counts[s]
        if c > 0:
            p = c / n
            h -= p * np.log2(p)
    return h

# --------------------------------------------------------------------------
# 3D Hilbert curve (John Skilling, "Programming the Hilbert curve", 2004)
# --------------------------------------------------------------------------
@njit(parallel=True, cache=True)
def hilbert3d_index(xs, ys, zs, bits):
    """Hilbert index of each point inside a 2^bits cube (vectorised per point).

    The index is stored as uint64: three axes of `bits` each need 3*bits bits,
    so bits <= 21 fits without touching the sign bit (2**21 per axis).
    """
    if bits > 21:
        raise ValueError("hilbert3d_index supports at most 21 bits per axis")
    n = xs.size
    out = np.empty(n, dtype=np.uint64)
    one = np.int64(1)
    uone = np.uint64(1)
    full = (one << np.int64(bits)) - one
    for i in prange(n):
        x = np.int64(xs[i])
        y = np.int64(ys[i])
        z = np.int64(zs[i])
        g0 = np.int64(0)
        g1 = np.int64(0)
        g2 = np.int64(0)
        for k in range(bits):
            sh = bits - 1 - k
            b = one << np.int64(k)
            if (x >> sh) & one:
                g0 |= b
            if (y >> sh) & one:
                g1 |= b
            if (z >> sh) & one:
                g2 |= b
        for bit in range(bits):
            hi = full & ~((one << np.int64(bit + 1)) - one)
            m = (g0 >> bit) & one
            if m:
                g0 ^= hi
            m = (g1 >> bit) & one
            if m:
                g0 ^= hi
            else:
                diff = (g0 ^ g1) & hi
                g0 ^= diff
                g1 ^= diff
            m = (g2 >> bit) & one
            if m:
                g0 ^= hi
            else:
                diff = (g0 ^ g2) & hi
                g0 ^= diff
                g2 ^= diff
        h = np.uint64(0)
        for k in range(bits):
            h = (h << uone) | np.uint64((g0 >> k) & one)
            h = (h << uone) | np.uint64((g1 >> k) & one)
            h = (h << uone) | np.uint64((g2 >> k) & one)
        h ^= h >> uone
        h ^= h >> np.uint64(2)
        h ^= h >> np.uint64(4)
        h ^= h >> np.uint64(8)
        h ^= h >> np.uint64(16)
        h ^= h >> np.uint64(32)
        out[i] = h
    return out


def hilbert3d_order(h, w, c):
    """Traversal order of an h x w x c block along a true 3D Hilbert curve.

    The block is embedded in the smallest 2**bits cube that contains it
    (bits = ceil(log2(max(h, w, c)))), every voxel is mapped to its Hilbert
    index and the voxels are sorted by that index.  Padding voxels are never
    visited, so the returned order is a bijection over h*w*c elements.
    """
    bits = max(1, int(np.ceil(np.log2(max(h, w, c)))))
    hh = np.repeat(np.arange(h, dtype=np.int32), w * c)
    ww = np.tile(np.repeat(np.arange(w, dtype=np.int32), c), h)
    cc = np.tile(np.arange(c, dtype=np.int32), h * w)
    idx = hilbert3d_index(hh, ww, cc, bits)
    del hh, ww, cc
    order = np.argsort(idx, kind="stable")
    del idx
    return order


# --------------------------------------------------------------------------
# Timestamp and MTFE
# --------------------------------------------------------------------------
@njit(cache=True)
def _bit_add(bit, i, v):
    n = bit.size - 1
    while i <= n:
        bit[i] += v
        i += i & -i


@njit(cache=True)
def _bit_sum(bit, i):
    s = 0
    while i > 0:
        s += bit[i]
        i -= i & -i
    return s


@njit(cache=True)
def timestamp_encode(seq, alphabet):
    """Timestamp list update (Albers, 1998).

    Rule: the first request to an item x leaves it in place; on every later
    request, let p be the time of the preceding request to x.  Find the first
    item y before x that has been requested at most once since p, and move x
    immediately in front of y; if there is no such y, leave x where it is.

    Direct implementation of that rule needs a search through the list on every
    request.  The implementation below uses an ordering property due to Schulz
    (ISAAC 1998, LNCS 1533, "Two New Families of List Update Algorithms"): the
    list is always ordered by the time of the *second* most recent request to
    each item (l2), descending, with items that were never requested twice
    (l2 = -1) keeping their original order:

        position of x = #{items with l2 > l2[x]}                        (l2[x] >= 0)
        position of x = #{items with l2 >= 0} + #{l2 = -1 and id < x}   (l2[x] == -1)

    Two Fenwick trees answer these counts in O(log n), which is O(1) memory per
    symbol and the same throughput as MTF.  The invariant and the resulting
    index stream are checked against a literal implementation of the rule in
    test_timestamp.py.
    """
    n = seq.size
    bit_t = np.zeros(n + 3, dtype=np.int32)          # l2 values, index = l2 + 2
    bit_s = np.zeros(alphabet + 1, dtype=np.int32)   # l2 = -1 group, index = id + 1
    last = np.full(alphabet, -1, dtype=np.int32)
    l2 = np.full(alphabet, -1, dtype=np.int32)

    neg = alphabet
    for s in range(alphabet):
        _bit_add(bit_s, s + 1, 1)

    out = np.empty(n, dtype=np.uint16)
    for k in range(n):
        s = seq[k]
        q = l2[s]
        if q >= 0:
            out[k] = (alphabet - neg) - _bit_sum(bit_t, q + 2)
        else:
            out[k] = (alphabet - neg) + _bit_sum(bit_s, s)

        if q >= 0:
            _bit_add(bit_t, q + 2, -1)
        else:
            _bit_add(bit_s, s + 1, -1)
            neg -= 1

        p = last[s]
        l2[s] = p
        if p >= 0:
            _bit_add(bit_t, p + 2, 1)
        else:
            _bit_add(bit_s, s + 1, 1)
            neg += 1
        last[s] = k
    return out


@njit(cache=True)
def mtf_period_encode(seq, alphabet, period):
    """Move-to-front on every `period`-th request to an item.

    period = 1 is ordinary MTF; period = 2 is MTFE (the second, fourth, ...
    request to x moves it to the front, while the first, third, ... requests
    leave it where it is); a very large period approaches "never move".
    """
    n = seq.size
    size = n + alphabet + 2
    bit = np.zeros(size + 1, dtype=np.int32)
    place = np.empty(alphabet, dtype=np.int64)
    for s in range(alphabet):
        p = n + s
        place[s] = p
        bit[p + 1] += 1
    _bit_build(bit, size)

    cnt = np.zeros(alphabet, dtype=np.int32)
    out = np.empty(n, dtype=np.uint16)
    front = n - 1
    for k in range(n):
        s = seq[k]
        p = place[s]
        i = p + 1
        r = 0
        while i > 0:
            r += bit[i]
            i -= i & -i
        out[k] = r - 1

        cnt[s] += 1
        if cnt[s] % period == 0:
            i = p + 1
            while i <= size:
                bit[i] -= 1
                i += i & -i
            place[s] = front
            i = front + 1
            while i <= size:
                bit[i] += 1
                i += i & -i
            front -= 1
    return out


@njit(cache=True)
def mtfe_encode(seq, alphabet):
    """MTFE: move an item to the front on every even request to it."""
    return mtf_period_encode(seq, alphabet, 2)


@njit(cache=True)
def mtfe_decode(ranks, alphabet):
    """Inverse of mtfe_encode (replays the same move rule)."""
    n = ranks.size
    size = n + alphabet + 2
    bit = np.zeros(size + 1, dtype=np.int32)
    sym_at = np.empty(size + 1, dtype=np.uint16)
    for s in range(alphabet):
        p = n + s
        sym_at[p] = s
        bit[p + 1] += 1
    _bit_build(bit, size)

    cnt = np.zeros(alphabet, dtype=np.int32)
    out = np.empty(n, dtype=np.uint16)
    front = n - 1
    for k in range(n):
        r = ranks[k]
        p = _bit_select(bit, size, r + 1)
        s = sym_at[p]
        out[k] = s
        cnt[s] += 1
        if cnt[s] % 2 == 0:
            i = p + 1
            while i <= size:
                bit[i] -= 1
                i += i & -i
            sym_at[front] = s
            i = front + 1
            while i <= size:
                bit[i] += 1
                i += i & -i
            front -= 1
    return out


