# exp_lns13 — multiplicative decomposition of large constants: the upper bound is real (1.82 %) but the measured race does **not** survive the emitter's global layout — scored-50 merged −0.055 %, gate **not passed**

**TL;DR.** Step 1 (diagnostic, `diag13.py`) priced cand1 `v = a*b ± r` and
cand2 `v = q*2^16 ± r` against the resident pool at every target-phase
`digits()` build on 10 scored puzzles: 109 builds / 826 instructions, an
optimistic upper bound of **38 instructions = 1.82 % of the program**
(> the 1 % seal threshold, so implementation was approved). Step 2 races
those decompositions against the plain `digits()` build inside
`Emit.digits` — snapshot, measure, keep the shortest, exactly like
`DIG_TRY` / `try_plans`. The local races win constantly (12,433 of 52,428
races on scored-50, −27,179 instructions of local trial savings), yet the
shipped programs barely move: **scored-50 raw 12,455 → 12,729 (worse),
merged vs the 293,667 bank 12,646 → 12,639 (−7, −0.055 %, 2 wins)** against
a gate of −0.2 %, and **practice-200 regresses +1.92 %** against a gate of
≤ +0.3 %. On the full set the merged effect is −89 (35 wins, 293,578) —
real but two orders of magnitude below the submission threshold. Three control variants (win-margin ≥ 2, target-phase-only
racing, both) are all worse (merged +0 / −2 / +0). This is the same
signature as the sealed `DIG_TRY` direction (#11): a locally shorter
operand build perturbs the register layout and the plan-try cascade, and
the global effect eats the local win. **Do not promote; do not sweep.**

---

## 1. Results

Reference config for every run below: `PREF_Q0=1, FREE_P=1, LIVE_K=2,
FREE_TRY=8, NALT=16, NODE_TRY=1` (the lns9/lns10 measured config +
lns11 `NODE_TRY`), `solve_puzzle` default cfg ladder, single thread.
Baseline bank: `best/submission_best.csv` = **293,667** (md5
`b27d242d1187263e3a16009ed347ed91`, v30).

### scored-50 (i = 0,20,…,980), merged = per-puzzle min vs bank

| variant | raw | bank (same 50) | merged | Δ merged | wins |
|---|---|---|---|---|---|
| lns11 base (DECOMP off) | 12,455 | 12,646 | 12,646 | +0 | 0 |
| **lns13 DECOMP on, margin 0** | **12,729** | 12,646 | **12,639** | **−7 (−0.055 %)** | **2** |
| lns13 margin 1 (win by ≥ 2) | 12,789 | 12,646 | 12,646 | +0 | 0 |
| lns13 target-phase only | 12,767 | 12,646 | 12,644 | −2 (−0.016 %) | 1 |
| lns13 target-phase only + margin 1 | 12,813 | 12,646 | 12,646 | +0 | 0 |

Gate: scored-50 merged ≥ 0.2 % (= −25.3 here) — **not met** by any variant.
The two merged wins of the main variant on this sample are `scored_0021`
(−2 vs bank) and `scored_0481` (−5 vs bank). Per-puzzle raw deltas vs base
range from −9 to +37: the wins are small and the regressions are large,
the classic perturbation profile.

### practice-200

| config | raw total | Δ vs base |
|---|---|---|
| lns11 base | 61,584 | — |
| lns13 DECOMP on, margin 0 | 62,764 | **+1,180 (+1.92 %)** — gate (≤ +0.3 %) **failed** |

Robustness note: `practice_0068` is solved by the base ladder (345) but
returns no program under lns13 (every cfg variant fails) — a one-puzzle
solve-robustness regression of the racing variant. No invalid program was
ever produced in any run; every "invalid" count in the raw harness logs
is a solve failure (no program), not an illegal program.

### full 1000 (main variant only, for the record)

| raw (lns13 single config) | merged vs bank 293,667 | wins | invalid |
|---|---|---|---|
| 305,879 (996/1000 solved) | **293,578 (−89, −0.030 %)** | 35 | 0 |

The merged file was re-validated with the independent verifier
(issue #16 tool): **1000/1000 valid, total 293,578, errors 0**. The four
unsolved puzzles (`scored_0647`, `scored_0920`, `scored_0941`,
`scored_1000`) fail identically under the base ladder — pre-existing
lns11 behaviour (its own validation rejects the emitted programs,
e.g. `subtraction not positive`), not an lns13 regression; the merged
column uses the bank's programs for them.

`scored_0941` is unsolved by the reference ladder in **both** base and
lns13 (all 6 cfg variants emit a program that fails the solver's own
validation: `instr 474 result 3645705252042916 > limit 3579181650100585`).
Pre-existing lns11 behaviour under this ladder, neutral to every delta
above (the merged column uses the bank's program for it in all arms).

---

## 2. Mechanism (`lns13_solver.py` = lns11 + one block in `Emit`)

`DECOMP_TRY=0` is bit-identical to lns11 (verified: grid-10 totals and
every per-puzzle length match the base exactly, 2,093 = 2,093).

With `DECOMP_TRY=1`, `Emit.digits(v, dst)` — after the live/persist early
returns, outside the pass-1 census (`need is None`, same rule as
`DIG_TRY`), and only for `v ≥ 2^16` with model `dc(v) ≥ 5` — builds a
resident pool snapshot (persist ∪ live ∪ power table ∪ tiles) and
generates priced recipes:

- **cand1** `v = a*b ± r`, a, b resident: exact products, a ±2^16 window
  scan for cheap remainders, and exact hits for large resident remainders.
  r is priced by the live cover (`_rcost13`: resident 0, greedy submask
  cover over resident small values, one resident op = 1).
- **cand2** `v = q*2^16 ± r`, `0 ≤ r < 2^16`: q priced recursively —
  resident 0, small by cover, else its own cheapest cand1 recipe, else
  plain digits (`dc(q)`).

Each recipe plus the plain digits build is emitted on a snapshot and
measured; the shortest is re-emitted for real. Trials restore `self.ok`
in addition to the snapshot (rollback does not restore it, and a trial
that transiently exhausts scratch registers must not poison the pass —
Solver checks `net.ok` after the node/target phases). A recipe that fails
(register exhaustion, illegal intermediate) rolls back and simply loses.
Final ops write in-place into the recipe's own scratch register when no
`dst` is given, mirroring `_digits_steps`' accumulator reuse.

Counters over scored-50 (main variant): 52,428 races, 12,433 recipe wins,
27,179 instructions of *local* trial savings — against a shipped-program
effect of +274 raw / −7 merged. The gap between those two numbers is the
finding of this experiment.

---

## 3. Diagnostic evidence (step 1, `diag13.py`)

Instrumentation of the real emitter (wrapping `Emit.digits`, keeping only
the winning pass's builds, rollback-aware), 10 scored puzzles
(i = 0,20,…,180), reference config. Self-checks: my programs total 2,093
vs bank 2,051 on the same puzzles (single config vs merged bank, +2.0 %);
digits builds average 7.58 instructions (lns10 measured 7.90); model
`dc` sum 1,117 vs measured 826 (model 26 % pessimistic; team measured
≈29 %).

| target-phase digits builds | instructions | optimistic best | upper-bound saving |
|---|---|---|---|
| 109 (101 operand + 8 whole-target) | 826 | 788 | **38 = 4.6 % of builds / 1.82 % of program / ≈2.5 % of target phase** |

Candidate distribution over the 109 builds: cand2 finite price in 84,
contributing 31 of the 38; cand1 finite in 28, contributing 7; one-step
L1 in 5; cross-target reuse available in 3, contributing 0 (consistent
with sealed #10 — repeated large constants basically do not recur); 21
builds have no finite candidate at all. Savings are broad and shallow:
80 builds save 0, 23 save 1, 3 save 2, 3 save 3. Per-build candidate
costs are in `diag13_results.json` (kept with the experiment's working
files; the summary table above is the permanent record).

Side observation (out of scope, recorded only): node-phase builds on the
same sample show an upper bound of 32 over 47 builds / 259 instructions —
that is NODE_TRY's territory, not this issue's.

---

## 4. Negative conclusions

- **The direction does not pass the gate.** Best variant scored-50
  merged −0.055 % vs the required −0.2 %, practice-200 +1.92 % vs the
  allowed +0.3 %; the full-set merged effect is −89 (−0.030 %, 35 wins).
  The 1.82 % upper bound is not reachable through emit-time racing,
  because the bound prices every build independently while the emitter's
  choices are globally coupled.
- **Win-margin does not fix it** (margin 1: merged +0, 0 wins — the small
  wins that survive merging are exactly the 1-instruction ones).
- **Restricting the race to the target phase does not fix it either**
  (−0.016 %): node-phase anchor builds were not the perturbation channel.
- **`ok`-poisoning by trials is not the channel** (tested explicitly:
  preserving `net.ok` across trials changed no program on grid-50).
- Local trial savings (27 k instructions over scored-50) are a
  **misleading metric** for this emitter; only shipped-program lengths
  count. Same lesson as `DIG_TRY` (#11), now measured for decomposition
  candidates specifically.

Suggested seal text for `NEGATIVE_RESULTS.md` (Curator's call): "exp-lns13
大常量乘法分解（Emit 内实测竞速）：上界 1.82 %，实测 scored-50 合并仅
−0.055 %，局部胜出被寄存器布局/计划级联扰动吃掉，与 DIG_TRY 同签名。"

---

## 5. Reproduce

```bash
# data: data/puzzles.csv + data/practice_puzzles.csv (not in repo)
# harness used for every number above (kept in the experiment workdir):
python3 eval13.py lns13_base.py   0 scored   grid50 res_base_50.json
python3 eval13.py lns13_solver.py 1 scored   grid50 res_on_m0_50.json
EXTRA_FLAGS='{"DECOMP_MARGIN":1}' \
  python3 eval13.py lns13_solver.py 1 scored grid50 res_on_m1_50.json
EXTRA_FLAGS='{"DECOMP_TGT_ONLY":1}' \
  python3 eval13.py lns13_solver.py 1 scored grid50 res_on_tgt_50.json
python3 eval13.py lns13_base.py   0 practice all res_practice_base.json
python3 eval13.py lns13_solver.py 1 practice all res_practice_on.json
python3 eval13.py lns13_solver.py 1 scored   all res_full_on.json progs_full_on.csv
python3 diag13.py   # step-1 upper-bound diagnostic (needs lns13_base.py)
```

`lns13_solver.py` is self-contained (imports only the shared
`solver/solver.py`); set `DECOMP_TRY=1` via `set_flags` to enable.

---

## 6. Remaining headroom / what would have to change

The upper bound says the arithmetic is there; the racing mechanism
cannot collect it. A future attempt would need the decomposition choice
to be made where the global state is visible — e.g. pricing cand1/cand2
into `anchor_best` / the plan layer so the LNS selection sees them
(model-level, like FREE_P), or a post-pass rewrite of the shipped program
with whole-program revalidation. Both are larger changes than this
issue's scope and, given the measured signature, should start from this
report's numbers rather than from the upper bound alone.
