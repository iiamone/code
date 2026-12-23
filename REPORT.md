# Lossless Multispectral Compression with List-Update Algorithms

**EECS 6111 — project report**

---

## 1. Overview

This project measures how the order in which a three-dimensional multispectral cube is
flattened into a one-dimensional request stream affects the compression cost of list-update
algorithms. Three linearisations (BSQ, BIP, 3D Hilbert) are crossed with four list-update
algorithms (MTF, Timestamp, MTFE, Transpose) and a direct entropy-coding baseline, giving a
3 x 5 matrix per cube.

The central finding is that **no linearisation is universally best**: the sign of the gain of
a 3D (spatial-spectral) traversal is predicted by a single measurable property of the data,
which we call the *spectral penalty*.

---

## 2. Experimental setup

### 2.1 Data

| Dataset | Cubes | Size (H x W x C) | Type |
|---|---|---|---|
| MS-mosaic | 8 (scene01/04/05/06/07/09/11/12) | 1440 x 2160 x 16 | uint16 |
| CAVE (`glass_tiles`) | 1 | 512 x 512 x 31 | uint16 |
| Pavia University | 1 | 610 x 340 x 103 | uint16 |

The main dataset contains 49,766,400 symbols per cube; CAVE has 8.1 M and Pavia 21.4 M.

### 2.2 Definitions

**3D-to-1D traversals.** A multispectral cube is `H x W x C`; a traversal turns it into a
sequence of `N = H*W*C` symbols.

- **BSQ (band sequential)** — for each band `c = 0..C-1` in turn, scan its `H x W` plane in
  row-major order. Each band keeps spatial locality inside the band, but the same pixel in
  consecutive bands is about `H*W` positions apart, so spectral neighbours are not adjacent.
- **BIP (band interleaved by pixel)** — scan the pixels in row-major order and emit all `C`
  bands of a pixel before moving to the next pixel. This keeps spectral neighbours adjacent
  within a pixel; the spatial neighbour of a pixel is `C` positions away.
- **3D Hilbert** — embed the cube in the smallest `2^k x 2^k x 2^k` cube, sort the voxels by
  their 3D Hilbert index (Skilling's construction) and visit them in that order; padding
  voxels are skipped. The curve alternates among the three axes and keeps 3D-near voxels
  close in 1D. The spectral axis is treated like the two spatial axes, with `k` chosen from
  `max(H, W, C)` (12 bits for the mosaic, 9-10 for CAVE/Pavia). Morton (Z-order) is an
  optional reference traversal and is not part of the default matrix.

**Online list-update algorithms.** All maintain a list `L` of the `A` possible symbols
(`A = 65536` here), initially `0, 1, ..., A-1`. On a request `x` the encoder outputs the
current zero-based position `rank(x)` (`log2(rank+1)` is the access-cost proxy) and then
updates `L` by the rule:

- **MTF (move-to-front)** — move `x` to the front. Even a single, isolated request puts `x`
  at the front.
- **Timestamp (Albers 1998; also written TS, `TS(0)` in the course notation)** — on the first request to `x`, leave `x` in
  place; on every later request, let `p` be the time of the preceding request to `x`, and
  move `x` immediately before the first item `y` preceding `x` that has been requested at
  most once since `p`; if no such `y` exists, leave `x` in place. The ordering property used
  by the O(log n) implementation is due to Schulz (1998). This is the parameter-free rule
  implemented here.
- **Transpose** — swap `x` with its immediate predecessor (if `x` is not already at the
  front); it adapts slowly but is robust to isolated requests.
- **MTFE (Move-To-Front-Every; the `k = 2` member of the MTF-Every-k family)** — count requests to each symbol; on the
  2nd, 4th, 6th, ... request to `x` move `x` to the front, and on the 1st, 3rd, 5th, ...
  leave it in place. This is the `k = 2` case of `mtf_period_encode(..., period=k)` (period 1
  is MTF; a very large period is a static list).

**Baseline.** A direct entropy-coding baseline applies no list-update transform: it takes the
symbol sequence produced by the traversal and estimates the cost as its order-0 entropy `H0`
(`bytes = N * H0 / 8`; for 16-bit samples `ratio = 16 / H0`), or equivalently passes the
sequence straight to an entropy coder. In this project the reported size is the H0 estimate
for both the Baseline and the list-update rows; no arithmetic or Huffman coder is run, so
"compressed size" everywhere means the order-0 entropy of the respective stream. No
worst-case competitive-ratio claim is made here; we compare empirical compression and
average access cost.


### 2.3 Configurations

- **Linearisation**: BSQ (band sequential), BIP (band interleaved by pixel), 3D Hilbert
  (Skilling curve over the enclosing cube).
- **Algorithms**: Move-To-Front (MTF), Timestamp, MTFE (move to front on every even request), Transpose
  (swap with predecessor), and a direct order-0 entropy-coding Baseline that skips the
  list-update stage.
- **Initial list**: every list-update algorithm starts from the list `0, 1, ..., A-1` with
  symbol 0 at the front.

### 2.4 Metrics

Following the project spec, four quantities are recorded for every configuration:

1. **locality / hit rate** — cumulative share of requests whose list index lies in the top
   5% and 10% of the alphabet (the full CDF is exported for the dashboard);
2. **theoretical access cost** — average log₂(rank+1);
3. **compression** — order-0 entropy of the index stream, converted to bytes and to a ratio
   against the 16-bit raw size;
4. **execution time** — wall clock of the list-update pass.

Compressed sizes are order-0 entropy estimates (`bytes = n * H / 8`); no arithmetic coder is
run, and the Baseline is the same estimate without the list-update stage.

All Numba kernels are compiled once before any measurement; small inputs are timed as the
median of up to 50 repetitions. Reported times therefore exclude JIT compilation and are not
single-shot noise.

---

## 3. Results

### 3.1 Compression ratio (higher is better)

| Algorithm | MS-mosaic (16 bands) | CAVE (31 bands) | Pavia (103 bands) |
|---|---|---|---|
| MTF — BSQ | 1.1676 | 1.1436 | 1.3853 |
| MTF — BIP | 1.1079 | 1.1214 | 1.3937 |
| MTF — 3D Hilbert | 1.1389 | 1.1575 | **1.4482** |
| Timestamp — BSQ | **1.1705** | 1.1565 | 1.3974 |
| Timestamp — BIP | 1.1192 | 1.1297 | 1.3742 |
| Timestamp — 3D Hilbert | 1.1451 | **1.1591** | 1.4384 |
| MTFE — BSQ / BIP / 3D | 1.1655 / 1.1058 / 1.1357 | 1.1441 / 1.1198 / 1.1525 | 1.3874 / 1.3788 / 1.4371 |
| Transpose — BSQ / BIP / 3D | 1.1227 / 1.1213 / 1.1216 | 1.1412 / 1.1402 / 1.1402 | 1.3851 / 1.3694 / 1.3687 |
| Baseline (direct entropy) | 1.1384 | 1.1458 | 1.3731 |

`lossless` in `results_all.csv` is `True` for MTF and MTFE (the pipeline decodes the first
`min(n, 2,000,000)` symbols of the rank stream and compares them with the input) and `n/a` for
Timestamp and Transpose: Timestamp's round trip is checked in `test_timestamp.py`, and Transpose
is a permutation of the list, so it is invertible by construction.

Bold = best in the column. Relative to BSQ (MTF):

| Linearisation | MS-mosaic | CAVE | Pavia |
|---|---|---|---|
| 3D Hilbert | **−2.5%** | **+1.2%** | **+4.5%** |
| BIP | −5.1% | −1.9% | +0.6% |

The ranking is stable within a dataset (the same order holds on all 8 mosaic scenes) but
reverses between datasets: BSQ wins on the 16-band mosaic, 3D Hilbert wins on CAVE and Pavia.

### 3.2 Why the ranking flips: the spectral penalty

For every dataset we measure the entropy of a horizontal neighbour difference (spatial ΔH)
and of an adjacent-band difference (spectral ΔH). Their difference is the *spectral penalty*:
how much more expensive it is to cross a band than to cross a pixel. For the mosaic the values
are averaged over its eight scenes; CAVE and Pavia each contain one cube. The measurement is in
`spectral_stats.py`.

| Dataset | Spatial ΔH | Spectral ΔH | **Penalty** | 3D vs BSQ |
|---|---|---|---|---|
| MS-mosaic (16) | 10.45 bit | 15.34 bit | **+4.89 bit** | −2.5% |
| CAVE (31) | 11.72 bit | 11.48 bit | **−0.25 bit** | +1.2% |
| Pavia (103) | 9.92 bit | 7.36 bit | **−2.56 bit** | +4.5% |

The relation is monotone across the three datasets: the larger the penalty, the more a
traversal that interleaves the spectral axis loses. The adjacent-band Pearson correlation
tells the same story (0.938 / 0.991 / 0.997).

### 3.3 Locality metrics (MTF)

| Dataset | Linearisation | Top-5% hit | Top-10% hit | Mean rank | Mean log₂ cost | Time |
|---|---|---|---|---|---|---|
| MS-mosaic | BSQ | **50.7%** | 68.2% | **6,397** | **10.96** | 8.21 s |
| MS-mosaic | BIP | 35.5% | 51.3% | 9,504 | 11.99 | 8.69 s |
| MS-mosaic | 3D Hilbert | 46.5% | 63.2% | 7,583 | 11.32 | 8.14 s |
| CAVE | BSQ | 53.7% | 66.0% | 7,636 | 11.24 | 1.07 s |
| CAVE | BIP | 45.8% | 57.4% | 8,649 | 11.57 | 0.99 s |
| CAVE | 3D Hilbert | **58.2%** | **67.9%** | **7,043** | **10.96** | 0.97 s |
| Pavia | BSQ | 96.1% | 100.0% | 1,144 | 9.45 | 3.08 s |
| Pavia | BIP | 93.8% | 100.0% | 1,206 | 9.03 | 3.06 s |
| Pavia | 3D Hilbert | **96.6%** | 100.0% | **825** | **8.45** | 2.93 s |

The hit-rate curves explain the compression numbers directly: the mosaic request stream is
spread through the list (mean rank ≈ 6,400 of 65,536), whereas on Pavia almost every request
is answered within the first thousand positions.

---

## 4. Methodology notes

### 4.1 Timestamp is a distinct rule

> **Timestamp rule.** The first request to an item x leaves it in place. On every later request, with p the time of the
> preceding request to x, find the first item y before x that has been requested at most once since p, and move x
> immediately in front of y; if no such y exists, leave x in place.
>
> The rule is due to Albers (1998); the ordering property used below is due to Schulz (1998).

Worked example — `seq = [3, 1, 2, 1]` over an alphabet of 4. The first three requests are all first requests, so the
list stays `0 1 2 3` and the ranks are 3, 1, 2. The fourth request to 1 has p = 1; item 0 precedes 1 and has not been
requested since, so 1 moves in front of 0 and the last rank is 1. The index stream is **`[3, 1, 2, 1]`**, whereas MTF
gives `[3, 2, 3, 1]` on the same input.

Implementation. The literal rule scans the list on every request. The shipped version relies on an ordering property due to Schulz
(1998): the list is always ordered by the time of the *second* most recent request to each item, so the position of a
request is a rank query over those times, which two Fenwick trees answer in O(log n). `test_timestamp.py` checks the
O(log n) implementation against a literal implementation of the rule on six alphabet sizes, checks an exact round trip,
and prints the worked example above.

Measured. On the cubes checked the Timestamp and MTF streams differ at **99.5%–99.7%** of the positions. Because Timestamp
moves an item only as far as necessary instead of to the front, it preserves spatial locality and keeps a **smaller
mean rank** (5,912 vs 6,397 on MS-mosaic/BSQ). The resulting ratios are therefore close, and mostly slightly better
than MTF:

| Dataset | BSQ | BIP | 3D Hilbert |
|---|---|---|---|
| MS-mosaic | +0.2% | +1.0% | +0.5% |
| CAVE | +1.1% | +0.7% | +0.1% |
| Pavia | +0.9% | −1.4% | −0.7% |

(Difference of the Timestamp ratio against MTF, same linearisation.) The matrix therefore contains five distinct
behaviours, not four: MTF, Timestamp, MTFE, Transpose and the Baseline.

### 4.2 Baseline caveat

> The Baseline uses one global frequency table; because the bands differ greatly in scale, a
> per-band entropy coder would raise the baseline by about 3.5%.

Measured on scene01: global order-0 entropy is **14.11 bit**; coding its 16 bands
independently gives an average of **13.62 bit** (range 10.95–14.96). The 0.49 bit gap is the
3.5% headroom on that cube, i.e. a band-aware baseline would sit near 1.175 rather than 1.134.
Averaged over the eight mosaic scenes the gap is larger: 14.08 vs 13.38 bit (≈4.9%), i.e. about
1.20 rather than 1.14.

### 4.3 The cost of 3D Hilbert

> The 3D curve folds in a spectral axis whose values almost never repeat exactly, which breaks spatial continuity and
> lowers the hit rate.

Measured on MS-mosaic: 3D Hilbert reaches a top-5% hit rate of **46.5% vs 50.7%** for BSQ,
with a mean rank of **7,583 vs 6,397** and a ratio of **1.1389 vs 1.1676 (−2.5%)**. The
spectral ΔH of this data is 4.89 bit above its spatial ΔH (8-scene mean; scene01 gives 4.32), so every band crossing wastes
spatial continuity.

This statement is dataset-dependent: on CAVE and Pavia, where the spectral penalty is negative
(spectral ΔH below spatial ΔH), 3D Hilbert is **+1.2%** and **+4.5%** above BSQ.

### 4.4 MTFE moves only on every second request

> **MTFE rule.** The first, third, fifth, ... request to an item leaves it where it is; the
> second, fourth, ... request moves it to the front.

Half the moves of MTF with the same O(log n) structure — the move is simply skipped on odd
requests. Measured: the ratio is within 0.4% of MTF on MS-mosaic and CAVE and is 1.1% / 0.8% lower on
Pavia/BIP and Pavia/3D-Hilbert; on CAVE/BSQ and Pavia/BSQ it is a hair higher (+0.04% / +0.15%).
The encode time is roughly halved (4.5 s vs 8.4 s per mosaic cube, 1.6 s vs 3.0 s on Pavia).
It rarely wins because an item that is not moved keeps its old position until its next even
request, so the "recently seen" order is refreshed half as often.

---

## 5. 3D Hilbert implementation and verification

- **Algorithm**: John Skilling, *Programming the Hilbert curve* (AIP Conf. Proc. 707, 2004),
  3 dimensions, 12 bits per axis for the mosaic (9–10 bits for CAVE / Pavia).
- **Embedding**: each cube is embedded in the smallest `2^k` cube that contains it, every voxel
  is mapped to its Hilbert index and the voxels are sorted by that index. Padding voxels are
  never visited, so the result is a bijection over all `H*W*C` voxels.
- **Verification** (`test_hilbert.py`):
  1. every index matches an independent numpy transcription of Skilling's algorithm on
     3,000 random points for 2, 3 and 4 bits;
  2. enumerating 2³, 4³, 8³ and 16³ cubes gives a Hamiltonian path — unique indices, unit
     Manhattan steps, starting at a corner;
  3. on a real 1440 x 2160 x 16 block the ordering is a verified bijection.
- **Performance**: the index kernel runs at about 15 M voxels/s (≈3 s for the 49.7 M voxels of
  one mosaic cube); with the argsort the full traversal costs about 10 s.

---

## 6. How often should a move happen?

`scene01 / BSQ`. `mtf_period_encode(seq, 65536, k)` moves an item to the front on every k-th
request (`k = 1` is MTF, `k = 2` is MTFE, a very large k never moves):

| k | mean rank | H (bit) | ratio | time |
|---|---|---|---|---|
| 1 (MTF) | 7,155 | 14.032 | 1.1403 | 7.2 s |
| 2 (MTFE) | 7,043 | 14.036 | 1.1399 | 4.8 s |
| 4 | 7,007 | 14.042 | 1.1394 | 2.6 s |
| 8 | 7,077 | 14.070 | 1.1372 | 2.0 s |
| 16 | 7,241 | 14.116 | 1.1335 | 1.9 s |
| never (static list) | 8,537 | 14.106 | 1.1343 | 1.6 s |

Two observations. The ratio degrades as moves become rarer up to k = 16 (a completely static
list is slightly better than k = 16 but still below k ≤ 8), which is what the locality argument
predicts. And halving the move rate (k = 2) costs only 0.0004 in ratio while halving the time —
that is why MTFE is the natural halfway point of the family. The ratios are exact for this scene;
the timings come from this sweep run and vary by about ±20% with machine load.

## 7. Cost-performance: the Baseline is stronger than it looks

| Dataset | Baseline ratio | Best MTF config | Gap | Baseline time | BSQ×MTF time | Factor |
|---|---|---|---|---|---|---|
| MS-mosaic | 1.1384 | BSQ 1.1676 | +2.6% | 52 ms | 8.21 s | 159× |
| CAVE | 1.1458 | 3D Hilbert 1.1575 | +1.0% | 10 ms | 1.07 s | 106× |
| Pavia | 1.3731 | 3D Hilbert 1.4482 | +5.5% | 15 ms | 3.08 s | 204× |

1. The Baseline needs one histogram pass and lands within 1.0%–5.5% of the best MTF
   configuration. On CAVE, BSQ×MTF (1.1436) is actually **below** the Baseline (1.1458), and BIP
   is below the Baseline on MS-mosaic and CAVE (1.1079 vs 1.1384 and 1.1214 vs 1.1458); on Pavia
   BIP is above it (1.3937 vs 1.3731). List update is not always a win.
2. Switching to a list-update algorithm costs 106–204× the transform time for 1%–5.5% more
   ratio. In the time–ratio view the Baseline sits at the bottom (lowest time), with a ratio
   within 1%–5.5% of the best MTF configuration.
3. **The 3D Hilbert column is not in this table**: building its traversal costs about 10 s per
   49.7 M-voxel cube (index plus sort), a one-off preprocessing step that the other linearisations
   do not have. It is a fair cost for a fixed sensor geometry — the index table can be reused —
   but it must be quoted when comparing the runs end to end.
4. **Timing scope matters**: the Baseline figure covers only the histogram and the MTF figure
   only rank generation; neither includes entropy coding. Since entropy coding scales with the
   number of symbols for both, the end-to-end gap is smaller than the factor shown (single
   digit multiples), and the factor is sensitive to noise because the Baseline side is only
   tens of milliseconds.

---

## 8. Conclusions

1. **No linearisation is universally best.** BSQ wins on the 16-band mosaic (MTF 1.1676,
   +2.6% over the Baseline; the best cell on that cube set is Timestamp/BSQ at 1.1705); 3D Hilbert wins
   on the 31- and 103-band cubes (+1.0% / +5.5% for MTF, with Timestamp/3D the best cell on
   CAVE at 1.1591). The deciding quantity is the spectral penalty (spectral ΔH − spatial ΔH).
2. **List-update gains track data locality.** Pavia answers 96.6% of requests within the first
   5% of the list (mean rank 825) and MTF gains 5.5%; the mosaic has a mean rank of 6,397 and
   MTF gains only 2.6%.
3. **Timestamp is a distinct rule** — it differs from MTF at 99.5% of the positions and, because
   it moves items less far, compresses slightly better in 7 of the 9 configurations (+0.1% to
   +1.1%), and slightly worse only on Pavia/BIP and Pavia/3D (−1.4% / −0.7%).
4. **The Baseline is weak against a band-aware coder** (about 3.5% on scene01, ≈4.9% averaged
   over the 8 mosaic scenes), but it is the best cost-performance point by a wide margin.
5. **The sign of the 3D Hilbert effect depends on the spectral penalty** (how much more it
   costs to cross a band than a pixel); the negative result on the main dataset must not be
   generalised — which is precisely why the spec asks for additional data sources.

---

## 9. Reproduction

```bash
pip install numpy numba

python run_pipeline.py data/scene01_position01_view01_ms.npy \
  data/scene04_position06_view01_ms.npy data/scene05_position06_view01_ms.npy \
  data/scene06_position06_view01_ms.npy data/scene07_position06_view01_ms.npy \
  data/scene09_position06_view01_ms.npy data/scene11_position06_view01_ms.npy \
  data/scene12_position06_view01_ms.npy \
  data/glass_tiles_ms.npy data/pavia_university.npy \
  --linearisations "BSQ,BIP,3D Hilbert" --csv results_all.csv

python build_dashboard_data.py --csv results_all.csv --locality locality.csv --bands bands.csv
python spectral_stats.py data/*.npy   # spectral penalty (REPORT section 3.2)

python test_hilbert.py    # curve + index checks
python test_timestamp.py  # Timestamp vs the literal rule, round trip
python test_mtfe.py       # MTFE vs the literal rule, round trip
```

Outputs: `results_all.csv` (150 rows), `locality.csv` (hit-rate curves), `bands.csv`
(per-band gain), and the dashboard in `dashboard/index.html`.

---

## References

1. S. Albers. *Improved Randomized On-line Algorithms for the List Update Problem*. 1998.
2. A. Schulz. *Two New Families of List Update Algorithms*. In Proc. ISAAC 1998, LNCS 1533.
3. R. Dorrigiv, A. López-Ortiz, J. I. Munro. *Experimental Evaluation of List Update Algorithms for Data Compression*. Technical Report CS-2007-38, University of Waterloo, 2007.
4. D. D. Sleator, R. E. Tarjan. *Amortized Efficiency of List Update and Paging Rules*. Communications of the ACM, 1985. (MTF)
5. J. Skilling. *Programming the Hilbert Curve*. AIP Conference Proceedings 707, 2004.
