"""build_dashboard_data.py - turn the measured CSVs into dashboard/data.js.

    python build_dashboard_data.py --csv results_all.csv \
        --locality locality.csv --bands bands.csv

The payload consumed by dashboard/index.html is

    window.DASHBOARD_DATA = {
      meta: {...}, lins: [...], algs: [...],
      keys: ["MS-mosaic", "CAVE", "Pavia"],
      datasets: { "MS-mosaic": {label, note, meta, configs, locality, bands}, ... }
    }

Every configuration is averaged over the cubes that belong to its dataset.
"""
import argparse
import csv
import json
import os
import time

LINS = ["BSQ", "BIP", "3D Hilbert"]
ALGS = ["MTF", "Timestamp", "MTFE", "Transpose", "Baseline"]

DATASET_META = {
    "MS-mosaic": {"label": "Multispectral mosaic", "short": "MS mosaic", "bands": 16},
    "CAVE": {"label": "CAVE glass_tiles", "short": "CAVE", "bands": 31},
    "Pavia": {"label": "Pavia University", "short": "Pavia", "bands": 103},
}
DATASET_ORDER = ["MS-mosaic", "CAVE", "Pavia"]


def mean(vals):
    return sum(vals) / len(vals) if vals else None


def rnd(v, k=4):
    return None if v is None else round(v, k)


def read_csv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_configs(path):
    # Keep only the latest row per (dataset, file, linearisation, algorithm): a cube
    # that was re-run and appended twice must not be averaged with itself.
    latest = {}
    for r in read_csv(path):
        key = (r["dataset"], r["file"], r["linearisation"], r["algorithm"])
        latest[key] = r
    groups = {}
    for r in latest.values():
        lin = r["linearisation"]
        groups.setdefault((r["dataset"], lin, r["algorithm"]), []).append(r)

    def avg(rs, key):
        vals = [float(x[key]) for x in rs if x.get(key) not in ("", None)]
        return mean(vals)

    out = {}
    for (ds, lin, alg), rs in groups.items():
        out.setdefault(ds, []).append({
            "lin": lin, "alg": alg,
            "ratio": rnd(avg(rs, "ratio")),
            "bytes": int(avg(rs, "compressed_bytes") or 0),
            "time_s": rnd(avg(rs, "encode_s"), 6),
            "hit5": rnd(avg(rs, "hit_top5pct")),
            "hit10": rnd(avg(rs, "hit_top10pct")),
            "rank": int(avg(rs, "avg_rank") or 0) or None,
            "logcost": rnd(avg(rs, "avg_log2_cost"), 2),
            "n": len(rs),
            "ratio_all": [round(float(x["ratio"]), 4) for x in rs],
        })
    for ds in out:
        table = {(c["lin"], c["alg"]): c for c in out[ds]}
        out[ds] = [table.get((lin, alg),
                             {"lin": lin, "alg": alg, "ratio": None, "bytes": None,
                              "time_s": None, "hit5": None, "hit10": None,
                              "rank": None, "logcost": None,
                              "n": 0, "ratio_all": []})
                   for lin in LINS for alg in ALGS]
    return out


def load_locality(path):
    if not path or not os.path.exists(path):
        return {}
    # Keep only the latest row per (dataset, file, linearisation, position) so that
    # re-running the pipeline on the same cube cannot skew the average.
    latest = {}
    for r in read_csv(path):
        key = (r["dataset"], r["file"], r["linearisation"], int(r["position"]))
        latest[key] = float(r["cum"])
    acc = {}
    for (ds, _f, lin, pos), v in latest.items():
        acc.setdefault((ds, lin, pos), []).append(v)
    out = {}
    for (ds, lin, pos), vals in acc.items():
        out.setdefault(ds, {}).setdefault(lin, {})[pos] = mean(vals)
    return out


def load_bands(path):
    if not path or not os.path.exists(path):
        return {}
    latest = {}
    for r in read_csv(path):
        key = (r["dataset"], r["file"], r["linearisation"], int(r["band"]))
        latest[key] = float(r["gain_pct"])
    acc = {}
    for (ds, _f, lin, b), v in latest.items():
        acc.setdefault((ds, lin, b), []).append(v)
    out = {}
    for (ds, lin, b), vals in acc.items():
        out.setdefault(ds, {}).setdefault(lin, {})[b] = mean(vals)
    return out


def build(csv_path, loc_path, band_path):
    configs = load_configs(csv_path)
    loc = load_locality(loc_path)
    bands = load_bands(band_path)

    rows = read_csv(csv_path)
    files, symbols = {}, {}
    for r in rows:
        files.setdefault(r["dataset"], set()).add(r["file"])
        symbols.setdefault(r["dataset"], []).append(int(r["n_symbols"]))

    datasets, keys = {}, []
    keys += [k for k in DATASET_ORDER if k in configs]
    keys += [k for k in configs if k not in DATASET_ORDER]
    for ds in keys:
        meta = DATASET_META.get(ds, {"label": ds, "short": ds, "bands": None})
        n_sym = int(mean(symbols.get(ds, [0])) or 0)
        positions = sorted(loc.get(ds, {}).get("BSQ", {}).keys()) or []
        band_count = len(bands.get(ds, {}).get("BSQ", {})) or meta.get("bands") or 16
        datasets[ds] = {
            "label": meta["label"],
            "short": meta["short"],
            "meta": {
                "status": "measured",
                "scenes": len(files.get(ds, [])),
                "symbols": n_sym,
                "raw_bytes": n_sym * 2,
                "bands": band_count,
                "note": f"{len(files.get(ds, []))} cubes",
            },
            "configs": configs[ds],
            "locality": {
                "positions": positions,
                **{lin: [round(loc[ds][lin][p], 5) for p in positions]
                   for lin in LINS if ds in loc and lin in loc[ds]},
            },
            "bands": {
                "labels": [f"B{i}" for i in range(1, band_count + 1)],
                **{lin: [round(bands[ds][lin].get(i, 0.0), 3) for i in range(1, band_count + 1)]
                   for lin in LINS if ds in bands and lin in bands[ds]},
            },
        }
    return keys, datasets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="results_all.csv")
    ap.add_argument("--locality", default="locality.csv")
    ap.add_argument("--bands", default="bands.csv")
    ap.add_argument("--out", default=os.path.join("dashboard", "data.js"))
    args = ap.parse_args()

    keys, datasets = build(args.csv, args.locality, args.bands)
    payload = {"meta": {"generated": time.strftime("%Y-%m-%d"), "status": "measured"},
               "lins": LINS, "algs": ALGS, "keys": keys, "datasets": datasets}
    out_dir = os.path.dirname(args.out)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("/* generated by build_dashboard_data.py - do not edit by hand */\n")
        f.write("window.DASHBOARD_DATA = ")
        json.dump(payload, f, ensure_ascii=False, indent=1)
        f.write(";\n")
    print(f"wrote {args.out} ({os.path.getsize(args.out)/1024:.1f} KB, datasets={keys})")


if __name__ == "__main__":
    main()



