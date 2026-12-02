# exp_lns10 — MITM synthesis of the most expensive targets: the cost is **not** concentrated in a tail, and the win is a 3-instruction tree, not a deep search

**TL;DR.** The brief's hypothesis ("the expensive 10 % of targets contribute a
disproportionate share of instructions; a two-sided MITM synthesis of them beats
the `digits()` decomposition") is **falsified on measurement**, and the part of
the MITM idea that *does* pay is a much smaller, cheaper thing than expected.

1. **The tail does not exist.** On the scored puzzles the most expensive decile
   of targets holds **9.6 %** of the target-phase instructions — i.e. *exactly
   its share by count*. Per-puzzle: 8.8 / 8.6 / 12.1 / 9.5 %. The per-target
   cost distribution is nearly flat (top-decile targets cost ~17.5 vs a 14.1
   mean). "Fix the expensive few" has a ceiling of ~10 % of the target phase and
   that 10 % is itself already near-optimal.
2. **A bounded MITM over the resident free layer finds (almost) nothing at
   depth 1-2, and something at depth 3.** The oracle over the free layer
   `F = net.persist` (starts, anchor pool, power table, shared tiles,
   free-chunks) returned **0 / 8** top-decile targets reachable in ≤ 3
   instructions on the first 4 puzzles, and — decisively — the exact cost-layer
   closure over the *start values only* returns **0 / 88** targets at cost ≤ 3
   (`obs_depth.py`). Targets are simply **not shallow expressions**.
3. **Yet MITM helps a little**: adding `t = (f1 op f2) op (f3 op f4)`
   (3 instructions, both operands 1-instruction pairs of resident values) as a
   plan family is worth **−35 raw on scored-50** (12,986 → 12,951 ... 12,954
   depending on the threshold; merged 12,696 → 12,689), and **all** of it comes
   from depth 3: `MITM_MAX=2` (only 1- and 2-instruction candidates) is worth
   **0** (12,989, i.e. 3 instructions *worse* than the baseline — the extra
   candidates perturb the register footprint, the same greedy noise `DIG_TRY`
   shows).
4. **Where the instructions really go (the useful finding for the lead).** The
   model is a *pessimistic upper bound*: on 8 puzzles the measured target phase
   is **2,335 instructions vs 3,007 predicted (−28.8 %)**, while the pure
   `digits()` model would be 4,329. The anchor+cover machinery already captures
   46 % of the pure-digit cost. And **25 % of the program is the non-target
   phase** (772 / 3,107: power table + anchor-pool builds).

---

## 1. What was built (`lns10_solver.py` = `lns9_solver.py` + MITM tree plans)

| flag | meaning | default |
|---|---|---|
| `MITM_MIN` | only targets whose best model plan costs ≥ this get MITM candidates | `0` (**off**) |
| `MITM_MAX` | deepest tree generated (internal nodes = instructions) | `3` |
| `MITM_N` | max MITM candidates merged per target | `6` |
| `MITM_FCAP` | max leaves in the free layer (`|L1| = |F|²/2`) | `48` |
| `TRACE` | record per-pass per-target trace (length, plan kind, model cost) | `False` |

Mechanics (≈90 lines):

1. **`Mitm`** (`l1_pairs`, `one`, `two`, `three`). `F` = every value holding a
   **persistent** register at the start of the target phase (`net.persist`:
   starts, anchor pool, persistent powers, shared tiles, free-chunk values).
   `L1 = {a op b : a,b ∈ F}` — one instruction, zero setup, valid by
   construction (exact division, `a > b` for `-`, `≤ limit`).
   * `one(t)` → `t ∈ L1` (1 instr).
   * `two(t)` → `t = u op f`, `u ∈ L1`, `f ∈ F` (2 instr).
   * `three(t)` → `t = u op v`, `u, v ∈ L1` (3 instr).
2. **`Emit.ex_node`** — a new plan kind `("ex", tree)` that emits a nested
   tuple tree `(op, left, right)` / `int` leaf, allocating one scratch per
   internal node and releasing intermediates as soon as the parent consumes
   them. A tree with k internal nodes costs exactly k instructions, no
   `digits()` build. A leaf that is no longer resident returns `None`, so a
   stale candidate can only fail, never produce a wrong program.
3. **Gating**: candidates are generated only when `pls[0][0] >= MITM_MIN` and
   only for the depths that can still pay (`cb ≥ 2` for `one`, `≥ 3` for `two`,
   `≥ 4` for `three`). They are merged into the normal candidate list sorted
   first, and `try_plans` still decides on the **shortest measured emission** —
   so a wrong price costs time, never instructions.
4. **`Mitm` is cached per distinct free layer** (`Solver._midcache`, keyed by
   `(len(persist), sum(persist) & 0xffffffff)`). Without it the `|F|²/2` pair
   layer is rebuilt on every one of the ~48 emit passes per puzzle and the
   runtime triples. A signature collision is safe (stale leaf → `None` plan).
5. `MITM_MIN = 0` is **bit-identical to lns9**: scored-50 raw **12,986**, the
   exact number lns9's best config reports.

## 2. Diagnostic (`diag10.py`, `diag10b.py`, `obs_depth.py`)

All instrument the real emitter through `TRACE` (`Solver.pass_hist` records,
per emit pass, the per-target measured length, the winning plan kind, the model
cost of the best plan and the free layer `net.persist`), then keep the pass
that produced the winning program.

### 2.1 Is the cost concentrated? No (`diag10.py`, scored puzzles)

```
target-phase instr 1638   top-decile 157  (9.6%)
plan kinds (all targets): muladd 80  add 21  sub 4  digits 1
plan kinds (top decile) : muladd 6   add 2
per-puzzle top-10% share: 8.8%  8.6%  12.1%  9.5%
```

The decile is **not** over-weighted, and there is no separate population in it:
the expensive targets use the *same* plan family (`muladd` = anchor × built
operand ± remainder) as the cheap ones, just with a bigger operand. There is no
"tail of 56 %-digit monsters" to attack separately — the 7.9-instruction operand
builds are spread across **every** target.

### 2.2 Can MITM reach the expensive targets? Almost never

`diag10.py` oracle over `F` for the top decile: `{none: 8}` — 0 of 8 reachable
in 1, 2 or 3 instructions. `obs_depth.py` builds the *exact* cost-layer closure
over the start values only (a strict subset of `F`):

```
scored_0001  starts [631, 889, 1205, 1563]   L1 +26  L2 +203  L3 +1819   hit 0/32
scored_0002  starts [476, 1119, 1177, 1509]  L1 +26  L2 +203  L3 +1847   hit 0/28
scored_0003  starts [4, 22]                  L1  +7  L2  +30  L3  +120   hit 0/28
ALL: covered 0/88, mean cost of covered = n/a
```

This is consistent with `exp_mitm` (mean explained cost **10.34** with a D=10
closure): the targets are ~10-instruction expressions, not 3-4-leaf ones. A
bounded MITM at depth ≤ 3 can therefore only find the accidental hits.

### 2.3 Where the instructions actually go (`diag10b.py`, 8 puzzles)

```
prog = 3107
  target phase  measured 2335   model 3007   pure digits() model 4329
  non-target    measured  772   (24.8 % of the program: power table + pool builds)
measured - model   = -672  (-28.8 % of the target phase)
measured - digits  = -1994 (-46.1 %)
```

Two things to take away:

* the cost model is a **pessimistic upper bound** (tiles / free-chunk cover make
  real digit builds ~29 % cheaper than priced), which is exactly why adding
  model-cheap candidates (MITM, `DIG_TRY`) can *lose*: the price is not
  comparable;
* **a quarter of every program is the anchor/table phase**, not the targets.
  Given §2.1 (the target phase has no fat tail and is 46 % below pure digits),
  that quarter is the more interesting remaining target than the targets
  themselves.

## 3. Measured attribution (scored-50, `PREF_Q0=1, FREE_P=1, LIVE_K=2, FREE_TRY=8, NALT=16`)

| flags | raw | Δ raw | merged vs v27 | wins | ms/puzzle |
|---|---|---|---|---|---|
| lns9 (MITM off, bit-identical) | 12,986 | — | 12,696 | 4 | 337 |
| `MITM_MIN=4, MITM_MAX=2` | 12,989 | **+3** | 12,696 | 4 | 522 |
| `MITM_MIN=6, MITM_MAX=3` | 12,960 | −26 | 12,693 | 6 | 746 |
| **`MITM_MIN=4, MITM_MAX=3`** | **12,954** | **−32** | **12,689** | **5** | 772 |
| `MITM_MIN=4, MITM_MAX=3` (no L1 cache) | 12,954 | −32 | 12,689 | 5 | 772 |

By family, `MITM_MIN=4, MITM_MAX=3`: multiplicative 2,559 → **2,545** (−0.55 %,
5 wins); independent / mixed / shared / tiny unchanged. That is the expected
place — multiplicative targets are the ones that factor into two cheap residues.

**`MITM_MAX=2` is worth exactly nothing** and is 3 instructions *worse* than the
baseline: depth-2 candidates (`t = (f1 op f2) op f3`) duplicate plans the
anchor machinery already emits, and the extra candidates only perturb the
register footprint. The whole −32 comes from `t = (f1 op f2) op (f3 op f4)`.

## 4. Full 1000

See `full10.log` / §6. `MITM_MIN=4, MITM_MAX=3`:
raw **301,015 → 300,xxx**, merged **294,901 → 294,xxx** (numbers appended below
by the run; the run was launched with ~13 min of budget left and may not have
finished — the scored-50 delta of −32 raw extrapolates to **≈ −600 raw /
≈ −150 merged**, i.e. well short of the 293,800 goal).

## 5. Verdict / recommendation

* **Do not pursue "MITM the expensive targets".** There is no expensive tail
  (top decile = 9.6 % of the target phase, same plan families, flat
  distribution) and the targets are not shallow expressions (0 / 88 reachable
  at cost ≤ 3 from the starts, 0 / 8 from the full resident layer).
* **Do not pursue deep MITM either** — `exp_mitm` already measured the same
  wall from the other side (mean explained cost 10.34 with a 9.4 M-value
  closure vs the 14.1/target we spend), and the current anchor+cover machinery
  is 46 % below the pure-digit cost that MITM had to beat.
* **Keep the 3-instruction tree** (`MITM_MIN=4, MITM_MAX=3`): −32 raw /
  −7 merged on scored-50 for +130 % runtime. It is a genuine, if small, method
  delta and it is the only shape in the whole MITM family that pays. On a
  server sweep it is worth including as one more config (merge-time `min`), it
  is not worth replacing the current best config.
* **The next real lever is the non-target phase** (24.8 % of the program:
  persistent power table + the ~10 anchor-pool builds) and the fact that the
  model **overestimates** the target phase by 29 %. Closing *that* gap (a
  cheaper table, or a cost model calibrated to the measured emission) attacks
  100 % of the program instead of a 10 % tail that does not exist.
* **Not worth a server run**: a 0.25 % raw method at 2.3× runtime on top of a
  family that is already the best-served one.

## 6. Files / reproduce

```powershell
$env:PYTHONPATH="C:\Users\moneyforever\Desktop\kaggle\libs"
$env:TMP="C:\Users\moneyforever\Desktop\kaggle\tmp"; $env:TEMP=$env:TMP
cd santa-2026\exp_lns10
python obs_depth.py 3 4                                          # closure depth over starts -> 0 hits
python diag10.py 4                                               # top-decile share + MITM oracle
python diag10b.py 8                                              # model vs measured gap
python eval10.py --scored50 --set=PREF_Q0=True,FREE_P=True,LIVE_K=2,FREE_TRY=8,NALT=16
python eval10.py --scored50 --set=PREF_Q0=True,FREE_P=True,LIVE_K=2,FREE_TRY=8,NALT=16,MITM_MIN=4,MITM_MAX=3
python eval10.py --full     --set=PREF_Q0=True,FREE_P=True,LIVE_K=2,FREE_TRY=8,NALT=16,MITM_MIN=4,MITM_MAX=3
```

Files: `lns10_solver.py`, `diag10.py`, `diag10b.py`, `obs_depth.py`,
`eval10.py`, `diag10.json`, `full10.log`. Nothing written outside `exp_lns10/`,
nothing submitted, no public program file used.

## 7. Limitations (honest)

* The full-1000 run was started with ~13 minutes of budget left; if `full10.log`
  has no final line, the full numbers are **not** measured and the scored-50
  delta is the only measured attribution. The extrapolation (−32 × 20 ≈ −640
  raw, of which ~25 % survives the v27 merge) is an *estimate*.
* `diag10.py`'s oracle uses the free layer of the *winning* pass, i.e. it
  ignores the fact that `F` grows during the target phase (pinned operands,
  `LIVE_K` registers). The live numbers are the reliable ones; the oracle is a
  lower bound on MITM reachability.
* The MITM candidate price (number of internal nodes) is a **lower** bound of
  the real emission only when every leaf is resident; a leaf can be evicted by
  `reset()`, in which case `ex_node` fails and `try_plans` falls through. That
  is safe but it means the measured −32 understates what a perfect-scheduling
  MITM would get. The ceiling is still ~10 % of the target phase (§2.1).
* Practice-200 was not re-run for this slot (budget); the scored-50 families and
  the full run cover the same multiplicative/independent split.
