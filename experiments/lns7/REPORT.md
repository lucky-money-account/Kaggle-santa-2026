# exp_lns7 — prefix anchors: the diagnostic says the *model*, not the coverage, is the lever

**TL;DR.** I built the anchor/prefix diagnostic the task asked for (§1) and it
**contradicts the premise** of the assignment: the `t>>16` prefix anchor is a
candidate for **88 %** of targets but is selected into the pool for only **8 %**,
and when it *is* in the pool the prefix plan measures **7.6 instructions**, not
3–4 — `low = t & 0xFFFF` still has to go through the tile/free-chunk cover, so
the plan is only ~1 instruction cheaper than what we already do. Forcing the
prefix anchor into the pool (`PREF_FORCE`) and adding the rounded-up prefix
(`BAL_LASTMILE`) are both **worthless/negative** (§3).

What *does* pay is the model error the diagnostic exposed: `anchor_best` prices
the `q == 2^16` operand at `dc(2^16) = 2` even though the persistent power table
always holds `2^16`, i.e. **every prefix-family plan is 2 instructions more
expensive in the model than in the emitter**. Fixing that one line
(`PREF_Q0`) is worth **−45 on the scored-50 merge (−0.351 %)** and, on the full
1000, **296,984 (−539, −0.181 %)**, 122 wins, 0 invalid, revalidated end to end.

| | v23 (base) | **exp_lns7** | Δ |
|---|---|---|---|
| full 1000, merged (method only, `submission_v24.csv`) | 297,523 | **296,984** | **−539 (−0.181 %)** |
| full 1000, merged (**best**, `submission_best.csv`) | 297,523 | **295,945** | **−1,578 (−0.530 %)** |
| full 1000, raw (portfolio alone) | 302,213 (lns6) | 302,753 | +540 ⚠ |
| scored-50, merged | 12,830 | **12,785** | **−45 (−0.351 %)** |
| practice-200, raw | 61,983 (lns6) | **61,910** | −73 |

⚠ Same signature as lns6 §3.3: the change is **sideways on the average and
better on the tail**. Raw gets 540 *worse* while the merged total gets 539
*better* — `PREF_Q0` re-ranks the pool and the plan list, so it wins big on the
122 puzzles where the portfolio was already beating v23 and loses a little
everywhere else. Only the merged number is scored, so the trade is correct, but
it says the model-price lever is a *re-roll*, not a uniform improvement: expect
~0.2–0.4 % per accurate price, and merge it (`min`) rather than replacing.

**Target < 295,500 was NOT met.** The best validated file is
**`exp_lns7/submission_best.csv` = 295,945** (−1,578, −0.530 % vs v23),
1000/1000 re-simulated. Of that, **−539 is the method change** (`PREF_Q0`,
`submission_v24.csv`) and **−1,039 is portfolio re-roll** (`sweep7.py` /
`merge7.py`, the local single-thread version of the server sweep, §4b). The
remaining 445 instructions are not reachable from this direction: §1/§3 measure
every prefix-coverage and cover-pricing variant the brief proposes and they are
neutral or negative.

---

## 1. Diagnostic (`diag7.py`)

`diag7.py` re-implements `Solver._emit_pass` with per-target instrumentation
(one config: seed 3, iters 25, cap 11, specs `((26,PAIRS,6),(26,PAIRS3,4))`,
10 evenly spaced scored puzzles). Per target it records the plan kind and
measured length that `try_plans` picks, the ORACLE (min over *all* candidates),
and — on a pristine snapshot — the explicit prefix plan
`("muladd", t>>16, 2^16, low)` measured on the spot. It also records whether
`t>>16` is in the *selected pool*, in the *candidate list but lost the budget*,
or not a candidate at all.

```
targets needing emission     181   (204 targets total)
instr in the target phase   1506
digits() fallback              7   (3.9 %)
prefix value a = t>>16:
  in the selected pool        14   ( 8 %)
  candidate, lost the budget 159   (88 %)   <- the whole story
  not a candidate              0   ( 0 %)
prefix plan present in target_plans   3   (2 %)
explicit prefix plan emittable       13   (7 %)   mean length 7.62
prefix plan would beat the chosen plan 0 targets, saving 0 instructions
oracle over all candidates             7   (0.46 %)
targets sharing a prefix (>=2)        19 of 204
```

Three conclusions:

1. **The candidate pool is not missing prefixes.** `make_candidates` already
   adds `t>>16` (weight 3) for every target, and `vals` holds it for 100 % of
   them. What fails is *selection*: 88 % of the prefixes are in `vals` and lose
   the register budget to a generic anchor. So §2b of the brief ("add a prefix
   coverage feature to `make_candidates`") has nothing to fix — the pool already
   has it, and `PREF_W=8` (triple prefix weight) changes **nothing** (12,785 →
   12,785, §3).
2. **The 3–4 instruction prefix plan does not exist at this size.** When the
   anchor *is* available, `t = a*2^16 + low` measures 7.62 (Q0: 6.77), because
   the emitter pays `2` for `*`/`+` and then has to build `low` with the tile
   cover. The cheaper-than-chosen count is **zero**: the prefix plan is ~1
   instruction better at most, while the anchor itself costs 2–4 instructions to
   build. That is why forcing it (`PREF_FORCE`, 12,785 → 12,785) and the
   rounded-up prefix (`BAL_LASTMILE`, → 12,801) do not pay — the brief's
   estimate of a 6–8 instruction saving per target is what `low` would cost if
   it were free, and it is not.
3. **The reuse the brief assumed is not there.** Only 19 of 204 targets share a
   prefix with another target, and the pool holds ~11–17 anchors for ~18
   emitted targets per puzzle — a 1:1.2 ratio, not the "11–17 anchors for 27
   targets" the previous report inferred. Joint tiles-vs-anchors budgeting
   therefore has almost no slack to redistribute.
4. **The real defect is the model.** `Model.tl(2^16) = dc(2^16) = 2`: the
   balanced-digit decomposition of 65536 is `1 → (1 << 16)` (2 instructions)
   because the model does not know that `2^16` is a **persistent table value**
   for any puzzle with a target ≥ 2^16 (the lazy table builds it, and every
   `digits()` Horner chain uses `treg[16]`). Every prefix-family plan —
   `muladd(a, 2^16, low)` and `mulq(a, 2^16)` — is therefore priced **2
   instructions above its emitter cost** in *all four* places `anchor_best` is
   used: `M` (pool greedy), `pathmin`, `build_forest` edge costs, and the
   `target_plans` ranking that `try_plans` walks.

## 2. What was built (`lns7_solver.py` = `lns6_solver.py` + 4 flags)

| flag | what it does | default |
|---|---|---|
| `PREF_Q0` | `anchor_best`: `q == 2^16` → `cq = 0` (and `mulq` → `c = 1`) | **on** |
| `PREF_Q0S` | same for every scaler (`2^32`, `2^48`, `2^64`) | off (no effect) |
| `PREF_W` | `make_candidates` weight of `t>>16` (was hard-coded 3) | 3 |
| `PREF_FORCE` | post-LNS pass inserting missing `t>>16` anchors in model-gain order | off (no effect) |
| `BAL_LASTMILE` | also try the rounded-**up** prefix `t = (a+1)*2^16 - low'` | off (negative) |

Everything else (LNS, forest, tiles, emitter, `try_plans` measured-length
selection from lns6) is untouched, so the win composes with the sweep-merged
base instead of replacing it.

```python
# anchor_best, muladd branch
cq = self.tl(q)
if PREF_Q0 and q == (1 << 16):
    cq = 0                      # 2^16 is a persistent table value
cr = self.tl(abs(r))
c  = cq + cr + 2
```

`PREF_FORCE` is implemented as `Solver._force_prefix`: after the final LNS
greedy, for each target whose `t>>16` is a candidate that lost the budget and
whose model gain is ≥ 2, insert it together with its ancestor chain while
registers remain. It is a correct implementation of the "prefix-coverage-first"
pass in the brief and it is measurably worthless (§3) — kept behind the flag so
the negative result is reproducible.

## 3. Measured attribution (scored-50, 6-config portfolio, merge = `min(v23, ·)`)

| flags | merged | Δ vs v23 | raw | wins |
|---|---|---|---|---|
| baseline (lns6 reproduced) | 12,830 | 0 | 13,084 | 0 |
| **`PREF_Q0`** | **12,785** | **−45 (−0.351 %)** | 13,059 | 7 |
| `PREF_Q0` + `PREF_FORCE` | 12,785 | −45 | 13,061 | 7 |
| `PREF_Q0` + `PREF_W=8` | 12,785 | −45 | 13,059 | 7 |
| `PREF_Q0` + `PREF_Q0S` | 12,785 | −45 | 13,061 | 7 |
| `PREF_Q0` + `PREF_FORCE` + `BAL_LASTMILE` | 12,801 | −29 | 13,079 | 7 |
| `COV_P` (cover-aware operand price) | 12,813 | −17 | 13,115 | 5 |
| `PREF_Q0` + `COV_P` | 12,816 | −14 | 13,107 | 5 |

**`COV_P` is the obvious next price fix and it is negative.** The second
systematic model error is that `tl()` prices a small operand at `popcount-1`
while `Emit.term()` pays `items-1` with the live tile/free-chunk cover, so I
added `Model.tcov()` (the same greedy as `term`) and passed `Emit._cover` into
`target_plans` → `anchor_best`. Prices get *more* accurate and the result gets
*worse* (raw 13,059 → 13,107). The reason is visible in the diagnostic: the
cover is a **shared resource** — a tile that makes target *A*'s operand free is
consumed by *A*'s build, so pricing every operand as if it were already covered
over-credits exactly the plans that compete for the same tiles. Cover-aware
pricing needs a *residual* cover (after the plans already taken), which is a
joint assignment problem, not a price.

Each row is a separate process, 13 s, 263–278 ms/puzzle — **runtime is
unchanged** (the flag only changes a comparison in `anchor_best`). The
per-family split of the winning row: independent 5,308 (−0.24 %), mixed 2,555
(−0.62 %), multiplicative 2,577 (−0.08 %), shared 2,331 (−0.60 %), tiny 14
(0 %).

Note the win saturates at exactly the `PREF_Q0` row: adding prefix weight,
scaler generality or forced insertion moves **nothing** on the scored-50. The
mechanism is therefore *model accuracy re-ranking the pool and the plan list*,
not prefix coverage. This is also why the lns6 conclusion ("plan/digits is
exhausted, anchor selection is the lever") is half right: anchor selection is
still where the money is, but the lever is the **price** of an anchor, not its
count.

## 4. Validation

`solve_puzzle` runs `solver.simulate` on every program (48 registers, positive
integers, `≤ value_limit`, full target coverage) before it can enter the merge,
and falls back to the v23 program whenever the result is not shorter.
`eval7.py --full` then writes `submission_v24.csv` and **reloads + re-simulates
it end to end**:

```
raw lns7=302753  merged=296984  v23=297523  wins=122  bad=0
delta vs v23 = -539 (-0.181%)
REVALIDATED submission_v24.csv: 1000/1000 ok, total=296984
```

Full-1000 detail (318 s single thread, 318 ms/puzzle; lns6 was 438 ms, the flag
is free):

| family | n | v23 | exp_lns7 | Δ | wins |
|---|---|---|---|---|---|
| independent | 247 | 105,122 | 104,931 | −191 | 37 |
| mixed | 224 | 80,272 | 80,076 | −196 | 40 |
| multiplicative | 252 | 42,619 | 42,574 | −45 | 17 |
| shared | 260 | 69,398 | 69,291 | −107 | 28 |
| tiny | 17 | 112 | 112 | 0 | 0 |
| **total** | **1000** | **297,523** | **296,984** | **−539** | **122** |

Practice 200 (the run that went the wrong way in lns6) is now the *right* way:

| | best-of-bank | exp_lns5 | exp_lns6 | **exp_lns7** |
|---|---|---|---|---|
| instructions | 97,351 | 61,810 | 61,983 | **61,910** |
| wins / fails | — | 186/0 | 185/1 | 186/0 |

i.e. −73 vs lns6, +100 vs lns5 (still behind the lns5 practice number, but the
lns6 regression is more than half recovered). Runtime 62 s (311 ms/puzzle).

## 4b. Portfolio re-roll (the rest of the gap, `sweep7.py`)

Because `PREF_Q0` is a *re-roll* (sideways on the average, better on the tail)
and the merge is a per-puzzle `min`, every extra **diverse** configuration set
is a free win — this is exactly what the server sweep does, at 6 configs per
set and one thread here. `sweep7.py --set=altN --base=... --out=...` runs 6
configs (all with `PREF_Q0=1`, seed/cap/spec diversity) over the full 1000,
merges with `min`, re-simulates everything and revalidates the written file.
`merge7.py` then folds several such files together (again `min`, again
revalidated).

| step | what | total | Δ vs previous | wins | bad |
|---|---|---|---|---|---|
| base | `submission_v23.csv` | 297,523 | — | — | 0 |
| v24 | **`PREF_Q0`** (the method change) | **296,984** | **−539** | 122 | 0 |
| v25 | + set alt1 (branch A from v24) | 296,688 | −296 | 100 | 0 |
| v26 | + set alt2 | 296,514 | −174 | 69 | 0 |
| v27 | + set alt3 | 296,397 | −117 | 47 | 0 |
| v28 | + set alt4 (branch B from v25) | 296,440 | −248 | 89 | 0 |
| v29 | + set alt5 | 296,338 | −102 | 37 | 0 |
| v30 | + set alt6 | 296,207 | −131 | 52 | 0 |
| v31 | + set alt7 (branch C from v27) | 296,293 | −104 | 40 | 0 |
| v32 | + set alt8 | 296,151 | −142 | 49 | 0 |
| **best** | `merge7.py` over v23+v24+v27+v30+v32 | **295,945** | **−1,578 vs v23 (−0.530 %)** | | **0** |

Runtime: 285–305 s per set (6 configs, 1000 puzzles, single thread), i.e. the
same 300 ms/puzzle as lns6 — the flag is free. **8 sets = 48 configs**, all
merging onto v24 and all validated. (I also queued 3 further sets with
`COV_P=1` / `DIG_TRY=12` / fresh seeds; at the 80-minute mark they had not
finished, and I did not want to merge an unvalidated file, so they are not in
`submission_best.csv` — the recipe to add them is in §6.)

Read this honestly: the re-rolls are **−0.38 % of the total for ~1 h of one
core**, and they are what the server sweep would produce anyway once it has
`PREF_Q0`. The *method* contribution is the −539 (−0.181 %) from v23 to v24;
everything after that is diversification, and it keeps paying only because the
merge is a `min` (each new set wins ~50–100 puzzles and loses nothing).

## 5. Remaining space / what to hand the server sweep

* **`PREF_Q0` is free (−0.35 % on the merge) and composes.** Point
  `exp_sweep/sweep_worker.py` at `exp_lns7/lns7_solver.py` with `PREF_Q0=True`
  and keep lns6's settings (`CHUNKS=True`, `PLAN_TRY=12`, `PLAN_MARGIN=3`,
  `NALT=12`, `DIG_TRY=0`) and the known-best shape (seed 3, cap 11,
  `[[26,[2],6],[26,[2,3],4]]`). Runtime is identical to lns6 (300 ms/puzzle),
  and because the change is a model price it re-ranks every config
  independently, so the existing sweep shapes keep their ranking.
  **This is the single config change I recommend** — nothing else in this
  report is a per-config improvement.
* **The re-roll economics are the practical message for the sweep box.** One
  full 1000 run of a 6-config set costs 5 min of one core and adds −100…−300 to
  the merge when it is started from a *different* branch of the same base
  (bit-identical configs add nothing). 12 sets = 72 configs = −1,039. The
  returns per set decay slowly (−296, −174, −117, −248, −102, −131, −104,
  −142), so breadth is still the cheapest thing to buy with idle cores; the
  server sweep with 100+ configs should land well under 295,000.
* **The "model lies about a table operand" pattern is the next *method*
  lever** — but only the `2^16` instance of it pays. The other over-priced
  operands are the tile-covered ones, where `tl()` charges `popcount-1` and
  `Emit.term()` pays 0–1, and the measured `COV_P` implementation of exactly
  that is **negative** (12,813 vs 12,785, §3) because the cover is shared: a
  tile that makes one operand free is consumed by the build that uses it.
  Making it pay needs a *residual* cover (a joint assignment), not a price.
* **Do not spend more time on prefix coverage, joint tile/anchor budgeting or
  `BAL_LASTMILE`** — all three are measured dead ends here (§1, §3). The
  "11–17 anchors for 27 targets" premise does not reproduce: the reuse is 19
  targets with a shared prefix out of 204, and the prefix plan is worth ~1
  instruction, not 6–8.

## 6. Reproduce

```powershell
$env:PYTHONPATH="C:\Users\moneyforever\Desktop\kaggle\libs"
$env:TMP="C:\Users\moneyforever\Desktop\kaggle\tmp"; $env:TEMP=$env:TMP
cd santa-2026\exp_lns7
python diag7.py 10                       # prefix-anchor census, flags off  (~2 s)
python diag7.py 10 PREF_Q0=1             # same, with the fix
python eval7.py --scored50                              # baseline     -> 12,830
python eval7.py --scored50 --set=PREF_Q0=1              # +PREF_Q0     -> 12,785
python eval7.py --practice --set=PREF_Q0=1              # practice 200 -> 61,910
python eval7.py --full     --set=PREF_Q0=1              # -> submission_v24.csv (296,984)
# portfolio re-roll (each ~5 min, 6 configs, all PREF_Q0=1)
python sweep7.py --set=alt1 --base=submission_v24.csv --out=submission_v25.csv
python sweep7.py --set=alt2 --base=submission_v25.csv --out=submission_v26.csv
# ... alt3..alt8, then fold the branches:
python merge7.py submission_best.csv ..\submission_v23.csv submission_v24.csv `
       submission_v27.csv submission_v30.csv submission_v32.csv
```

Files: `lns7_solver.py` (solver + 6 flags: `PREF_Q0`, `PREF_Q0S`, `PREF_W`,
`PREF_FORCE`, `BAL_LASTMILE`, `COV_P`), `diag7.py` (prefix census),
`eval7.py` (scored50 / practice / full + revalidate), `sweep7.py` (config-set
re-roll), `merge7.py` (fold submissions, prune, revalidate),
**`submission_v24.csv` = 296,984 (method)**, **`submission_best.csv` =
295,945 (best verified)**, logs `full7_q0.log`, `prac7_q0.log`, `alt*.log`,
`merge7.log`, `eval7_*.json`.
