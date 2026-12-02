#!/usr/bin/env python3
"""diag13 — upper-bound diagnostic for issue #6 (exp-lns13 step 1: measure first).

Method (mirrors diag10/diag11: instrument the REAL emitter, no re-implementation):
- Run the lns11 solver (reference config) on 10 scored puzzles (scored-50 grid
  i = 0,20,...,180).
- Wrap Emit.digits to log every large-constant build of the WINNING program:
  value v, measured emitted length L, phase, resident pool snapshot
  (persist + live + power table + built tiles) at call time, and the set of
  values built earlier in the same program. Rollback-aware: builds emitted
  inside a trial plan that is later rolled back are dropped from the log.
- Price the issue's candidate decompositions against that pool, take the min:
    cand1  v = a*b +- r      a,b resident; r priced by the solver's own
                             small-value model (0 if resident)
    cand2  v = q*2^16 +- r   q priced recursively (resident / small model /
                             cand1); 2^16 is a resident table value
    cand3  v built earlier in the same program -> 0 (optimistic: ignores
                             register pressure; flagged as such)
    L1     v = a op b in one instruction from the pool
- Upper-bound saving per build = max(0, L - best). Reported against the whole
  program (exact), the digits-build total (exact), and the target phase using
  exp_lns11's measured 73.5% phase split (labelled as such).

Output: diag13_results.json + printed summary.
"""
import csv
import importlib.util
import json
import sys
import time

WORK = "/home/hatch/workspace/kaggle-santa/work-lns13"
sys.path.insert(0, WORK)  # so lns13_base can `from solver import ...`
BASE = WORK + "/lns13_base.py"
PUZZLES = "/home/hatch/workspace/user/files/puzzles.csv"
BANK = "/home/hatch/workspace/kaggle-santa/data/submission_best_main.csv"
OUT = WORK + "/diag13_results.json"

spec = importlib.util.spec_from_file_location("lns13_base", BASE)
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

# reference config: lns9/lns10 measured config + lns11 NODE_TRY
S.set_flags(PREF_Q0=True, FREE_P=True, LIVE_K=2, FREE_TRY=8, NALT=16, NODE_TRY=1)

# --------------------------------------------------------------------------- #
# instrumentation
# --------------------------------------------------------------------------- #
REGISTRY = []          # every Emit instance created during the current puzzle
WIN = {"prog": None}   # winning (pre-prune) program captured via prune_program
CUR = {"starts": [], "limit": 0, "targets": set()}

_orig_init = S.Emit.__init__
_orig_digits = S.Emit.digits
_orig_rollback = S.Emit.rollback
_orig_prune = S.prune_program


def _init(self, *a, **kw):
    _orig_init(self, *a, **kw)
    self._diag_events = []
    REGISTRY.append(self)


def _pool_of(net):
    pool = set(net.persist) | set(net.live)
    pool |= {1 << b for b in net.treg}
    pool |= {mask for (mask, _reg) in net.blist}
    pool.add(1)
    return pool


def _ever_built(starts, prog):
    regs = {}
    for k, v in enumerate(starts):
        regs[k] = v
    seen = set(starts)
    for op, i, j, d in prog:
        a, b = regs.get(i), regs.get(j)
        if a is None or b is None:
            continue
        if op == "+":
            r = a + b
        elif op == "-":
            r = a - b
        elif op == "*":
            r = a * b
        else:
            r = a // b if b and a % b == 0 else None
        if r is None:
            continue
        regs[d] = r
        seen.add(r)
    return seen


def _digits(self, v, dst=None):
    start = len(self.prog)
    pool = _pool_of(self)
    ever = _ever_built(CUR["starts"], self.prog)
    phase = self.phase
    r = _orig_digits(self, v, dst)
    if r is not None:
        self._diag_events.append({
            "v": int(v), "L": len(self.prog) - start, "phase": phase,
            "pool": sorted(pool), "ever": sorted(ever),
            "is_target": int(v) in CUR["targets"],
            "model_dc": self.m.dc(v),
            "_start": start, "_end": len(self.prog),
        })
    return r


def _rollback(self, snap):
    _orig_rollback(self, snap)
    cut = snap[0]
    self._diag_events = [e for e in self._diag_events if e["_end"] <= cut]


def _prune(prog, p):
    WIN["prog"] = [list(ins) for ins in prog]
    return _orig_prune(prog, p)


S.Emit.__init__ = _init
S.Emit.digits = _digits
S.Emit.rollback = _rollback
S.prune_program = _prune

# --------------------------------------------------------------------------- #
# candidate pricing
# --------------------------------------------------------------------------- #
INF = float("inf")


def rcost(r, pool, m):
    """Optimistic cost of having remainder r available.

    min of: resident -> 0; one pool op (L1) -> 1; greedy cover of r's bits by
    resident small values (tiles / powers / free chunks — the same cover the
    real term() uses) -> pieces-1 adds; the solver's small-value model scost.
    Deliberately optimistic so the resulting saving is a true upper bound.
    """
    if r == 0 or r in pool:
        return 0
    best = INF
    if r < (1 << 16):
        c = m.scost(r)
        if c < S.INF:
            best = min(best, c)
        pieces = 0
        rest = r
        smalls = sorted((x for x in pool if 0 < x < (1 << 16) and x & ~r == 0),
                        reverse=True)
        for x in smalls:
            if rest == 0:
                break
            if x & rest == x:
                rest ^= x
                pieces += 1
        if rest == 0 and pieces >= 1:
            best = min(best, pieces - 1)
    # r as a single op of two resident values
    for a in pool:
        for b in pool:
            if a + b == r or a * b == r or (a > b and a - b == r) or (b and a % b == 0 and a // b == r):
                return min(best, 1)
    return best


def cand1(v, pool, m, limit):
    best = INF
    plist = [a for a in pool if a > 1]
    for a in plist:
        if a > limit:
            continue
        for b in plist:
            p = a * b
            if p > limit:
                continue
            r = v - p
            if r == 0:
                return 1
            if r > 0:
                c = rcost(r, pool, m)
                if c < INF:
                    best = min(best, 2 + c)
            r2 = p - v
            if r2 > 0:
                c = rcost(r2, pool, m)
                if c < INF:
                    best = min(best, 2 + c)
    return best


def qcost(q, pool, m, limit):
    if q in pool:
        return 0
    if q < (1 << 16):
        return rcost(q, pool, m)
    return cand1(q, pool, m, limit)


def cand2(v, pool, m, limit):
    if (1 << 16) not in pool:
        return INF
    best = INF
    for q, r in ((v >> 16, v & 0xFFFF), ((v >> 16) + 1, ((v >> 16) + 1) * 65536 - v)):
        if r < 0 or r >= (1 << 16) or q * 65536 > limit + (1 << 16):
            continue
        qc = qcost(q, pool, m, limit)
        rc = rcost(r, pool, m)
        if qc < INF and rc < INF:
            best = min(best, qc + 1 + (0 if r == 0 else 1 + rc))
    return best


def price_event(e, m, limit):
    pool = set(e["pool"])
    ever = set(e["ever"])
    v, L = e["v"], e["L"]
    l1 = INF
    for a in pool:
        for b in pool:
            if a + b == v or a * b == v or (a > b and a - b == v) or (b and a % b == 0 and a // b == v):
                l1 = 1
                break
        if l1 == 1:
            break
    cands = {"L1": l1,
             "cand1_ab_pm_r": cand1(v, pool, m, limit),
             "cand2_q_2^16_pm_r": cand2(v, pool, m, limit),
             "cand3_reuse": 0 if v in ever else INF}
    best_name = min(cands, key=lambda k: cands[k])
    best = cands[best_name]
    if best >= INF:
        best, best_name = L, "none"
    best = min(best, L)
    return {"v": v, "L": L, "model_dc": e["model_dc"], "phase": e["phase"],
            "is_target": e["is_target"], "pool_size": len(pool),
            "cands": {k: (None if c >= INF else c) for k, c in cands.items()},
            "best": best, "best_kind": best_name, "saving": L - best}


# --------------------------------------------------------------------------- #
# driver
# --------------------------------------------------------------------------- #
def main():
    rows = []
    with open(PUZZLES, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)
    sample = [rows[i] for i in range(0, 200, 20)]
    bank = {}
    with open(BANK, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            bank[row["id"]] = len(json.loads(row["program"]))

    all_events = []
    per_puzzle = []
    for row in sample:
        p = {"id": row["id"],
             "starting_values": json.loads(row["starting_values"]),
             "targets": json.loads(row["targets"]),
             "value_limit": int(row["value_limit"])}
        CUR["starts"] = [int(s) for s in p["starting_values"]]
        CUR["limit"] = p["value_limit"]
        CUR["targets"] = set(int(t) for t in p["targets"])
        REGISTRY.clear()
        WIN["prog"] = None
        t0 = time.time()
        prog, info = S.solve_puzzle(p)
        dt = time.time() - t0
        if prog is None:
            print(f"{p['id']}: SOLVE FAILED {info.get('reason')}", flush=True)
            continue
        target_prog = WIN["prog"] if WIN["prog"] is not None else [list(i) for i in prog]
        evs = []
        for net in REGISTRY:
            if [list(i) for i in net.prog] == target_prog:
                evs = net._diag_events
        m = S.Model(CUR["starts"], CUR["limit"])
        priced = [price_event(e, m, CUR["limit"]) for e in evs]
        for pe, raw in zip(priced, evs):
            pe["pool"] = raw["pool"]
            pe["ever"] = raw["ever"]
        all_events.extend(priced)
        per_puzzle.append({"id": p["id"], "prog_len": len(prog),
                           "bank_len": bank.get(p["id"]),
                           "events": len(priced), "seconds": round(dt, 1)})
        print(f"{p['id']}: prog={len(prog)} bank={bank.get(p['id'])} "
              f"digits_builds={len(priced)} {dt:.0f}s", flush=True)

    tgt = [e for e in all_events if e["phase"] == "tgt"]
    tot_prog = sum(pp["prog_len"] for pp in per_puzzle)
    sum_L = sum(e["L"] for e in tgt)
    sum_best = sum(e["best"] for e in tgt)
    sum_model = sum(e["model_dc"] for e in tgt if e["model_dc"] < S.INF)
    saving = sum_L - sum_best
    summary = {
        "puzzles": per_puzzle,
        "total_prog_10": tot_prog,
        "tgt_digits_builds": len(tgt),
        "tgt_digits_instr": sum_L,
        "tgt_digits_model_dc_sum": sum_model,
        "upper_bound_best": sum_best,
        "upper_bound_saving": saving,
        "saving_pct_of_program": round(100.0 * saving / tot_prog, 2) if tot_prog else None,
        "saving_pct_of_tgt_phase_est": round(100.0 * saving / (0.735 * tot_prog), 2) if tot_prog else None,
        "events": all_events,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: summary[k] for k in summary if k != "events"},
                     ensure_ascii=False, indent=1), flush=True)


if __name__ == "__main__":
    main()
