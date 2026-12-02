# exp_lns11 — the "25 % non-target phase" is real (26.5 %) but it is **irreducible by pruning**: 7.3 % table + 19.2 % anchors at 9.5 instr/anchor, every anchor already used ≥1×

**TL;DR.** The non-target phase is real (26.5 % of the shipped program) but it is
**not reducible by pruning**: every anchor is used, each costs 9.5 instructions
and buys ~3.5 targets. The two things that *do* pay are (a) re-pricing anchors in
the pool selection and (b) measuring the anchor build instead of trusting the
model. Both are merge-time wins that leave the raw total worse:

1. **Exact phase split of the shipped program** (new `tblmark`/`nodemark` marks in
   the emitter, 10 scored puzzles): table **7.3 %**, anchor-pool build **19.2 %**,
   target phase **73.5 %**. exp_lns10's "25 %" is confirmed at **26.5 %**, and it
   survives pruning untouched (`prune_program` removes **2 instructions in
   3,566** — the emitter already ships only live code).
2. **"Find the low-use anchors and cut them" is a dead end — measured.** The pool
   builds **7.2 anchors/puzzle** (register budget 12.2) at **9.51 instr/anchor**;
   of 80 built anchors **0 are unused**, **8 are used exactly once**, 72 are used
   ≥2×. One-owner anchors are *break-even by construction* (a 9.5-instruction
   build replaces an 8-10-instruction `digits()` plan). Anchor **replacement** has
   no target either. The table is at its combinatorial floor (~21 distinct bit
   powers/puzzle, 1 instruction each).
3. **Pool *size* is the lever, and the merge metric — not the raw total — is what
   it moves.** `EDISC` (a per-cent weight on the anchor build price in the LNS
   selection only) at **160** gives **294,901 → 294,632 merged (−269), 81 wins**,
   while its **raw total is +2,287 worse**. A smaller pool re-plans the target
   phase and lands 8 % of the puzzles on a shorter program.
4. **`NODE_TRY` (measure, don't price, the anchor build): −128 merged, 65 wins,
   +89 raw.** It applies the exp_lns6 `try_plans` idea to the node phase: the
   forest edge plan and the plain `digits()` build are both emitted on a snapshot
   and the shorter one survives.

**The 293,900 goal is NOT met.** Final merged bank **294,452** (−449 vs 294,901,
`bad=0`, 1000/1000 revalidated): `base 294,901 → +NODE_TRY 294,773 (−128) →
+EDISC=160 294,513 (−260) → +EDISC=200 294,452 (−61)`. The whole non-target phase
is ~78 k instructions on the full set, but only ~1 % of the anchor cost is
mispriced (that is the `NODE_TRY` gain), the table is at its floor, and the pool
has no unused member — the remaining 18 % of the program cannot be reached by
pool pruning. What *is* reachable is the pool-size axis, worth −331 of the −449.

---

## 0. What this means for the sweep (the one transferable result)

**For a merge bank, rank configs by their win count, not by their raw total.** The
best config found here is *worse* on 919/1000 puzzles and better on 81, and it is
worth −269 — twice the value of the config that is nearly raw-neutral. The lns6→
lns9 reports ranked settings by raw delta, which systematically undervalues the
pool-size axis. Concretely: run `EDISC` ∈ {130, 160, 200} on the server and merge
by per-puzzle `min`. Measured here: {160, 200} alone = **−331**, and with
`NODE_TRY=1` = **−449**; `EDISC=130` is the one value still unmeasured full-set.


---

## 1. Diagnostic (`diag11.py`, `diag11b.py`, `diag11c.py`)

All diagnostics drive the **real** `Solver`/`Emit` (no re-implementation) and
classify the program that actually ships.

### 1.1 Post-prune dependency depth (all 1000, `diag11.py post`)

For every instruction of the current best submission (`submission_l9_294901.csv`,
294,901, `bad=0`) I computed the distance in instructions to the nearest target
that consumes its result:

```
L0 (produces a target)        26,958  9.14%   ops {+:15051 -:9546 *:2345 /:16}
L1 (operand of a target)      46,446 15.75%
L2                            59,219 20.08%   pow2=10,644  small(<2^16)=38,901
L3                            51,910 17.60%
L4                            40,757 13.82%
L5                            30,447 10.32%
L6                            19,256  6.53%
L7..L13                       19,883  6.74%
dead / unattributed               25  0.01%
                                 ------
total                        294,901
```

This is **not** a phase split (the dependency cone of a target includes its
operand builds), but it is a useful fact: the average program is a ~11-deep
instruction chain per target, with only 9.1 % of the instructions being the
"final" target step. There is no shallow sub-program to re-factor: 90.9 % of the
instructions feed a target through at least one intermediate. It also confirms
exp_lns10 §2.1 from the other side: the cost is spread evenly over depth, not
concentrated in a tail.

### 1.2 Exact phase split of the emitted pass (`diag11c.py 10`)

`lns11_solver._emit_pass` now records `tblmark` (end of the table build) and
`nodemark` (end of the anchor-pool build), so the three phases can be read off
the emitted program directly instead of inferred from `net.ninstr` /
target-plan lengths:

```
10 scored puzzles, lns9 flags: raw=3,566  pruned=3,564   (prune saves 2)
  table     260   7.30%
  node      685  19.22%
  target  2,621  73.54%
  anchors 72 built (7.2/puzzle, register budget 12.2) = 9.51 instr/anchor
  by family:  independent  table 6.4% node 15.0%
              mixed        table 6.0% node 19.5%
              shared       table 8.6% node 27.2%
              multiplicative (tiny puzzle) table 23.9% node 26.8%
```

So the non-target phase is **26.5 %** of the shipped program (exp_lns10 measured
24.8 % pre-prune on a different 8 puzzles — same thing). Two components:

* **table 7.3 %** = the `1` build + the persistent bit powers + the shared
  tiles: **~21 power-of-two instructions per puzzle**. This is at the
  combinatorial floor: `k` distinct powers from `1` need ≥`k` instructions
  (each instruction creates exactly one new value) and `_build_needed` already
  builds only the powers the operand census asks for, so the only way to shrink
  it is to make operands need *fewer distinct bits* — that is a target-phase
  change, not a table change.
* **anchor pool 19.2 %** = 7.2 anchors × 9.51 instructions. This is the only
  part with any slack, and §1.3 shows the slack is tiny.

### 1.3 Is the pool wasteful? No (`diag11b.py 10`)

For every anchor in the winning pool I counted how many instructions of the
pre-prune program read its register:

```
80 anchors over 10 puzzles
  built but never read :  0   (0 %)
  read exactly once    :  8   (10 %)
  read 2+ times        : 72   (90 %)
```

Mean service ≈ 3.5 target reads per anchor (269 anchors-worth of pool for ~30
targets/puzzle). And post-hoc `prune_program` removes **2** instructions out of
3,566 — the value-based prune has nothing left to eat, i.e. **the emitter never
ships an anchor it did not use**. "Find the anchors built but hardly used and
cut them" therefore has an empty target set on the scored families.

The one-owner anchors (8/80) are the only pruning candidates, and they are
break-even: dropping one saves its 9.5-instruction build and forces one target
onto a `digits()` plan that costs 8-10 instructions, with a register freed (worth
0-2 more). Measured: it does not pay (§2.1).

## 2. What was tried (`lns11_solver.py` = `lns9_solver.py` + 2 flags)

| flag | meaning | default |
|---|---|---|
| `EDISC` | per-cent weight on the anchor build price `E[j]` **in the LNS selection objective only** (100 = lns9; <100 buys more anchors, >100 fewer) | `100` |
| `NODE_TRY` | for every anchor build, emit the forest edge plan **and** `digits()` on snapshots, keep the shorter (0 = lns9 behaviour) | `0` |

`EDISC=100, NODE_TRY=0` is bit-identical to lns9: scored-50 raw **12,986**, which
is exactly the lns9 best-config number (and merged **12,694** against
`submission_l9_294901.csv`, i.e. the current submission is already the merge
floor on this sample: 0 wins).

### 2.1 Selection weight (`EDISC`) — the strongest lever (pool *size*, not per-anchor pruning)

scored-50, base = `submission_l9_294901.csv` (merged = per-puzzle `min`):

| EDISC | anchors | raw | Δ raw | merged | wins | ms/puzzle |
|---|---|---|---|---|---|---|
| 100 (lns9) | 7.2/pz | 12,986 | — | 12,694 | 0 | 318 |
| 70 (more anchors) | — | 13,157 | +171 | 12,689 | 2 | 307 |
| 50 | — | 13,262 | +276 | 12,694 | 0 | 355 |
| 35 | — | 13,199 | +213 | 12,693 | 1 | 482 |
| 130 (fewer anchors) | — | 13,046 | +60 | 12,686 | 4 | 489 |
| **160** | — | 13,057 | +71 | **12,673** | **4** | 511 |
| 200 | — | 13,192 | +206 | 12,679 | 3 | 500 |

Reading: **every** off-100 setting makes the raw total worse and the merged total
better. On scored-50 that looked like a pure re-roll (−21 at best), but the full
run (§3) shows it is the **strongest lever found in this slot**: `EDISC=160` is
**−269 merged / 81 wins** on the full 1000 while its raw total is **+2,287
worse**. The mechanism is not noise: a smaller pool makes the *target* plans
different (a target that was served by a pool anchor now takes a `digits()` or
`t a*q+-r` plan), which is a different point in the plan space, and 8 % of the
puzzles land on a shorter program there.

Consequence for the sweep: **for a merge bank, the objective is the win count,
not the raw total.** A config that is worse on 92 % of the puzzles and better on
8 % is worth −269. That is exactly the opposite of how the lns6→lns9 reports
ranked configs.

Anchor **replacement** (the brief's item 2) is still not implementable against
this data: there is no unused anchor to replace (0/80), and replacing a used one
changes the plan of every target that used it. What *does* work is changing the
pool *size* (the `EDISC` axis), which is a global re-plan, not a per-anchor edit.

### 2.2 `NODE_TRY` — measured, small, real

| flags | raw | Δ raw (scored-50) | merged | wins | ms/puzzle |
|---|---|---|---|---|---|
| lns9 baseline | 12,986 | — | 12,694 | 0 | 318 |
| **+`NODE_TRY=1`** | **12,955** | **−31 (−0.24 %)** | **12,686** | **3** | 503 |
| `+NODE_TRY=1, EDISC=160` | 13,062 | +76 | 12,676 | 3 | 514 |

By family on scored-50 (`NODE_TRY=1`): independent −6 (1 win), mixed −1 (1),
shared −1 (1), multiplicative 0, tiny 0. The scored-50 raw gain did **not**
reproduce at scale (full-set raw **+89**, §3) — the per-anchor shortening is real
(the emitted build is never longer than lns9's for the same registers) but it
changes register pressure downstream, so the end-to-end effect is a wash plus a
per-puzzle left tail. The merge still collects **−128** from that tail.

## 3. Full 1000

`full11.log` / `full11b.log`, lns9 flags + one flag at a time:

| run | raw | vs lns9 raw | merged vs 294,901 | wins | fails | bad | s/1000 |
|---|---|---|---|---|---|---|---|
| lns9 `LIVE_K=2, FREE_TRY=8, NALT=16` (reference) | 301,015 | — | — | — | 6 | 0 | 404 |
| lns11 `+NODE_TRY=1` | 301,104 | **+89** | **294,773 (−128)** | 65 | 6 | 0 | 509 |
| lns11 `+EDISC=160` | 303,302 | +2,287 | **294,632 (−269)** | **81** | 14 | 0 | 542 |
| lns11 `+EDISC=200` | 305,841 | +4,826 | 294,736 (−165) | 61 | 29 | 0 | 581 |

```
REVALIDATED submission_l9v1.csv: 1000/1000 ok, total=294773   (NODE_TRY)
REVALIDATED submission_l9v1.csv: 1000/1000 ok, total=294632   (EDISC=160)
REVALIDATED submission_l9v1.csv: 1000/1000 ok, total=294736   (EDISC=200)
```

By family (merged vs 294,901):

| family | n | base | NODE_TRY | EDISC=160 | best Δ | wins (E160) |
|---|---|---|---|---|---|---|
| independent | 247 | 104,279 | 104,255 | **104,202** | −77 | 16 |
| mixed | 224 | 79,549 | 79,528 | **79,489** | −60 | 17 |
| multiplicative | 252 | 42,154 | 42,121 | **42,069** | −85 | 32 |
| shared | 260 | 68,807 | 68,757 | **68,760** | −47 | 16 |
| tiny | 17 | 112 | 112 | 112 | 0 | 0 |

**Honest reading of both flags.** Neither improves the raw total; both improve the
merged total, and `EDISC=160` (the pool-size axis) is twice as valuable as
`NODE_TRY` (the build-method axis). `NODE_TRY` only ever shortens an individual
anchor build, but that changes downstream register pressure, so most puzzles are
a wash and 65 win. `EDISC=160` selects a *smaller* anchor pool: the target phase
then pays more on average (hence +2,287 raw) but on 81 puzzles it lands on a
strictly shorter program. Both are free at merge time (`min` per puzzle) and
neither can make any puzzle worse than the lns9 bank.

`submission_l11_best.csv` = base ∪ {NODE_TRY, EDISC=160, EDISC=200}, `bad=0`,
revalidated **294,452**.

### 3.1 Merge attribution (per-puzzle `min`, all validated)

| bank | total | vs 294,901 | marginal |
|---|---|---|---|
| `submission_l9_294901` (base) | 294,901 | — | — |
| + `NODE_TRY=1` | 294,773 | −128 | −128 |
| + `EDISC=160` | 294,513 | −388 | **−260** |
| + `EDISC=200` | **294,452** | **−449** | −61 |
| (for reference) base + E160 + E200, no NODE_TRY | 294,570 | −331 | |
| (for reference) base + NODE_TRY + E200, no E160 | 294,614 | −287 | |

Single-config wins: `EDISC=160` 81, `NODE_TRY` 65, `EDISC=200` 61 — the three
configs only partly overlap, which is why the union (−449) is larger than any of
them.

```
REVALIDATED submission_l11_best.csv: 1000/1000 ok, total=294452
```

## 4. Remaining space (honest accounting)

| bucket | share | can it move? |
|---|---|---|
| target phase (plans + operand digit builds) | 73.5 % | this is exp_lns9/lns10 territory; exp_lns10 measured the model is a 28.8 % **upper** bound here, and MITM/`DIG_TRY`/pair are all closed |
| anchor pool build | 19.2 % | 7.2 anchors × 9.5 instr; 0 unused, 90 % used ≥2×. **Shrinking the pool does not save its cost** (the targets pay it back), but *changing* the pool lands 8 % of puzzles on shorter programs: `EDISC` 160/200 are worth **−331 merged** |
| table (powers + tiles) | 7.3 % | at the combinatorial floor (1 instr per distinct bit power, ~21/puzzle); shrinking needs *operands* with fewer distinct bits |

The whole non-target phase is 26.5 % ≈ 78 k instructions on the full set, and it is
**already the minimum of its own design**: prune has nothing to remove, the pool
has no unused member, and each anchor costs what its value costs. The two levers
that move anything are (a) *how* an anchor is built (mispricing ≈1 %, `NODE_TRY`
takes it, −128 merged) and (b) *which* anchors there are, i.e. the pool size
(`EDISC`, −331 merged) — the latter does not reduce the non-target phase at all,
it re-plans the target phase around a different pool. To actually shrink the
19.2 % one has to
change what the anchors *are* (a joint target-plan+pool optimisation, e.g. doing
the emission inside the LNS loop and feeding measured per-anchor usage back into
the selection) — which is a much larger change than a flag and is what exp_lns9
§5 already flagged as the next real item.

### 4.1 Post-hoc levers measured and closed

* **Post-hoc pruning**: `prune_program` removes 2 instructions in 3,566 on the
  current programs (and on 2 of 10 puzzles its value-based rule produces an
  invalid program and is rejected). Nothing to win.
* **Copy propagation of `*1` MOVs**: measured on 100 shipped programs, the op
  histogram is `+ 20,755 / * 6,791 / - 2,485 / / 102` (30,133 instructions) and
  only **161 are `x*1` copies (0.53 %, 1.6/puzzle)**. The emitter already writes
  most digit steps in place (`_digits_steps` reuses the accumulator), so the
  ceiling of a copy-prop peephole is ~1.6 k instructions on the full set and
  most of those copies have their source overwritten before the last read (not
  removable). Closed.
* **Table compression**: ~21 distinct bit powers per puzzle, each 1 instruction
  (a power can only be created as one new value) — combinatorial floor. Closed.


## 5. Recommendation for the sweep

* **Adopt all three configs** (`PREF_Q0=1, FREE_P=1, LIVE_K=2, FREE_TRY=8,
  NALT=16` plus one of `NODE_TRY=1` / `EDISC=160` / `EDISC=200`). Measured union:
  **294,452 (−449)**, `bad=0`. They are merge-safe (`min` per puzzle): none can
  make a puzzle worse than the lns9 bank.
* **Rank configs by win count, not by raw.** `EDISC=160` is +2,287 raw and −269
  merged; `NODE_TRY=1` is +89 raw and −128 merged. The pool-size axis
  (`EDISC` 130/160/200) is worth ~4× the build-method axis per unit of work, and
  it is the only axis in this slot that is not saturated (160 > 200 > 130 on
  scored-50 / full).
* **Do not** pursue anchor-pool *pruning/replacement* (0/80 unused anchors;
  one-owner anchors are break-even), **do not** pursue table compression
  (combinatorial floor), **do not** chase `EDISC<100` (raw worse in every
  direction, and the merge gain is at `EDISC` 130-200).
* Runtime: 509-581 s/1000 (+26-44 % vs lns9's 404 s) for `NODE_TRY` / `EDISC` —
  both are emitter-side, so a server sweep can run them as normal configs.
* If the sweep has spare slots, `EDISC=130` (4 wins on scored-50) and
  `EDISC=160, NODE_TRY=1` (3 wins) are the next two candidates; expected
  additional −50 to −100.

## 6. Reproduce

```powershell
$env:PYTHONPATH="C:\Users\moneyforever\Desktop\kaggle\libs"
$env:TMP="C:\Users\moneyforever\Desktop\kaggle\tmp"; $env:TEMP=$env:TMP
cd santa-2026\exp_lns11
python diag11.py post 1000     # depth split of the shipped 294,901 programs
python diag11c.py 10           # exact table/node/target split + instr per anchor
python diag11b.py 10           # per-anchor read counts (unused / once / 2+)
python eval11.py --scored50 --set=PREF_Q0=1,FREE_P=1,LIVE_K=2,FREE_TRY=8,NALT=16,EDISC=160
python eval11.py --scored50 --set=PREF_Q0=1,FREE_P=1,LIVE_K=2,FREE_TRY=8,NALT=16,NODE_TRY=1
python eval11.py --full     --set=PREF_Q0=1,FREE_P=1,LIVE_K=2,FREE_TRY=8,NALT=16,NODE_TRY=1
python eval11.py --full     --set=PREF_Q0=1,FREE_P=1,LIVE_K=2,FREE_TRY=8,NALT=16,EDISC=160
python eval11.py --full     --set=PREF_Q0=1,FREE_P=1,LIVE_K=2,FREE_TRY=8,NALT=16,EDISC=200
python merge11.py submission_l11_best.csv ..\submission_l9_294901.csv submission_l11_node.csv submission_l11_edisc160.csv submission_l11_edisc200.csv
```

Files: `lns11_solver.py` (= lns9 + `EDISC`, `NODE_TRY`, `tblmark`/`nodemark`),
`diag11.py` / `diag11b.py` / `diag11c.py`, `eval11.py`, `merge11.py`,
`full11.log` / `full11b.log` / `full11c.log`, `edisc_up.log`, `node_try.log`,
`submission_l11_node.csv` (294,773), `submission_l11_edisc160.csv` (294,632),
`submission_l11_edisc200.csv` (294,736), **`submission_l11_best.csv` = 294,452**
(merged, `bad=0`, revalidated).

## 7. Limitations (honest)

* The phase split is measured on **10** scored puzzles (`diag11c`) and the
  per-anchor usage on the same 10 (`diag11b`); both are small samples, but they
  agree with the independent 8-puzzle pre-prune measurement in exp_lns10.
* `prune_program` is value-based, not register-liveness-based, and it can
  occasionally produce an invalid program; `solve_puzzle`/`merge11` re-validate
  and fall back. On this solver it fires on ~2 instructions per 3,566, so it is
  not a lever either way.
* `NODE_TRY` costs +58 % runtime for a raw *loss*; it only pays through the merge.
  `EDISC` costs +34 % runtime for a raw loss of the same kind. Neither is a
  scoring method by itself — they are merge-bank configs.
* The `EDISC` runs have more config-level emit failures (14 at 160, 29 at 200 vs
  lns9's 6); every returned program still re-simulates clean (`bad=0`), and a
  failed cfg only costs a variant.
* `EDISC=130` was **not** run on the full set (scored-50 only: 4 wins, −8 merged),
  so the pool-size axis is measured at two points (160, 200), not a curve.
* The `NODE_TRY` gain and the `EDISC` gain are **partly overlapping**: their
  single-config win sets are 65 / 81 / 61 out of 1000, and the union is −449, not
  the sum (−562).
