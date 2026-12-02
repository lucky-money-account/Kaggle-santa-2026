# exp_lns8 — cross-target operand sharing: the reuse is already harvested, the residual is 0.2 %

**TL;DR.** I built the two-level operand census the brief asks for (`diag8.py`) and it
**falsifies the premise**: within one puzzle, the constants the per-target plans build
are *almost never repeated*. Measured on 50 scored puzzles (1102 emitted targets,
10,288 target-phase instructions):

| level | what repeats | sharing upper bound |
|---|---|---|
| `Emit.operand(v)` — the constant a `muladd/mulq` plan asks for | 76 values used by ≥2 targets, 98 duplicate builds | **28 instr = 0.21 % of the program** |
| `Emit.term(e)` — the 16-bit digit pieces those operands are made of | 81 values used by ≥2 targets, 113 duplicate builds | **57 instr = 0.43 % of the program** |

That is the *upper bound*: it assumes every shared operand can be pinned in a
register for free and that plan selection does not move. The real thing, measured
by implementing exactly the pool the brief describes (`SHARE_K`, §3), is
**−6 instructions on the scored-50 (12,785 → 12,779, −0.047 %)**, **−93 on practice-200**,
**−396 raw / −258 merged on the full 1000** (296,984 → **296,726**), and it saturates
at `SHARE_K=4`: 8 and 12 pins give *bit-identical* programs, because **there are only
19 repeated-operand candidates in 50 puzzles** (`o_nsav` = 19, i.e. 0.38/puzzle).

The reason is structural, not an accident of sampling (§2): the **anchor pool already
is the cross-target sharing mechanism**. Any value that ≥2 targets really wanted with
a non-zero build cost had a positive marginal gain in `unsel_cost`, so the LNS/greedy
selection already bought it whenever the register budget allowed — 17.2 % of all
operand builds are `persist` hits (already shared). What is left in the per-target
phase is *unique by construction*: `q = t // a` is target-specific, and 106 of 310
operand builds are `digits()` builds of such values at 7.9 instructions each.
Pinning them shares nothing; it only steals registers from the tile cover and the
anchor pool, which are exactly the two budgets that have already been swept.

**Target < 293,500 is NOT met, and this direction cannot reach it.** The measured
gain is real, positive and free at merge time (−258 / −0.087 % on the full 1000,
folded into the local bank as **295,795**), but sharing is worth 0.077 instructions
per target while the gap to the public frontier is 4.8 per target: it is **1.6 % of
the gap**, and even a register-free implementation would cap at ≈1,270 raw
instructions (0.43 %), not 1,800.

---

## 1. Diagnostic (`diag8.py`)

`diag8.py` patches `Emit.operand` / `Emit.term` / `Emit.plan` and re-runs the *real*
`_emit_pass` (all tile specs, shortest pass kept, exactly as shipped), recording for
every target the plan kind, its length, every operand build (value, cost, `persist`
hit) and every 16-bit term build (value, popcount, cost, whether the live cover
already covers it). For each distinct value it computes the sharing bound
`sum_i c_i − min_i c_i` (build once, reuse for free) and the same bound capped at *P*
pinned registers, greedy by saving.

```
python diag8.py 10          # 10 scored, stride 100
python diag8.py 50          # 50 scored, stride 20  (= the scored-50 set)
```

### 10 puzzles (2008 instr total, 181 targets)

```
targets emitted             181   (1489 instr, 8.23/target, 74.3% of program)
plan kinds: muladd=129  add=30  mulq=8  sub=7  dig=7
--- L1 operand() ---   310 builds (1.71/target), 1191 instr (3.84/build),
                       17.4% already free (persist hit)
                       repeated: 10 values, 11 dup builds, 3 dup instr
                       SHARING UB = 3 instr = 0.20% of target phase / 0.15% of program
--- L2 term() ---      397 builds (2.19/target), 866 instr (2.18/build)
                       SHARING UB = 9 instr = 0.60% of target phase / 0.45% of program
top repeated term savings: [(3,12322,2), (1,272,2), (1,38,2), (1,25,2), (1,1104,2)]
scratch headroom in the target phase: 4, 2, -1, 41, 26, 0, -1, 17, 1, 30
```

### 50 puzzles (13,326 instr total, 1102 targets)

```
targets emitted            1102   (10288 instr, 9.34/target, 77.2% of program)
plan kinds: muladd=746  add=197  mulq=66  sub=53  dig=40
--- L1 operand() ---   1848 builds (1.68/target), 8480 instr (4.59/build) = 82.4% of
                       target phase; 17.2% free (persist hit)
                       repeated: 76 values (15 used >=3x), 98 dup builds, 28 dup instr
                       SHARING UB = 28 instr = 0.27% of target phase / 0.21% of program
--- L2 term() ---      2616 builds (2.37/target), 5866 instr (2.24/build)
                       repeated: 81 values (21 used >=3x), 113 dup builds, 57 dup instr
                       SHARING UB = 57 instr = 0.55% of target phase / 0.43% of program
pool candidates with saving>0:  19 at L1, 38 at L2
```

Three facts decide the question:

1. **The duplicate mass is tiny and, per puzzle, sub-instruction.** 28 + 57 = 85
   instructions over 1102 targets = **0.077 per target**. A program is a whole
   number of instructions, so most puzzles cannot gain anything at all: only 19 of 50
   puzzles have a single repeated operand whose saving is ≥1.
2. **The expensive operands are the unique ones.** L1 cost is 4.59/build, but the
   106 large (`≥ 2^16`) builds cost **7.90/build** and the 151 small ones 2.31/build.
   The large ones are `q = t // a` — a different number for every target, by
   definition. Sharing a *value* can never help them; what would help is a cheaper
   *decomposition* (a different direction, not this one).
3. **There is no register to share into.** `scratch headroom = 48 − sbase − ni` in
   the target phase is **0–4** on every large puzzle (10-puzzle run: 4, 2, −1, 26, 0,
   −1, 1 and 41/30/17 for the 3-6-target puzzles; 50-puzzle max 7). One plan needs
   `NSC = 4` scratch registers. A persistent pool can only exist by taking registers
   from the node pool (`cap`) or the tile budget — both are the zero-sum knobs the
   previous reports already swept (tiles truncate at ~18, `_retry_ladder` shrinks the
   pool). That is why the *upper bound* (0.43 %) is 8x the *measured* gain (§3).

## 2. Why the premise fails: the anchor pool is already the sharing mechanism

The brief's model is "11 instructions/target, 78 % of it operand building, and the
same 16-bit digit recurs across targets". The first two numbers reproduce exactly
(9.34/target, 82 % operand building here). The third does not, and the reason is
that `make_candidates` + `unsel_cost` + the LNS already perform *value-level
cross-target sharing with a register budget*:

* every constant any target's plan can use is a candidate (`make_candidates` adds
  `t>>16`, `t//a`, `t%a`, pairs, ...);
* the objective is `sum_a E[a] + sum_t min(dc(t), min_a C[t][a], pair)`, so a value
  wanted by *k* targets has marginal gain `(k−1)·cost` and the greedy/LNS buys it
  first — the forest is a DAG whose nodes are shared across targets;
* the emitter then hits it in `persist` for **0 instructions, 0 registers**.

So the *only* duplicates left in the target phase are values that lost the register
budget. They are rare because losing the budget means "wanted by few targets", and
few-target demand is the same thing as low duplication. The measured 17.2 % free-hit
rate is the share that was already captured.

The remaining lever in the same family — the tile/cover machinery — is the *mask*
level version of the same idea (`tile_order` sorts sub-sums by how many operands use
them), and it is budget-truncated at ~18 tiles, i.e. also already at its trade-off
point. Sharing did not get missed; it got priced.

## 3. What was built (`lns8_solver.py` = `lns7_solver.py` + a sharing pool)

`lns7_solver.py` + `SHARE_K / SHARE_F / SHARE_G`, all default **off**:

| flag | meaning | default |
|---|---|---|
| `SHARE_K` | max pinned shared operands (0 = feature off) | 0 |
| `SHARE_F` | a value must be wanted by ≥ F remaining targets | 3 |
| `SHARE_G` | and predicted saving `(F−1)·cost` must be ≥ G | 2 |

`solve_puzzle` is untouched, so `SHARE_K=0` is **bit-identical to lns7** (verified:
same lengths on 8 puzzles, same 12,785/13,059 on scored-50).

Mechanics (`Solver._pin_operands`, `Emit.pinned`, `Solver._share_try`):

1. after the node phase, `target_plans` gives each remaining target its top-ranked
   plan; the multi-set of its constant operands (`q`, `|r|`) is the demand;
2. a value with demand ≥ `SHARE_F` is **measured** on a snapshot (its real cost with
   the live cover, not the model price), rolled back, and scored `(count−1)·cost`;
3. the top `SHARE_K` are built once, put in `persist` (so `operand()`/`term()` hit
   them for 0 instructions in every later target) and their registers are added to
   `Emit.pinned`, which `Emit.reset()` skips — that is the whole "pool survives
   across targets" change (3 lines);
4. the cover is refreshed so a pinned small value is also a free cover chunk;
5. it runs as **one extra pass on the winning spec only** (`_share_try`), so a loss
   can only come from the pins, and a dead pass is dropped instead of failing.

## 4. Measured attribution

### scored-50 (6-config portfolio, merge = `min(v23, ·)`), 14 s each

| flags | merged | Δ vs `PREF_Q0` | raw | wins |
|---|---|---|---|---|
| `PREF_Q0` (lns7 baseline) | 12,785 | — | 13,059 | 7 |
| `+ SHARE_K=4, SHARE_F=2, SHARE_G=1` | **12,779** | **−6 (−0.047 %)** | 13,034 | 8 |
| `+ SHARE_K=2, SHARE_F=2, SHARE_G=1` | 12,779 | −6 | 13,034 | 8 |
| `+ SHARE_K=8` / `=12` | 12,779 | −6 | 13,034 | 8 |
| `+ SHARE_K=4, SHARE_F=2, SHARE_G=2` | 12,782 | −3 | 13,050 | 8 |
| `+ SHARE_K=4, SHARE_F=3, SHARE_G=2` (the brief's "frequency ≥ 3") | 12,785 | **0** | 13,059 | 7 |

Per family (K=4 row): independent 5,308 → 5,305, multiplicative 2,577 → 2,574,
mixed 2,555 and shared 2,331 unchanged, tiny 14. Runtime is unchanged (281–325 ms/
puzzle; the extra pass only runs on the winning spec).

`SHARE_K=8` and `=12` producing identical programs is the diagnostic's second
confirmation: the candidate supply runs out after 4 pins (in fact after **2**). The
brief's suggested threshold (`frequency ≥ 3`) captures **nothing at all** — the exact
confirmation of §1: by the time a value is wanted by 3 targets, `unsel_cost` already
bought it as an anchor.

### practice-200 and full-1000

Runs are single-process, `PREF_Q0=1, SHARE_K=4, SHARE_F=2, SHARE_G=1`.

| run | raw | vs lns7 `PREF_Q0` | merged vs v23 | Δ vs lns7 | wins | fails / invalid |
|---|---|---|---|---|---|---|
| practice-200 | **61,817** | 61,910 → **−93** | 61,798 (vs bank) | | 186/200 | 0 / 0 |
| full-1000 | **302,357** | 302,753 → **−396 (−0.131 %)** | **296,726** | 296,984 → **−258 (−0.087 %)** | 180 | 6 cfg / **0** |

Full-1000 by family (vs lns7):

| family | n | v23 | lns7 | **lns8** | Δ vs lns7 |
|---|---|---|---|---|---|
| independent | 247 | 105,122 | 104,931 | **104,893** | −38 |
| mixed | 224 | 80,272 | 80,076 | **80,037** | −39 |
| multiplicative | 252 | 42,619 | 42,574 | **42,501** | −73 |
| shared | 260 | 69,398 | 69,291 | **69,183** | −108 |
| tiny | 17 | 112 | 112 | 112 | 0 |
| **total** | **1000** | **297,523** | **296,984** | **296,726** | **−258** |

`eval8.py --full` reloaded and re-simulated the written file end to end:
`REVALIDATED submission_l8v1.csv: 1000/1000 ok, total=296726` (`bad=0`). Runtime 342 s
(342 ms/puzzle) vs 318 s for lns7, i.e. the extra pass costs **+7.5 %** (it only runs
on the winning spec of each config).

Folding it into the existing merged bank (`merge8.py`, per-puzzle `min`, prune,
revalidate):

```
python merge8.py submission_l8_best.csv ..\exp_lns7\submission_best.csv submission_l8v1.csv
  exp_lns7/submission_best.csv: 295,945
  submission_l8v1.csv:          296,726
  merged: 295,795   bad=0   REVALIDATED 1000/1000 ok, total=295795
```

So the **isolated method contribution is −258 on the merged total** (same 6 configs,
so this is not a re-roll), and **−150 on top of the 5-file 295,945 bank**. Against the
server's 295,306 bank expect the smaller end of that range, ~−100…−250 (a bigger bank
already contains more of the per-puzzle wins).

Capture rate: the diagnostic's register-free ceiling was 0.43 % of the program
(≈1,270 raw instructions); the measured pass captures **396 raw (31 %)**. The missing
69 % is exactly the register headroom (§1.3): every pin competes with the plan's own
`NSC=4` scratch and with the tile cover.


## 5. Remaining space / recommendation

* **Adopt `SHARE_K=4, SHARE_F=2, SHARE_G=1` in the sweep config.** It is free at
  merge time (a `min`, so it cannot lose), it is a pure method change (no re-roll),
  it costs +7.5 % runtime, and it wins **−258 on the full-1000 merge** and −93 on
  practice-200. `SHARE_K=8/12` and `SHARE_K=2` give identical programs, so don't
  bother tuning it; `SHARE_F=3` (the brief's "frequency ≥ 3") and `SHARE_G=2` are
  measurably worse (0 and −3 instead of −6 on scored-50), so use `F=2, G=1`.
* **Do not look for more here.** The duplicate mass is 0.077 instructions/target
  against a 4.8/target gap to the frontier, and the register headroom that would be
  needed to capture it is 0–4 registers on the puzzles that matter. Sharing is
  **1.6 % of the gap**; even a perfect, register-free implementation would have
  yielded ≈1,270 raw instructions (0.43 %), not 1,800.
* **The real target is the unique big operand.** 56 % of the target phase is
  `digits()` builds of large constants at **7.90 instructions each**, and they are
  unique by construction (`q = t // a`). No cross-target scheme (value sharing, mask
  sharing, tiles) touches them — they are 34 % of all operand builds and produce more
  instructions than everything else combined. A cheaper *decomposition* of a large
  constant from F (e.g. exploiting `q ≈ q'` relations, or a two-anchor `pair` plan
  that reuses another target's anchor as the base instead of building `q`) is where
  the remaining 4.8/target lives.
* **The one structural lesson to reuse:** the anchor pool *is* a cross-target DAG and
  it already prices reuse correctly (`unsel_cost` gives a value used by *k* targets a
  `(k−1)·cost` gain). Any future "share X across targets" idea should be checked
  against the same yardstick first: if the demand is real, the pool already bought it.

## 6. Reproduce

```powershell
$env:PYTHONPATH="C:\Users\moneyforever\Desktop\kaggle\libs"
$env:TMP="C:\Users\moneyforever\Desktop\kaggle\tmp"; $env:TEMP=$env:TMP
cd santa-2026\exp_lns8
python diag8.py 10                    # two-level operand census   (~1 s)
python diag8.py 50                    # the scored-50 sample      (~11 s)
python eval8.py --scored50 --set=PREF_Q0=1                          # 12,785 / 13,059
python eval8.py --scored50 --set=PREF_Q0=1,SHARE_K=4,SHARE_F=2,SHARE_G=1  # 12,779
python eval8.py --practice --set=PREF_Q0=1,SHARE_K=4,SHARE_F=2,SHARE_G=1  # 61,817
python eval8.py --full     --set=PREF_Q0=1,SHARE_K=4,SHARE_F=2,SHARE_G=1  # 302,357 / 296,726
python merge8.py submission_l8_best.csv ..\exp_lns7\submission_best.csv submission_l8v1.csv
```

Files: `lns8_solver.py` (= lns7 + `SHARE_K/SHARE_F/SHARE_G`, `Emit.pinned`,
`Solver._plan_operands/_pin_operands/_share_try`), `diag8.py` (two-level census),
`eval8.py` / `merge8.py` / `sweep8.py` (same drivers, retargeted),
`submission_l8v1.csv` = **296,726** (method, revalidated),
**`submission_l8_best.csv` = 295,795** (merged with the 295,945 bank, revalidated),
logs `ab8_share.log`, `full8.log`.

## 7. Limitations (honest)

* The census measures duplication **in the plans the current model chooses**. A joint
  assignment that *prefers* plans whose operands are already built is not bounded by
  it. But it would need ~10x the measured coincidence density to reach the target,
  and it is blocked by the same 0–4-register headroom.
* `fails=6` in the full run are config-level `emit` failures (a config that cannot
  place every target), not invalid programs; the share pass is additive and can never
  turn a success into a failure (`_share_try` returns the old `best`). All 1000
  programs re-simulated clean, `bad=0`.
* The 10- and 50-puzzle censuses are scored-set samples (stride 100 / 20). Practice-200
  is only measured end to end (−93 raw), not censused; the family split of the full run
  (§4) shows the gain is uniform across families, so the sample is not the story.

