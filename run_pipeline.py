"""run_pipeline.py - measured pipeline for the EECS 6111 list-update study.

    python run_pipeline.py scene01_...npy glass_tiles_ms.npy pavia_university.npy

For every input cube and every linearisation (BSQ / BIP / 3D Hilbert) the
script runs the full 3 x 5 matrix:

    Move-To-Front (MTF), Timestamp, MTFE, Transpose,
    Direct Entropy Coding Baseline

A Morton (Z-order) traversal is also implemented and can be selected with
--linearisations Morton; it is only a locality reference and is not part of the
default experiment matrix.

and records the four metrics required by the spec:

  1. locality / hit rate  : share of requests whose list index is in the top
                            5% / 10% of the alphabet (plus the full CDF, written
                            to --locality-out for the dashboard)
  2. theoretical cost     : average log2 access cost
  3. compression          : order-0 entropy of the list-update index stream
                            (byte-exact size and ratio vs. the 16-bit raw)
  4. execution time       : wall clock of the list-update pass

Every Numba kernel is warmed up once before any measurement.  Tiny inputs are
measured as the median of several repetitions.

Optional companion outputs (used by the dashboard):
    --locality-out locality.csv   cumulative hit rate vs. list position
    --bands-out    bands.csv      per-band gain of MTF over raw order-0 coding
"""
import argparse
import csv
import os
import time

import numpy as np

import mtf_core as C

ALPHABET = 65536
CDF_POSITIONS = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048,
                 4096, 8192, 16384, 32768, 65536]

CSV_FIELDS = ["dataset", "file", "linearisation", "algorithm", "n_symbols",
              "alphabet_used", "h_symbols_bits", "h_index_bits", "avg_rank",
              "hit_top5pct", "hit_top10pct", "avg_log2_cost",
              "compressed_bytes", "raw_bytes", "ratio", "baseline_ratio",
              "encode_s", "repeat", "lossless"]
LOC_FIELDS = ["dataset", "file", "linearisation", "algorithm", "position", "cum"]
BAND_FIELDS = ["dataset", "file", "linearisation", "algorithm", "band",
               "h_symbols_bits", "h_index_bits", "gain_pct"]


def dataset_of(fname):
    if fname.startswith("scene"):
        return "MS-mosaic"
    if fname.startswith("glass"):
        return "CAVE"
    if fname.startswith("pavia"):
        return "Pavia"
    return "other"


# --------------------------------------------------------------------------
# warm-up
# --------------------------------------------------------------------------
def warmup():
    a = np.array([0, 1, 0, 2, 1, 3, 3, 0], dtype=np.uint16)
    C.order0_entropy(a, 65536)
    C.mtf_encode(a, 65536)
    C.mtf_decode(C.mtf_encode(a, 65536), 65536)
    C.transpose_encode(a, 65536)
    C.timestamp_encode(a, 65536)
    C.mtfe_encode(a, 65536)
    xs = np.array([0, 1, 2], dtype=np.int32)
    C.hilbert3d_index(xs, xs, xs, 2)


def repeat_for(n):
    return max(1, min(50, int(4_000_000 / max(n, 1))))


def timed(fn, repeat):
    out = None
    times = []
    for _ in range(repeat):
        t = time.perf_counter()
        out = fn()
        times.append(time.perf_counter() - t)
    return out, float(np.median(times))


# --------------------------------------------------------------------------
# linearisation: returns (sequence, band index of every position)
# --------------------------------------------------------------------------
def serialise_bsq(arr):
    h, w, c = arr.shape
    seq = np.ascontiguousarray(arr.transpose(2, 0, 1)).reshape(-1)
    return seq, np.repeat(np.arange(c, dtype=np.uint16), h * w)


def serialise_bip(arr):
    h, w, c = arr.shape
    seq = np.ascontiguousarray(arr.reshape(-1))
    return seq, np.tile(np.arange(c, dtype=np.uint16), h * w)


def serialise_hilbert(arr):
    h, w, c = arr.shape
    order = C.hilbert3d_order(h, w, c)
    seq = np.ascontiguousarray(arr.reshape(-1)[order])
    bands = np.tile(np.arange(c, dtype=np.uint16), h * w)[order]
    return seq, bands


def serialise_morton(arr):
    h, w, c = arr.shape
    n = h * w * c
    hh = np.repeat(np.arange(h, dtype=np.uint64), w * c)
    ww = np.tile(np.repeat(np.arange(w, dtype=np.uint64), c), h)
    cc = np.tile(np.arange(c, dtype=np.uint64), h * w)
    key = np.zeros(n, dtype=np.uint64)
    for i in range(max(h, w, c).bit_length()):
        key |= ((hh >> np.uint64(i)) & np.uint64(1)) << np.uint64(3 * i)
        key |= ((ww >> np.uint64(i)) & np.uint64(1)) << np.uint64(3 * i + 1)
        key |= ((cc >> np.uint64(i)) & np.uint64(1)) << np.uint64(3 * i + 2)
    del hh, ww, cc
    order = np.argsort(key, kind="stable")
    del key
    seq = np.ascontiguousarray(arr.reshape(-1)[order])
    bands = np.tile(np.arange(c, dtype=np.uint16), h * w)[order]
    return seq, bands


LINEARISATIONS = {"BSQ": serialise_bsq, "BIP": serialise_bip,
                  "3D Hilbert": serialise_hilbert, "Morton": serialise_morton}


# --------------------------------------------------------------------------
# metrics
# --------------------------------------------------------------------------
def metrics_from_ranks(ranks, n):
    hist = np.bincount(ranks, minlength=ALPHABET).astype(np.float64)
    p = hist[hist > 0] / n
    h = float(-(p * np.log2(p)).sum())
    cum = np.cumsum(hist) / n
    return dict(h_index=h,
                hit_top5pct=float(cum[int(0.05 * ALPHABET) - 1]),
                hit_top10pct=float(cum[int(0.10 * ALPHABET) - 1]),
                avg_log2_cost=float((hist * np.log2(np.arange(ALPHABET) + 1.0)).sum() / n),
                avg_rank=float(ranks.mean()))


def cdf_points(ranks, n):
    hist = np.bincount(ranks, minlength=ALPHABET).astype(np.float64)
    cum = np.cumsum(hist) / n
    return [(p, float(cum[p - 1])) for p in CDF_POSITIONS]


def band_gains(seq, ranks, bands_idx, n_bands):
    rows = []
    for b in range(n_bands):
        sel = bands_idx == b
        if not sel.any():
            continue
        hb = C.order0_entropy(seq[sel], ALPHABET)
        hr = C.order0_entropy(ranks[sel], ALPHABET)
        rows.append((b + 1, round(hb, 4), round(hr, 4),
                     round((hb - hr) / hb * 100.0, 4) if hb > 0 else 0.0))
    return rows


def safe_ratio(n_symbols, n_bytes):
    """Raw / compressed ratio; a degenerate stream of zero bytes reports 0.0."""
    return round(n_symbols * 2 / n_bytes, 4) if n_bytes > 0 else 0.0


def process(path, lin, max_symbols=None):
    arr = np.load(path)
    if arr.ndim != 3:
        raise ValueError(f"{path}: expected H x W x C, got {arr.shape}")
    arr = arr.astype(np.uint16, copy=False)
    assert ALPHABET <= 65536, "ranks are uint16, so ALPHABET must be <= 65536"

    c = arr.shape[2]
    seq, bands_idx = LINEARISATIONS[lin](arr)
    if max_symbols and seq.size > max_symbols:
        seq = np.ascontiguousarray(seq[:max_symbols])
        bands_idx = bands_idx[:max_symbols]
    n = seq.size
    if seq.size and int(seq.max()) >= ALPHABET:
        raise ValueError(f"{path}: symbol {int(seq.max())} exceeds ALPHABET={ALPHABET}")
    h_sym = C.order0_entropy(seq, ALPHABET)
    baseline_bytes = n * h_sym / 8.0
    repeat = repeat_for(n)
    fname = os.path.basename(path)
    ds = dataset_of(fname)
    uniq = int(np.unique(seq).size)

    rows, loc_rows, band_rows = [], [], []
    base = dict(dataset=ds, file=fname, linearisation=lin, n_symbols=n,
                h_symbols_bits=round(h_sym, 4), alphabet_used=uniq,
                baseline_ratio=safe_ratio(n, baseline_bytes),
                raw_bytes=int(n * 2))

    # --- MTF ---
    ranks, enc_s = timed(lambda: C.mtf_encode(seq, ALPHABET), repeat)
    m = metrics_from_ranks(ranks, n)
    comp = n * m["h_index"] / 8.0
    k = min(n, 2_000_000)
    ok = bool(np.array_equal(C.mtf_decode(ranks[:k], ALPHABET), seq[:k]))
    rows.append(dict(base, algorithm="MTF", h_index_bits=round(m["h_index"], 4),
                     avg_rank=round(m["avg_rank"], 1),
                     hit_top5pct=round(m["hit_top5pct"], 4),
                     hit_top10pct=round(m["hit_top10pct"], 4),
                     avg_log2_cost=round(m["avg_log2_cost"], 4),
                     compressed_bytes=int(comp),
                     ratio=safe_ratio(n, comp), encode_s=round(enc_s, 6),
                     repeat=repeat, lossless=ok))

    for pos, cum in cdf_points(ranks, n):
        loc_rows.append(dict(dataset=ds, file=fname, linearisation=lin,
                             algorithm="MTF", position=pos, cum=round(cum, 5)))
    for b, hb, hr, gain in band_gains(seq, ranks, bands_idx, c):
        band_rows.append(dict(dataset=ds, file=fname, linearisation=lin,
                              algorithm="MTF", band=b, h_symbols_bits=hb,
                              h_index_bits=hr, gain_pct=gain))

    # --- Timestamp (Albers 1998 list update, distinct from MTF) ---
    ranks_ts, enc_s = timed(lambda: C.timestamp_encode(seq, ALPHABET), repeat)
    m_ts = metrics_from_ranks(ranks_ts, n)
    comp_ts = n * m_ts["h_index"] / 8.0
    rows.append(dict(base, algorithm="Timestamp",
                     h_index_bits=round(m_ts["h_index"], 4),
                     avg_rank=round(m_ts["avg_rank"], 1),
                     hit_top5pct=round(m_ts["hit_top5pct"], 4),
                     hit_top10pct=round(m_ts["hit_top10pct"], 4),
                     avg_log2_cost=round(m_ts["avg_log2_cost"], 4),
                     compressed_bytes=int(comp_ts),
                     ratio=safe_ratio(n, comp_ts),
                     encode_s=round(enc_s, 6), repeat=repeat, lossless="n/a"))

    # --- MTFE (move to the front on every even request) ---
    ranks_m, enc_s = timed(lambda: C.mtfe_encode(seq, ALPHABET), repeat)
    m_m = metrics_from_ranks(ranks_m, n)
    comp_m = n * m_m["h_index"] / 8.0
    ok_m = bool(np.array_equal(C.mtfe_decode(ranks_m[:k], ALPHABET), seq[:k]))
    rows.append(dict(base, algorithm="MTFE",
                     h_index_bits=round(m_m["h_index"], 4),
                     avg_rank=round(m_m["avg_rank"], 1),
                     hit_top5pct=round(m_m["hit_top5pct"], 4),
                     hit_top10pct=round(m_m["hit_top10pct"], 4),
                     avg_log2_cost=round(m_m["avg_log2_cost"], 4),
                     compressed_bytes=int(comp_m),
                     ratio=safe_ratio(n, comp_m),
                     encode_s=round(enc_s, 6), repeat=repeat, lossless=ok_m))

    # --- Transpose ---
    tr, enc_s = timed(lambda: C.transpose_encode(seq, ALPHABET), repeat)
    m2 = metrics_from_ranks(tr, n)
    comp2 = n * m2["h_index"] / 8.0
    rows.append(dict(base, algorithm="Transpose",
                     h_index_bits=round(m2["h_index"], 4),
                     avg_rank=round(m2["avg_rank"], 1),
                     hit_top5pct=round(m2["hit_top5pct"], 4),
                     hit_top10pct=round(m2["hit_top10pct"], 4),
                     avg_log2_cost=round(m2["avg_log2_cost"], 4),
                     compressed_bytes=int(comp2),
                     ratio=safe_ratio(n, comp2),
                     encode_s=round(enc_s, 6), repeat=repeat, lossless="n/a"))

    # --- Baseline ---
    _, enc_s = timed(lambda: C.order0_entropy(seq, ALPHABET), repeat)
    rows.append(dict(base, algorithm="Baseline", h_index_bits=round(h_sym, 4),
                     avg_rank="", hit_top5pct="", hit_top10pct="",
                     avg_log2_cost="",
                     compressed_bytes=int(baseline_bytes),
                     ratio=safe_ratio(n, baseline_bytes),
                     encode_s=round(enc_s, 6), repeat=repeat, lossless="n/a"))

    return rows, loc_rows, band_rows


def append_csv(path, fields, rows):
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in fields})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--linearisations", default="BSQ,BIP,3D Hilbert")
    ap.add_argument("--max-symbols", type=int, default=0)
    ap.add_argument("--csv", default="results_all.csv")
    ap.add_argument("--locality-out", default="locality.csv")
    ap.add_argument("--bands-out", default="bands.csv")
    args = ap.parse_args()

    lins = [s.strip() for s in args.linearisations.split(",") if s.strip()]
    for lin in lins:
        if lin not in LINEARISATIONS:
            ap.error(f"unknown linearisation: {lin}")

    t_warm = time.perf_counter()
    warmup()
    print(f"JIT warm-up {time.perf_counter() - t_warm:.2f} s (once, not in timings)")

    new = not os.path.exists(args.csv)
    if not new:
        with open(args.csv, encoding="utf-8") as f:
            head = f.readline().strip().split(",")
        if head != CSV_FIELDS:
            bak = args.csv[:-4] + time.strftime("_%Y%m%d_%H%M%S.csv")
            os.replace(args.csv, bak)
            print(f"old CSV schema, backed up to {os.path.basename(bak)}")
            new = True

    fh = open(args.csv, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
    if new:
        w.writeheader()
    print(f"{'file':34s} {'lin':11s} {'alg':10s} {'n':>10s} {'ratio':>7s} "
          f"{'base':>7s} {'enc_s':>8s} {'ok':>5s}")
    for p in args.files:
        for lin in lins:
            t = time.perf_counter()
            rows, loc_rows, band_rows = process(p, lin, args.max_symbols or None)
            for r in rows:
                w.writerow({k: r[k] for k in CSV_FIELDS})
                fh.flush()
                print(f"{r['file']:34s} {lin:11s} {r['algorithm']:10s} "
                      f"{r['n_symbols']:>10d} {r['ratio']:>7.4f} "
                      f"{r['baseline_ratio']:>7.4f} {r['encode_s']:>8.4f} "
                      f"{str(r['lossless']):>5s}")
            append_csv(args.locality_out, LOC_FIELDS, loc_rows)
            append_csv(args.bands_out, BAND_FIELDS, band_rows)
            print(f"  -> {lin} on {os.path.basename(p)}: {time.perf_counter() - t:.1f}s")
    fh.close()


if __name__ == "__main__":
    main()

