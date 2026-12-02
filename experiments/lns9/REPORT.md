# exp_lns9 — `pair` plans are not a missing family (they are subsumed), but the *pricing* was broken: resident-aware plan pricing + target-as-base chaining

**TL;DR.** Two results, one negative and one positive.

1. **The `pair` family measures 0 uses because it does not exist as a separate
   family — it is already implemented.** A one-instruction pair `t = a op b` is
   exactly the existing `mulq` / `add` / `sub` / `div` plan whose *second*
   operand happens to be resident: `Emit.operand(q)` returns `persist[q]` for
   0 instructions, 0 registers. Measured on 10 scored puzzles / 169 emitted
   targets: **0 pair candidates are ever generated** (`Solver._pairs_into` only
   fills a dict keyed by the exact result and only from node×node /
   start×node), while the oracle over the *full* resident set finds
   **5 exact 2-resident hits, and all 5 are already emitted in 1 instruction**
   by the normal plan machinery. So `pair` is a solved case, not a missed one.
   What was actually wrong is the **price**: the model charges `dc(q)` (7-20
   instructions) for an operand the emitter gets for free, so the 1-2
   instruction plans that *use* the resident pool are ranked below expensive
   `digits()` plans and never reach the top-`NALT` candidate list.

2. **Fixing the price is worth −1,342 raw (−0.44 %) and −215 merged on the full
   1000** (`294,966`, `295,181 → 294,966`, `bad=0`, revalidated); merging the
   three lns9 settings into the v27 bank gives **294,901** (−280, revalidated),
   i.e. the biggest single-method delta of the lns6→lns9 chain apart from the
   anchor pool itself. Diagnostics put the *total* oracle for this family at
   0.25 instr/target (≈6,700 on the full set), so ~20 % of it is captured. The
   remaining 80 % is register pressure and candidate truncation, not missing
   plans.

   **Target < 294,000 is NOT met** (294,901; the gap to the goal is 901).

---

## 1. Diagnostic (`diag9.py`, `diag9b.py`, `diag9c.py`)

All three instrument the *real* emitter (patch `Emit.plan` / `Emit.operand` /
`Emit.try_plans` / `Solver.target_plans` / `Solver._emit_pass`, keep the pass
that produced the winning program); nothing is re-implemented.

### 1.1 Why `pair` is 0 (and why it should be)

`diag9.py 10` — 10 scored puzzles, 168-181 targets, 1,581 target-phase
instructions (9.41/target):

```
plan kinds: muladd 351  add 75  sub 24  mulq 24        (plan *calls*, not winners)
1-step pair candidates offered: 0        chosen: 0
operand builds: 825 calls, big(>=2^16) 268, avg 9.46 instr
```

`diag9b.py` (oracle over the *complete* resident set R = every value holding a
register after the anchor phase: starts, anchor pool, persistent powers, shared
tiles, pinned operands) — 6 puzzles, 161 targets:

```
A exact 2-resident 1-instr hits         5 / 161  (3.1 %)
   ... of which already emitted in 1 instr:  5 / 5  (100 %)
     examples: 242267404966 = 2*121133702483 (start-node)
               19376220     = 4*4844055      (start-node)
               78393240     = 30*2613108     (start-node)
B pair +- cheap remainder (2 instr)    18 targets, -21 instr
C target-as-base (t = anchor_best(t,t')) -19 instr  (UPPER bound, ordering ignored)
D near-miss operand (q = resident +- cheap) -4 instr on 2 builds  => DEAD END
```

So:

* **Every exact pair is already a 1-instruction plan.** The four "hits" in the
  sample are `t = start * node`; the `mulq` plan with `q = node` emits exactly
  one instruction because `operand(q)` hits `persist`. Making `pair` a
  first-class plan kind would duplicate an existing mechanism.
* `Solver._pairs_into` never finds them anyway: it is fed only
  node×node and start×node, it needs the exact result as a dict key, and it is
  skipped whenever `alts[i][0][0] <= 1`. That is *why* the counter reads 0 —
  the family is neither generated nor needed.
* The genuinely missing plans are the **2-instruction** ones: `t = a*b +- r`
  with `r` cheap, and `t = t' op q` with `t'` **another target that is still
  in a register** (the brief's "another target's persisted value as the base").
  Both are in the plan space only implicitly: `anchor_best(t, a)` *does*
  enumerate `q in {t//a - 1, t//a, t//a + 1}` and `r = t - a*q`, so the plan
  exists — but it is priced with `tlc(q) = dc(q)` even when `q` (or `r`, or
  `t'`) already sits in a register.

### 1.2 Where the target-phase instructions actually go (`diag9c.py 10`)

```
plan kinds (winners): muladd 124  add 28  mulq 10  sub 7
targets 169, target-phase 1572 (9.30/target)
  anchored on a RESIDENT value : 169 (100 %)      <- always, by construction
  with a RESIDENT operand (q/r):  47 (28 %)       <- the sharing already harvested
  1-instruction plans: 7    pair-kind plans: 0
```

100 % of plans are "resident anchor + one built operand". The only lever is the
built operand: 28 % of them are already free (that is the `persist` hit rate
the lns8 report measured at 17 % on a different sample), the rest are
`digits()` builds of *unique* large constants (`q = t//a`).

## 2. What was built (`lns9_solver.py` = `lns8_solver.py` + resident-aware pricing + live bases)

New flags, all default **off**:

| flag | meaning | default |
|---|---|---|
| `FREE_P` | price an operand that already holds a register at **0** | `False` |
| `LIVE_K` | keep the last K produced targets live as chain bases | `0` |
| `FREE_TRY` | free-aware extra candidates kept per target | `3` |

Mechanics (≈60 lines):

1. **`Model.anchor_best(t, a, cov, free)`** — `free` is the set of values that
   already have a register. Inside, `tlc2(x) = 0 if x in free else tlc(x,cov)`
   replaces every operand price (`q` of `mulq`, `q` of `muladd`, `|r|`, and `d`
   of `add/sub`, plus the `q0-1/q0/q0+1` variants). This is the whole "pair plan
   / anchor-as-base" idea: with `free`, `t = a*q +- r` with a resident `q` and a
   resident `r` prices at **2**, and `t = t' +- d` prices at **1**.
2. **`Emit.live`** — a `{value: reg}` layer consulted *before* `persist` by
   `operand()`, `term()` and `digits()`. `persist` stays permanent (as before);
   `live` entries are dropped when their register is released, so a stale
   register can never be read. `Emit.pinned` keeps a live register out of
   `reset()` for its lifetime.
3. **`Solver._chain_try`** — one extra emit pass on the *winning* spec (same
   table/tiles, so a loss can only come from the new pricing; a failed or
   longer pass is dropped, exactly the `_share_try` pattern). In that pass, per
   target, every persistent value (starts, anchor pool, powers, tiles, pins)
   and every live base is re-priced with `free`, the best `FREE_TRY` extra
   candidates are merged into the normal candidate list, and `try_plans` still
   picks the **shortest measured emission** — a wrong price costs time, never
   instructions.
4. `solve_puzzle` is untouched and `FREE_P=0, LIVE_K=0` is **bit-identical to
   lns8** (scored-50 raw 13,059 with `PREF_Q0=1`, the same number lns8 reports).

## 3. Measured attribution

### scored-50 (6-config portfolio, `PREF_Q0=1` baseline = lns8's best config)

| flags | raw | Δ raw | merged vs v27 | wins |
|---|---|---|---|---|
| lns8 `PREF_Q0=1` (bit-identical) | 13,059 | — | 12,703 | 0 |
| `+FREE_P=1` | 13,026 | **−33** | 12,699 | 2 |
| `+FREE_P=1, LIVE_K=1` | 12,998 | **−61** | 12,699 | 2 |
| `+FREE_P=1, LIVE_K=2, FREE_TRY=6` | **12,989** | **−70** | **12,698** | 3 |
| `+LIVE_K=2, FREE_TRY=6, PLAN_TRY=16` | 12,987 | −72 | 12,698 | 3 |
| `+LIVE_K=2, FREE_TRY=8, NALT=16` | **12,986** | **−73** | **12,696** | 4 |
| `+LIVE_K=3, FREE_TRY=6` (too much pressure) | 13,011 | −48 | 12,703 | 0 |
| `+LIVE_K=2, FREE_TRY=6, PLAN_MARGIN=6` | 12,997 | −62 | 12,698 | 4 |
| `+LIVE_K=2, FREE_TRY=6, DROP_T=2` (dead end) | 12,989 | −70 | 12,698 | 3 |
| `+DIG_TRY=2` (dead end) | 13,066 | +7 | 12,703 | 0 |
| `+DIG_TRY=4` (dead end) | 13,061 | +2 | 12,703 | 0 |

Reading: `FREE_P` (the pricing fix) is −33, the live-base chaining is another
−28, candidate widening −9, saturation beyond that (`LIVE_K=3` *loses* 22
instructions — the live base then eats the scratch the operand build needs).
**`DIG_TRY>0` makes things *worse*** — the digit-variant search is locally
greedy per operand and perturbs the register footprint; that confirms lns6's
decision to leave it at 0. **`DROP_T`** (dropping the 2 weakest anchors to buy
the live base a register) buys nothing: the register was never the binding
constraint on this sample, so the anchor loss and the gain cancel exactly.

### practice-200 (`FREE_P=1, LIVE_K=1`)

| run | raw | vs lns8 |
|---|---|---|
| lns8 (`PREF_Q0=1, SHARE_K=4`) | 61,817 | — |
| **lns9** | **61,534** | **−283 (−0.46 %)** |

(The practice driver's "base" column is a dummy in this harness; only the raw
totals are comparable.)

### full-1000 (three settings, `PREF_Q0=1, FREE_P=1`)

| run | raw | vs lns8 raw | merged vs v27 | wins | fails | bad | s/1000 |
|---|---|---|---|---|---|---|---|
| lns8 full | 302,357 | — | 296,726 | 180 | 6 | 0 | 342 |
| lns9 `LIVE_K=1` | 301,140 | −1,217 (−0.40 %) | 294,974 (−207) | 87 | 6 | 0 | 568 |
| lns9 `LIVE_K=2, FREE_TRY=6` | 301,034 | −1,323 (−0.44 %) | 294,970 (−211) | 91 | 6 | 0 | 407 |
| **lns9 `LIVE_K=2, FREE_TRY=8, NALT=16`** | **301,015** | **−1,342 (−0.44 %)** | **294,966 (−215)** | **94** | 6 | 0 | 404 |

`REVALIDATED submission_l9_LK1.csv: 1000/1000 ok, total=294974`
`REVALIDATED submission_l9_LK2.csv: 1000/1000 ok, total=294970`
`REVALIDATED submission_l9_LK2b.csv: 1000/1000 ok, total=294966`

Merging the three lns9 settings into the v27 bank (`merge9.py`, per-puzzle
`min`, prune, re-simulate):

```
..\submission_v27.csv:      295,181
submission_l9_LK1.csv:      294,974
submission_l9_LK2.csv:      294,970
submission_l9_LK2b.csv:     294,966
merged:                     294,901   bad=0   REVALIDATED 1000/1000 ok
```

So the isolated method contribution is **−1,342 raw / −215 merged** for the best
single setting, and **−280 merged** when the three settings are folded into the
bank (the 2nd/3rd setting add −69/-5 — config-level re-rolls, not method gains).

By family (merged vs v27, best run):

| family | n | v27 | **lns9** | Δ | wins |
|---|---|---|---|---|---|
| independent | 247 | 104,310 | 104,285 | −25 | 7 |
| mixed | 224 | 79,601 | 79,579 | −22 | 11 |
| multiplicative | 252 | 42,271 | 42,165 | −106 | 52 |
| shared | 260 | 68,887 | 68,825 | −62 | 24 |
| tiny | 17 | 112 | 112 | 0 | 0 |
| **total** | **1000** | **295,181** | **294,966** | **−215** | **94** |

Runtime 404-568 s = **404-568 ms/puzzle**, +18-66 % vs lns8's 342 ms (the chain
pass re-runs the whole target phase on every winning spec; the `LIVE_K=1` run
is the slowest because it keeps more passes alive). The multiplicative family
gains 2.5x its share — exactly where `t = a*q (+-r)` with a resident `q` is
most common.

## 4. Remaining space (honest)

* The **oracle** for this family is **0.25 instr/target** (B −21 + C −19 over
  161 targets, ordering ignored) = ≈6,700 instructions on the full set. The
  measured capture is **1,323 raw = ≈0.05/target → ~20 %**. The missing 80 % is
  *not* missing plans:
  1. register pressure — a live base costs a scratch register for a whole
     target and the target phase has 0-4 spare (`diag8 §1.3`); when it does not
     fit, `try_plans` measures a longer emission and the plan loses;
  2. candidate truncation — `PLAN_TRY`/`FREE_TRY` are saturated (widening them
     buys 2 instructions out of 50 puzzles);
  3. the remainder `r` of a *random* target pair is not cheap: the oracle's
     18/161 are 1-2 instruction wins each, not 8.
* **The big-constant decomposition direction is closed**: `D` (build `q` as
  `resident +- cheap`) finds only 2 opportunities (−4 instr) in 161 targets,
  because a random 40-48 bit `q` is ≥ 2^16 away from every resident; and
  `DIG_TRY>0` is measurably worse. 56 % of the target phase stays `digits()`
  builds at a measured 2.6-3.2 instructions per 16-bit digit, close to the tile
  cover's floor.
* **The frontier gap is not 4.8 instr/target.** Our `295,181` merged is
  `10.97 instr/target`; a 4.8/target gap would mean the frontier emits
  `6.2/target`, which is below the cost of the operand builds alone. The
  number is almost certainly **4.8 per puzzle** (≈4,800 total). Against *that*
  gap, exp_lns9's −207 is 4 %.

## 5. Recommendation for the sweep

* **Adopt `PREF_Q0=1, FREE_P=1, LIVE_K=2, FREE_TRY=8, NALT=16`.** It is free at
  merge time (a `min`), it is a pure method change, and it is the largest single
  method delta measured since lns6 (−1,323 raw / −211 merged on the full 1000;
  −73 raw / −7 merged on scored-50). `FREE_TRY=6, NALT=12` is within 3
  instructions on scored-50, so the tuning is saturated — use either.
* **Do not spend more on `pair`.** Exact 1-step pairs are already 1-instruction
  `mulq` plans; the count of them is 5/161 and all are already captured.
* **Do not re-enable `DIG_TRY`** (measurably worse) and **do not chase `q =
  resident +- cheap`** (2 opportunities in 10 puzzles).
* **Do not use `LIVE_K>=3`** (worse: the live base eats the operand's scratch)
  and **do not use `DROP_T`** (no gain, +10 % runtime).
* If more budget appears, the two knobs that still have headroom are the
  register budget (freeing anchor-pool registers that no remaining target
  needs, which would let `LIVE_K` grow) and `PLAN_TRY` *combined with* a larger
  `NALT`, both of which are blocked by the same 0-4 spare registers.

## 6. Reproduce

```powershell
$env:PYTHONPATH="C:\Users\moneyforever\Desktop\kaggle\libs"
$env:TMP="C:\Users\moneyforever\Desktop\kaggle\tmp"; $env:TEMP=$env:TMP
cd santa-2026\exp_lns9
python diag9.py 10                       # pair coverage + oracle A-D   (6 s)
python diag9b.py 6                       # dumps the exact pair hits    (8 s)
python diag9c.py 10 --set=PREF_Q0=1,FREE_P=True,LIVE_K=1   # attribution
python eval9.py --scored50 --set=PREF_Q0=1                        # 13,059 / 12,703
python eval9.py --scored50 --set=PREF_Q0=1,FREE_P=True,LIVE_K=2,FREE_TRY=8,NALT=16  # 12,986
python eval9.py --practice --set=PREF_Q0=1,FREE_P=True,LIVE_K=1   # 61,534
python eval9.py --full     --set=PREF_Q0=1,FREE_P=True,LIVE_K=2,FREE_TRY=8,NALT=16  # 301,015 / 294,966
python merge9.py submission_l9_best.csv ..\submission_v27.csv submission_l9_LK1.csv submission_l9_LK2.csv submission_l9_LK2b.csv
```

Files: `lns9_solver.py` (= lns8 + `FREE_P`/`LIVE_K`/`FREE_TRY`/`DROP_T`,
`Model.anchor_best(free=)`, `Emit.live`, `Solver._chain_try`), `diag9.py` /
`diag9b.py` / `diag9c.py`, `eval9.py` / `merge9.py`,
`submission_l9_LK1.csv` = **294,974**, `submission_l9_LK2.csv` = **294,970**,
`submission_l9_LK2b.csv` = **294,966** (all revalidated, `bad=0`),
**`submission_l9_best.csv` = 294,901** (merged with the v27 bank, revalidated),
logs `full9.log`, `full9b.log`, `full9c.log`, `ab9.log`.

## 7. Limitations (honest)

* The B/C oracles ignore **ordering** (a target can only serve as a base after
  it is produced) and **liveness** (the register must still be alive); the real
  capture is therefore below the oracle by construction, and I did not measure
  how much of the 70 % shortfall is each cause.
* `diag9c`'s pass selection can pick an earlier pass of the same length, so its
  before/after target-phase totals tie even when the end-to-end total improves;
  the end-to-end deltas (§3) are the reliable numbers.
* The full-1000 has `fails=6` config-level emit failures (same as lns8); they
  are not invalid programs and all 1000 programs re-simulated clean.
* The scored-50 sample is 50 % of the merge gain of the full set (−5 of −207);
  the full-set numbers are the ones to quote.
