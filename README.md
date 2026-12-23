# EECS 6111 Project — Lossless Multispectral Compression with List-Update Algorithms

This project evaluates how the choice of a **3D-to-1D linearisation** (BSQ, BIP, 3D Hilbert)
interacts with **list-update algorithms** (MTF, Timestamp, MTFE, Transpose) and with a
**direct entropy-coding baseline** in lossless multispectral compression.

The pipeline, the measured results, the interactive dashboard and the report are all included
here.

## Layout

```
.
├── run_pipeline.py           # 3 linearisations x 5 algorithms, four required metrics
├── mtf_core.py               # Numba kernels: MTF + decoder, Timestamp, MTFE, Transpose,
│                             #  3D Hilbert index, order-0 entropy
├── build_dashboard_data.py   # results CSV -> dashboard/data.js
├── spectral_stats.py         # spectral penalty measurement (REPORT §3.2)
├── test_hilbert.py           # 3D Hilbert self-check (reference match, Hamiltonian path, bijection)
├── test_timestamp.py         # Timestamp self-check: O(log n) vs the literal rule, round trip
├── test_mtfe.py              # MTFE self-check: even-request rule, round trip
├── results_all.csv           # 150 measured rows (10 cubes x 15 configurations)
├── locality.csv              # cumulative hit-rate curves (dashboard view 3)
├── bands.csv                 # per-band gain (dashboard view 4)
├── REPORT.md                 # detailed project report
├── dashboard/                # offline dashboard (open index.html)
└── data/                     # input cubes (not shipped here — see Dataset below)
```

## Environment

```bash
python -m pip install numpy numba
```

Python 3.10+, Numba 0.59+. Every kernel is warmed up before timing, so the reported
execution times never include JIT compilation.

## Running

Single cube (3 linearisations x 5 algorithms):

```bash
python run_pipeline.py data/scene01_position01_view01_ms.npy
```

Several cubes, appended to one CSV:

```bash
python run_pipeline.py data/*.npy --csv results_all.csv
```

Quick check on the first two million symbols:

```bash
python run_pipeline.py data/scene01_position01_view01_ms.npy --max-symbols 2000000
```

Optional Z-order reference (not part of the default matrix):

```bash
python run_pipeline.py data/scene01_position01_view01_ms.npy --linearisations "BSQ,BIP,3D Hilbert,Morton"
```

## Results schema (`results_all.csv`)

| Column | Meaning |
|---|---|
| `ratio` | compression ratio (16-bit raw / compressed bytes) |
| `compressed_bytes` | compressed size in bytes |
| `encode_s` | execution time in seconds (warm, median of repeated runs) |
| `hit_top5pct`, `hit_top10pct` | cumulative hit rate in the first 5% / 10% of the list |
| `avg_log2_cost` | average log₂ access cost |
| `lossless` | `True` when the pipeline decoded and compared the first `min(n, 2M)` symbols; `n/a` when it has no decoder (Timestamp: checked in `test_timestamp.py`; Transpose: permutation) |

## Dataset

- **MS-mosaic** — 8 scenes, 1440 x 2160 x 16, uint16, from the ms-demosaic collection
  (<https://ms-demosaic.github.io/>).
- **CAVE** — `glass_tiles`, 512 x 512 x 31, uint16.
- **Pavia University** — 610 x 340 x 103, uint16.

The cubes are not duplicated in this folder. Put them under data/ here, or pass the path of an
existing copy (for example path/to/scene01_position01_view01_ms.npy).

The three sources differ in band count, bit depth and spatial size; the pipeline handles any
`H x W x C` cube without changes.

## Dashboard

```bash
python build_dashboard_data.py --csv results_all.csv --locality locality.csv --bands bands.csv
```

Then open `dashboard/index.html` in a browser — no server needed, ECharts is bundled.
Clicking any bar, point or curve cross-filters the other views; the tabs switch between the
three datasets.

## Verification

```bash
python test_hilbert.py
python test_timestamp.py
python test_mtfe.py
```

`test_hilbert.py` checks the 3D Hilbert implementation against an independent numpy
transcription of Skilling's algorithm, verifies the Hamiltonian property on 2³–16³ cubes,
and checks the bijection on a real data block.
`test_timestamp.py` checks the O(log n) Timestamp implementation against a literal
implementation of the rule on six alphabet sizes, runs an exact round trip, and reports how far
the resulting stream is from MTF.
`test_mtfe.py` does the same for MTFE: it checks the even-request rule against a literal
implementation, verifies that period 1 reproduces MTF, and runs an exact round trip.

## Notes

1. **Timestamp is a distinct rule** — the first request leaves an item in place; later
   requests move it only in front of the first item requested at most once since its previous
   access. It differs from MTF at about 99.5% of the positions and usually compresses
   slightly better, because it moves items less far.
2. **Baseline caveat** — the Baseline uses one global frequency table; because the bands
   differ greatly in scale, a per-band entropy coder would raise the baseline by about 3.5% on
   scene01 (≈4.9% averaged over the 8 mosaic scenes).
3. **3D Hilbert is data dependent** — it loses to BSQ when the spectral penalty is positive
   (spectral ΔH above spatial ΔH, MS-mosaic) and wins when it is negative (CAVE, Pavia). See REPORT.md §3.
