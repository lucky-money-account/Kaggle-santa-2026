"""Santa 2026 -- exp_lns13: lns11 + measured multiplicative decompositions
of large constants (issue #6).

The base is experiments/lns11/lns11_solver.py unchanged, except for the
exp_lns13 block in Emit: with DECOMP_TRY=1, building a large constant in
digits() additionally races cand1 (`v = a*b +- r` over resident values) and
cand2 (`v = q*2^16 +- r`, q built cheaply) against the plain digits build,
each emitted on a snapshot and measured; only the shortest survives.
DECOMP_TRY=0 is bit-identical to lns11.

Original lns11 docstring: *chained* anchor pool + LNS.

Contrast with exp_lns (flat pool): there an anchor was always built from the
free layer F in one shot, so the model could not express "anchor2 = anchor1*2^16
used by 12 targets" -- the structure CSE/v11 live on.  Here the pool is a
**forest**:

    anchor  -> parent anchor (or root, built from F)
    edge    -> 1..4 instructions (x2^16, *q, *q +- r, +-r, /q)
    register-> one persistent register per anchor, built in topological order

Targets are built by a last-mile plan from *one* anchor (t = a*q +- r, ...) or by
a **two-anchor plan** (t = a1 op a2, one instruction).  The objective is

    f(S) = sum_{a in S} E[a]  +  sum_t min( dc(t), min_{a in S} C[t][a], pair )
    E[a] = marginal cost of a given its parent is built
    C    = last-mile cost, dc = balanced base-2^16 digit cost from F

minimised by greedy path-gain + LNS (destroy / repair).  Everything is emitted
with a register-aware emitter and validated by solver.simulate.
"""
import sys, pathlib, json, time, random, bisect
from math import gcd
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from solver import load_puzzles, simulate, load_submission, write_submission, \
    prune_program

N_REGS = 48
NSC = 4                       # scratch registers needed by one plan at most
NSC_T = 8                     # scratch left when shared tiles are in the table
INF = 10 ** 9
BIG = 10 ** 6
BAL_LASTMILE = False           # exp_lns7: also try the rounded-UP prefix (a+1)
# exp_lns7 ------------------------------------------------------------------ #
# The prefix plan is `t = a*2^16 +- low` with `a = t>>16`.  `anchor_best`
# already generates it (it is the muladd branch with q == 2^16), so the only
# reason the pool almost never holds such an anchor (diag7: 6 % of targets) is
# that the *model* prices the q == 2^16 operand at dc(2^16) = 2 even though the
# persistent power table always holds 2^16 (every target >= 2^16 needs it) ->
# prefix plans look 2 instructions more expensive than they are, both in the
# pool-selection greedy (M / pathmin) and in the plan ranking.
PREF_Q0 = False                # model: q == 2^16 is a free table operand
PREF_Q0S = False               # ... and every scaler (2^32, 2^48, 2^64)
PREF_W = 3                     # make_candidates weight of the prefix value
PREF_FORCE = False             # selection: force prefix anchors into the pool
COV_P = False                  # model: price small operands with the live cover
# exp_lns8: cross-target operand sharing pool -------------------------------- #
# After the node phase the emitter knows every target's top-ranked plan.  A
# constant operand that several *remaining* targets need is built ONCE, pinned in
# a scratch register (survives `reset()`), put into `persist` so later targets
# hit it for 0 instructions, and re-entered into the cover.  diag8 says the
# duplicate mass is ~0.5 % of the program, so these default to off.
SHARE_K = 0                    # max pinned operands (0 = feature off)
SHARE_F = 3                    # min number of targets that must want it
SHARE_G = 2                    # min predicted saving (count-1)*cost
# exp_lns9: resident-aware plan pricing -------------------------------------- #
# `anchor_best` prices an operand `q = t//a` / `r = t%a` with `tlc`, i.e. as if
# it had to be built from the power table.  But at emit time a whole set of
# values already sits in registers (starts, anchor pool, persistent powers,
# shared tiles, pinned operands, and -- with LIVE_K -- targets produced one
# instruction ago).  Pricing those at 0 turns the "pair plan"
# (t = a op b, both resident) and the "anchor-as-base" plan (t built from a
# value another target already produced) into *first class* candidates instead
# of candidates the model thinks cost 8-20.  The measurement in `try_plans`
# still decides, so a wrong price can only cost time.
FREE_P = False                 # price already-resident operands at 0
LIVE_K = 0                     # keep the last K produced targets live
FREE_TRY = 3                   # free-aware extra candidates kept per target
DROP_T = 0                     # chain pass also tried with T fewer anchors (0=off)
EDISC = 100                    # exp_lns11: per-cent weight on an anchor BUILD price
                               # in the LNS selection objective only (100 = lns9)
NODE_TRY = 0                   # exp_lns11: 1 = measure edge-plan vs digits() for
                               # every anchor build and keep the shorter (0 = lns9)
# exp_lns13 ----------------------------------------------------------------- #
# diag13 (issue #6, step 1) measured an optimistic upper bound of 1.82 % of
# the whole program for building large constants by multiplicative
# decomposition instead of digits(): cand2 (q*2^16 +- r with a cheaper q)
# contributed 31 of the 38 saveable instructions on the 10-puzzle sample,
# cand1 (a*b +- r over resident values) 7, cross-target reuse 0.  DECOMP_TRY
# races those decompositions against the digits() build inside Emit.digits,
# measured on snapshots like DIG_TRY / try_plans do.
DECOMP_TRY = 0                 # 1 = race cand1/cand2 vs digits() (0 = lns11)
DECOMP_N1 = 3                  # max cand1 recipes trialled per build
DECOMP_N2 = 2                  # max cand2 recipes trialled per build
DECOMP_MIN_DC = 5              # only builds with model dc >= this are raced
DECOMP_MARGIN = 0              # a recipe must beat the digits build by more
                               # than this many instructions to be taken
DECOMP_TGT_ONLY = 0            # 1 = race only in the target phase; node-phase
                               # anchor builds keep the base digits() so the
                               # anchor register layout is never perturbed
DECOMP_STATS = {"races": 0, "wins": 0, "saved": 0}   # diagnostics only


def set_flags(**kw):
    """set module knobs by name (used by eval7 / ab7)."""
    g = globals()
    for k, v in kw.items():
        if k not in g:
            raise KeyError(k)
        g[k] = v
    return {k: g[k] for k in kw}


# exp_lns6: the target phase picks the plan with the shortest *measured*
# emission instead of the first one that fits in model-cost order.  PLAN_TRY is
# how many candidates are actually emitted (0 = old first-fit), MARGIN is the
# model-cost slack used to stop early (model cost is an upper bound of the real
# length, so a candidate whose model cost is far above the best measured length
# cannot win).
PLAN_TRY = 12
PLAN_MARGIN = 3
NALT = 12                     # candidates generated per target
DIG_TRY = 0                   # digit decompositions actually emitted
CHUNKS = True                  # free persistent values as 0-cost cover items
PAIR_CAND = [(i, j) for i in range(16) for j in range(i + 1, 16)]
try:
    import numpy as np
except Exception:             # pragma: no cover
    np = None


# --------------------------------------------------------------------------- #
# cost model
# --------------------------------------------------------------------------- #
class Model:
    def __init__(self, starts, limit, nmax=150):
        self.starts = [int(s) for s in starts]
        self.S = set(self.starts)
        self.limit = int(limit)
        self.nmax = nmax
        self._dc = {}
        self._plan = {}
        self._dvar = {}
        self._table()

    def _table(self):
        S, lim = self.S, self.limit
        self.top = min(15, max(0, lim.bit_length() - 1))
        self.powcost = {0: 0 if 1 in S else 1}
        self.direct = set(s for s in self.starts if s > 0)
        for k in range(1, self.top + 1):
            v = 1 << k
            self.powcost[k] = 0 if v in S else 1
            if v in S:
                self.direct.add(v)
        self.scalers = {}
        j = 1
        while 16 * j <= 64 and (1 << (16 * j)) <= lim:
            k = 16 * j
            self.powcost[k] = 0 if (1 << k) in S else 1
            self.scalers[k] = 1 << k
            if (1 << k) in S:
                self.direct.add(1 << k)
            j += 1
        self.table_cost = sum(self.powcost.values())
        self.table_size = self.top + 1 + len(self.scalers)

    # ---- small values -----------------------------------------------------
    def scost(self, v):
        """instructions to put small v (< 2^16) into a register."""
        if v in self.direct:
            return 0
        bits = [b for b in range(16) if (v >> b) & 1]
        if not bits:
            return INF
        for b in bits:
            if b not in self.powcost:
                return INF
        return len(bits) - 1

    def tl(self, x):
        """cost to have |x| available as an operand of a plan."""
        x = abs(int(x))
        if x == 0:
            return 0
        if x in self.direct:
            return 0
        if x < (1 << 16):
            return self.scost(x)
        return self.dc(x)

    # ---- balanced base-2^16 digit decomposition ---------------------------
    # ---- balanced base-2^16 digit decomposition ---------------------------
    def dvar(self, v):
        """all feasible base-2^16 carry patterns for v, cheapest model cost first.

        Every digit of the Horner chain can be written either as `e` or as
        `e - 2^16` with a carry into the next position, so a k-digit value has
        2^(k-1) decompositions with very different digit *bit patterns* -- and
        the tile / free-chunk cover prices bit patterns very differently, which
        the model cannot see.  The emitter therefore keeps every feasible
        variant (model-cost ordered) and picks the shortest measured emission.
        """
        c = self._dvar.get(v)
        if c is not None:
            return c
        res = []
        digits = []
        x = v
        while x:
            digits.append(x & 0xFFFF)
            x >>= 16
        n = len(digits)
        if v <= 0 or v > self.limit or n == 0 or n > 5:
            self._dvar[v] = res
            return res
        for combo in range(1 << max(0, n - 1)):
            cs = [0] * n
            for i in range(1, n):
                cs[i] = (combo >> (i - 1)) & 1
            es = [0] * n
            ok = True
            for i in range(n):
                cn = 1 if (i + 1 < n and ((combo >> i) & 1)) else 0
                es[i] = digits[i] + cs[i] - ((1 << 16) if cn else 0)
            if es[n - 1] <= 0:                    # must stay a positive value
                continue
            steps = [(n - 1 - i, 1 if es[i] >= 0 else -1, abs(es[i]))
                     for i in range(n - 1, -1, -1)]
            if not self._feasible(v, steps):
                continue
            cost = 0
            for i in range(n - 1, -1, -1):
                e = abs(es[i])
                notlast = 1 if i > 0 else 0
                if e == 0:
                    cost += notlast
                else:
                    ce = self.scost(e)
                    if ce >= INF:
                        ok = False
                        break
                    cost += ce + 1 + notlast
            if not ok:
                continue
            res.append((cost, steps))
        res.sort(key=lambda cs: cs[0])
        out = [st for (_c, st) in res]
        self._dvar[v] = out
        return out

    def dc(self, v):
        c = self._dc.get(v)
        if c is None:
            c = self.dc_plan(v)[0]
            self._dc[v] = c
        return c

    def dc_plan(self, v):
        """(cost, steps); steps = [(pos, sign, e)] top-down, pos -1 = direct.

        The balanced (carry) decomposition can be *unrepresentable*: a negative
        low digit makes the Horner intermediate P*2^16 larger than the final
        value, and if v is within 2^16 of `limit` that intermediate overflows.
        We therefore validate the chosen path and fall back to the plain
        (all-carry-0) decomposition, which is always feasible (every
        intermediate is a prefix of v).
        """
        p = self._plan.get(v)
        if p is not None:
            return p
        self._plan[v] = (INF, None)
        if v <= 0 or v > self.limit:
            return (INF, None)
        if v in self.direct:
            p = (0, [(-1, 1, v)])
            self._plan[v] = p
            return p
        if v < (1 << 16):
            c = self.scost(v)
            p = (c, [(0, 1, v)]) if c < INF else (INF, None)
            self._plan[v] = p
            return p
        res = self._digits_dp(v, True)
        if res[0] >= INF or not self._feasible(v, res[1]):
            res2 = self._digits_dp(v, False)
            if res2[0] < INF and self._feasible(v, res2[1]):
                res = (res2[0], res2[1])
            elif res[0] >= INF:
                res = (INF, None)
            else:
                res = (INF, None)      # neither path representable
        self._plan[v] = res
        return res

    def _feasible(self, v, steps):
        """simulate the Horner intermediates and require all of them <= limit."""
        acc = None
        for pos, sign, e in steps:
            if pos == 0:
                acc = e
            else:
                temp = acc << 16
                if temp > self.limit:
                    return False
                acc = temp + sign * e
        return acc == v

    def _digits_dp(self, v, carry_ok):
        digits = []
        x = v
        while x:
            digits.append(x & 0xFFFF)      # digits[0] = least significant
            x >>= 16
        n = len(digits)
        # DP over the carry into each position (carry flows upwards)
        cur = [(0, None), (INF, None)]
        choice = [None] * n
        for i in range(n):
            nxt = [(INF, None), (INF, None)]
            for ci in (0, 1):
                ccost = cur[ci][0]
                if ccost >= INF:
                    continue
                for cn in (0, 1):
                    if not carry_ok and cn == 1:
                        continue
                    if i == n - 1 and cn == 1:
                        continue                  # no carry past the top digit
                    e = digits[i] + ci - ((1 << 16) if cn else 0)
                    if e == 0 and i == n - 1:
                        continue
                    if e == 0:
                        c = ccost + 1             # only the *W step
                    else:
                        ce = self.scost(abs(e))
                        if ce >= INF:
                            continue
                        c = ccost + ce + 1 + (1 if i < n - 1 else 0)
                    if c < nxt[cn][0]:
                        nxt[cn] = (c, (ci, e))
            choice[i] = nxt
            cur = nxt
        if cur[0][1] is None:
            return (INF, None)
        steps = []
        cn = 0
        for i in range(n - 1, -1, -1):
            ci, e = choice[i][cn][1]
            steps.append((n - 1 - i, 1 if e >= 0 else -1, abs(e)))
            cn = ci
        return (cur[0][0], steps)

    # ---- last-mile plan from one anchor -----------------------------------
    def anchor_best(self, t, a, cov=None, free=None):
        """(cost, plan) building t using anchor value a.

        exp_lns7 `COV_P`: when the live cover (`Emit._cover`: shared tiles plus
        free persistent bit-subset values) is passed in, small operands are
        priced with the same greedy decomposition `Emit.term` uses instead of
        `popcount-1`, so the plan ranking sees the cost the emitter will pay.

        exp_lns9 `free`: a set of values that already hold a register (persist /
        live).  An operand in it costs **0** instructions, which is what makes
        `t = a*q +- r` with a resident `q` and `t = a +- d` with a resident `d`
        rank as the 1-2 instruction plans they really are.
        """
        if a == t:
            return (0, ("node",))
        if a < 2 or a > self.limit or t <= 0 or t > self.limit:
            return (INF, None)
        if not (COV_P and cov):
            cov = None
        tlc = self.tcov

        def tlc2(x):
            x = abs(int(x))
            if free and x in free:
                return 0
            return tlc(x, cov)

        best = (INF, None)
        if t > a:
            d = t - a
            c = tlc2(d)
            if c < INF:
                best = (c + 1, ("add", a, d))
        else:
            d = a - t
            if d > 0:
                c = tlc2(d)
                if c < INF:
                    best = (c + 1, ("sub", a, d))
        if t % a == 0:
            q = t // a
            if q > 1 and a * q <= self.limit:
                if q in self.direct:
                    c = 1
                elif PREF_Q0 and (q == (1 << 16) or (PREF_Q0S and q in self.scalers)):
                    c = 1                     # 2^16 is a persistent table value
                else:
                    cq = tlc2(q)
                    c = cq + 1 if cq < INF else INF
                if c < best[0]:
                    best = (c, ("mulq", a, q))
        if a % t == 0:
            q = a // t
            if q > 1:
                cq = tlc2(q)
                if cq < INF and cq + 1 < best[0]:
                    best = (cq + 1, ("div", a, q))
        if a < t:
            q0 = t // a
            for q in (q0 - 1, q0, q0 + 1):
                if q < 1 or q > self.limit:
                    continue
                if a * q > self.limit:
                    continue
                r = t - a * q
                if r == 0:
                    continue
                cq = tlc2(q)
                if cq >= INF:
                    continue
                if PREF_Q0 and (q == (1 << 16) or (PREF_Q0S and q in self.scalers)):
                    cq = 0                        # 2^16 is a persistent table value
                cr = tlc2(abs(r))
                if cr >= INF:
                    continue
                c = cq + cr + 2
                if c < best[0]:
                    best = (c, ("muladd", a, q, r))
        return best

    def tcov(self, x, cov):
        """cost of small |x| with the live cover (mirrors `Emit.term`)."""
        x = abs(int(x))
        if x == 0 or x in self.direct:
            return 0
        if x >= (1 << 16):
            return self.tl(x)
        c = self.scost(x)
        if c <= 0 or not cov:
            return c
        free = x
        items = 0
        for mk in cov:
            if mk and (free & mk) == mk:
                free ^= mk
                items += 1
                if not free:
                    break
        if items == 0:
            return c
        return items + (self.scost(free) if free else -1)


# --------------------------------------------------------------------------- #
# shared sub-sums ("tiles"): 1 instruction each, reused by every operand whose
# bit set contains them.  exp_lns3 only had 2-bit tiles (pairs); here a tile may
# cover 2..4 bits as long as it can be built with ONE add from items that are
# already there (pairs from powers, triples from a pair + a power, quads from
# two pairs).  Register cost is 1 per tile, so the greedy order is: prefer the
# tile that the most operand builds contain.
# --------------------------------------------------------------------------- #
def popcount(x):
    return bin(x).count("1")


def bits_of(mask):
    out = []
    while mask:
        low = mask & (-mask)
        out.append(low.bit_length() - 1)
        mask ^= low
    return out


def tile_value(mask):
    v = 0
    while mask:
        low = mask & (-mask)
        v += low
        mask ^= low
    return v


def one_add_split(mask, avail):
    """(m1, m2) disjoint masks in `avail` with m1|m2 == mask; widest m1 first."""
    if popcount(mask) < 2:
        return None
    best = None
    sub = (mask - 1) & mask
    while sub:
        other = mask ^ sub
        if other and sub in avail and other in avail:
            key = (popcount(sub), sub)
            if best is None or key > best[0]:
                best = (key, sub, other)
        sub = (sub - 1) & mask
    if best is None:
        return None
    return (best[1], best[2])


def tile_order(masks, limit, max_tiles, min_freq=2, sizes=(2, 3, 4)):
    """Ordered list of tiles to build (bit masks), most valuable first.

    `masks` are the bit masks of the operands that actually had to be built in
    the no-tile pass.  A tile is worth 1 instruction per operand containing it
    and costs 1 instruction (and 1 register), so we want the most frequent ones
    that are 1-add buildable in order."""
    if not masks:
        return []
    cnt = {}
    for mk in masks:
        cnt[mk] = cnt.get(mk, 0) + 1
    freq = {}
    for mk, w in cnt.items():
        bs = bits_of(mk)
        np_ = len(bs)
        big = np_ > 9
        if 2 in sizes:
            for a in range(np_):
                for b in range(a + 1, np_):
                    m = (1 << bs[a]) | (1 << bs[b])
                    if m <= limit:
                        freq[m] = freq.get(m, 0) + w
        if 3 in sizes and not big:
            for a in range(np_):
                for b in range(a + 1, np_):
                    for c in range(b + 1, np_):
                        m = (1 << bs[a]) | (1 << bs[b]) | (1 << bs[c])
                        if m <= limit:
                            freq[m] = freq.get(m, 0) + w
        if 4 in sizes and not big:
            for a in range(np_):
                for b in range(a + 1, np_):
                    for c in range(b + 1, np_):
                        m3 = (1 << bs[a]) | (1 << bs[b]) | (1 << bs[c])
                        for d in range(c + 1, np_):
                            m = m3 | (1 << bs[d])
                            if m <= limit:
                                freq[m] = freq.get(m, 0) + w
    cand = [(f, m) for m, f in freq.items() if f >= min_freq]
    cand.sort(key=lambda fm: (-fm[0], fm[1]))
    cand = cand[:400]
    avail = set(1 << b for b in range(16))
    order = []
    # a few sweeps: a tile deferred now may be buildable after its parts land
    for _ in range(4):
        if len(order) >= max_tiles:
            break
        progressed = False
        for (f, m) in cand:
            if len(order) >= max_tiles:
                break
            if m in avail:
                continue
            sp = one_add_split(m, avail)
            if sp is None:
                continue
            avail.add(m)
            order.append(m)
            progressed = True
        if not progressed:
            break
    return order


def plan_tiles(tiles, allbits, limit):
    """(mask, part1, part2) build schedule for the tiles, in the given order.

    A part is either a bit power or an earlier tile in the schedule.  This is
    the *joint* closure: a bit power that a tile needs is assumed available
    (persistent or temp), so the schedule does not depend on register decisions
    -- which is what makes the register accounting below self-consistent.
    """
    av = set(1 << b for b in allbits)
    sched = []
    for mask in tiles:
        if mask in av:
            continue
        if tile_value(mask) > limit:
            continue
        sp = one_add_split(mask, av)
        if sp is None:
            continue
        sched.append((mask, sp[0], sp[1]))
        av.add(mask)
    return sched


def joint_keep(census, sched, allbits, scalers):
    """bits that must stay in the persistent power table.

    A bit power must be persistent only if some operand build is not fully
    covered by the tiles that will actually be built (the `sched`), or if it is
    a scaler (2^16/2^32, used by the digit plans).  Everything else exists only
    to construct tiles and can live in a temp register.
    """
    tsel = sorted((m for (m, _p, _q) in sched), key=lambda m: -popcount(m))
    keep = set(k for k in scalers)
    for mask in census:
        free = mask
        for t in tsel:
            if (free & t) == t:
                free ^= t
                if not free:
                    break
        while free:
            low = free & (-free)
            keep.add(low.bit_length() - 1)
            free ^= low
    return keep & set(allbits)


# --------------------------------------------------------------------------- #
# emitter
# --------------------------------------------------------------------------- #
class Emit:
    """Register-aware emitter with a **lazy** bit-power table.

    Two-pass scheme: `need is None` builds the full table (as v14 did) and
    records every bit power / scaler actually touched; the second pass
    (`need = <that set>`) builds only those, choosing the cheapest build
    (doubling chain / one multiply of two already-built powers).  Small-limit
    puzzles therefore no longer pay for the 16-deep power chain they never use.

    exp_lns5 adds the **joint tile+power closure** (`keep_bits`): only the bit
    powers that a *surviving operand* actually needs stay persistent; a power
    that is needed solely to construct a shared tile is built into a short-lived
    **temp** register above the table, used, and released.  This shrinks the
    persistent power table (registers) without adding instructions, which is
    what lets the tile layer grow past ~16-28 tiles.
    """
    def __init__(self, m, nnode, need=None, tiles=(), full=False,
                 keep_bits=None, tcache=6, census=()):
        self.m = m
        self.prog = []
        self.persist = {}
        self.sfree = []
        self.owned = set()
        self.nxt = 0
        self.ok = True
        self.need = need
        self.full = full              # force the full (v14) table even in pass 2
        self.used_bits = set()
        self.opmasks = []             # bit masks of operands that had to be built
        self.census = tuple(census)   # pass-1 operand masks (for keep_bits)
        self.nodevals = set()
        self.phase = "table"          # diagnostics only
        self.tiles = tuple(tiles)     # ORDERRED shared sub-sums (int bit masks)
        self.blist = []               # [(mask, reg)] built tiles, cover order
        self.ninstr = {"table": 0, "node": 0, "tgt": 0}
        # ---- joint tile+power closure state -------------------------------
        self.keep_bits = keep_bits    # None = classic powers-first table
        self.tcache = int(tcache)
        self.tbit = {}                # bit -> temp reg (table build only)
        self.taddr = {}               # bit -> temp reg address (live only)
        self.tfree = []               # free addresses inside the temp block
        self.tblk = 0                 # temp block size (0 = classic table)
        self._built = {}              # tile mask -> reg (joint build)
        self.ntmp = 0                 # temp regs ever allocated (top-down)
        self.tlo = N_REGS             # lowest temp reg address used
        self.ntemp_max = 0            # peak simultaneous temps
        self.npersist_pow = 0
        self.pinned = set()           # exp_lns8: regs that survive reset()
        self.live = {}                # exp_lns9: value -> reg, alive but not permanent
        self.share_n = 0              # exp_lns8: operands pinned
        self.share_save = 0           # exp_lns8: predicted saving of the pins
        self.build_table()
        self.pbase = self.nxt
        self.nxt += nnode
        if self.nxt + 1 > N_REGS:
            self.ok = False
        self.sbase = self.nxt
        self.sfree = [self.sbase + i for i in range(N_REGS - self.sbase)][::-1]
        self.nnode = nnode
        self.ni = 0

    def note(self, e):
        """record the bit powers / operand masks a small constant needs."""
        if self.need is not None or e <= 0 or e >= (1 << 16):
            return
        if e in self.m.S or e in self.nodevals:
            return
        b = e
        while b:
            low = b & (-b)
            self.used_bits.add(low.bit_length() - 1)
            b ^= low

    def note_pow(self, k):
        if self.need is None:
            self.used_bits.add(k)

    def emit(self, ins):
        self.prog.append(ins)
        self.ninstr[self.phase] = self.ninstr.get(self.phase, 0) + 1

    def alloc(self):
        if not self.sfree:
            self.ok = False
            return None
        r = self.sfree.pop()
        self.owned.add(r)
        return r

    def release(self, r):
        if r is not None and r >= self.sbase:
            self.sfree.append(r)
            self.owned.discard(r)

    def reset(self):
        for r in list(self.owned):
            if r in self.pinned:          # exp_lns8: shared operands persist
                continue
            self.sfree.append(r)
            self.owned.discard(r)

    def node_reg(self):
        r = self.pbase + self.ni
        self.ni += 1
        return r

    def snapshot(self):
        return (len(self.prog), self.ni, list(self.sfree), set(self.owned))

    def rollback(self, snap):
        n, ni, sfree, owned = snap
        del self.prog[n:]
        self.ni = ni
        self.sfree = sfree
        self.owned = owned

    # ---- table ------------------------------------------------------------
    def _reg(self):
        r = self.nxt
        self.nxt += 1
        if r >= N_REGS or r >= self.tlo:
            self.ok = False
        return r

    def _treg(self, b):
        """temp register for bit power b from the reserved top block.

        The block lives above the persistent table; after the table is built the
        whole area is scratch, so nothing is lost -- the block only caps how far
        the *persistent* table may grow."""
        if self.tfree:
            r = self.tfree.pop()
            self.taddr[b] = r
            return r
        self.ok = False
        return None

    def build_table(self):
        m, S = self.m, self.m.S
        for i, s in enumerate(m.starts):
            self.persist[s] = i
        self.nxt = len(m.starts)
        if 1 in S:
            one = self.persist[1]
        else:
            if not m.starts:
                self.ok = False
                return
            one = self.nxt
            self.nxt += 1
            self.emit(["/", 0, 0, one])
            self.persist[1] = one
        self.one = one
        self.treg = {0: one}
        if self.keep_bits is not None and self.need is not None:
            self._build_joint(self.need, self.tiles)
        else:
            if self.need is None or self.full:
                self._build_full()
            else:
                self._build_needed(self.need)
            self._build_tiles()
        self.tabn = self.nxt - len(m.starts)
        self._cover = list(self.blist)

    def _build_tiles(self):
        """shared sub-sums (`tiles`): every tile is ONE add of two items that are
        already built (bit powers or earlier tiles), so tile -> mask is 1
        instruction no matter how many bits it covers."""
        lim = self.m.limit
        if not self.tiles:
            return
        avail = {}
        for b, r in self.treg.items():
            if b >= 1:
                avail[1 << b] = r
        for mask in self.tiles:
            if mask in avail:
                continue
            v = tile_value(mask)
            if v > lim:
                continue
            sp = one_add_split(mask, avail)
            if sp is None:
                continue
            r = self._reg()
            if not self.ok:
                return
            self.emit(["+", avail[sp[0]], avail[sp[1]], r])
            avail[mask] = r
            self.blist.append((mask, r))
        self.blist.sort(key=lambda mr: -popcount(mr[0]))

    # ---- joint tile + power closure --------------------------------------
    def _free_temp(self, b):
        r = self.tbit.pop(b, None)
        self.taddr.pop(b, None)
        if r is not None:
            self.tfree.append(r)
        self._reset_tlo()

    def _reset_tlo(self):
        self.tlo = N_REGS - self.tblk

    def _plan_tiles(self, tiles, allbits):
        """split schedule [(mask, part1, part2)] over powers-as-masks + tiles."""
        return plan_tiles(tiles, allbits, self.m.limit)

    def _ensure_pow(self, k, persist):
        """register holding 2^k; predecessor links may live in temp regs."""
        if k in self.treg:
            return self.treg[k]
        if k <= 0:
            return self.one
        if k in self.m.scalers:                     # 2^16 / 2^32 as a product
            for a in sorted(self.treg):
                b = k - a
                if a >= 1 and b >= 1 and b in self.treg:
                    r = self._reg() if persist else self._treg(k)
                    if r is None or not self.ok:
                        return None
                    self.emit(["*", self.treg[a], self.treg[b], r])
                    if persist:
                        self.treg[k] = r
                        self.persist[1 << k] = r
                    else:
                        self.tbit[k], self.taddr[k] = r, r
                    return r
        prev = self._ensure_pow(k - 1, False)
        if prev is None:
            return None
        r = self._reg() if persist else self._treg(k)
        if r is None or not self.ok:
            return None
        self.emit(["+", prev, prev, r])
        if persist:
            self.treg[k] = r
            self.persist[1 << k] = r
        else:
            self.tbit[k], self.taddr[k] = r, r
        return r

    def _evict(self, i, uses, protect=None):
        """release temps: no further use first, then Belady (furthest next)."""
        for b in list(self.tbit):
            if b == protect:
                continue
            if not [x for x in uses.get(b, ()) if x > i]:
                self._free_temp(b)
        cap = self.tcache + (1 if protect is not None else 0)
        while len(self.tbit) > cap:
            cand = []
            for b in self.tbit:
                if b == protect:
                    continue
                nx = min([x for x in uses.get(b, ()) if x > i], default=10 ** 9)
                cand.append((-nx, b))
            if not cand:
                break
            cand.sort()
            self._free_temp(cand[-1][1])

    def _ensure_temp_bit(self, b, i, uses, protect=None):
        if b in self.treg:
            return self.treg[b]
        if b in self.tbit:
            return self.tbit[b]
        if b <= 0:
            return self.one
        prev = self._ensure_temp_bit(b - 1, i, uses, protect)
        if prev is None:
            return None
        self._evict(i, uses, protect=prev)
        r = self._treg(b)
        if r is None or not self.ok:
            return None
        self.emit(["+", prev, prev, r])
        self.tbit[b], self.taddr[b] = r, r
        return r

    def _part_reg(self, part, i, uses):
        if popcount(part) == 1:
            return self._ensure_temp_bit(bits_of(part)[0], i, uses)
        return self._built.get(part)

    def _build_joint(self, need, tiles):
        allbits = sorted(k for k in need if k >= 1)
        keep = sorted(k for k in allbits if k in self.keep_bits)
        self.tblk = max(4, self.tcache + 2)
        self.tfree = [N_REGS - 1 - i for i in range(self.tblk)]
        self._reset_tlo()
        sched = self._plan_tiles(tiles, allbits)
        uses = {}
        for i, (mask, p1, p2) in enumerate(sched):
            for p in (p1, p2):
                if popcount(p) == 1:
                    uses.setdefault(bits_of(p)[0], []).append(i)
        for k in keep:                              # persistent powers
            if self._ensure_pow(k, True) is None:
                return
        self.npersist_pow = len([k for k in self.treg if k >= 1])
        for b in list(self.tbit):                   # temps no tile needs
            if b not in uses:
                self._free_temp(b)
        self._built = {}
        for i, (mask, p1, p2) in enumerate(sched):
            r1 = self._part_reg(p1, i, uses)
            r2 = self._part_reg(p2, i, uses) if r1 is not None else None
            if r1 is None or r2 is None:
                break
            r = self._reg()
            if r is None or not self.ok:
                return
            self.emit(["+", r1, r2, r])
            self._built[mask] = r
            self.blist.append((mask, r))
            self._evict(i + 1, uses)
        self.tbit.clear()
        self.taddr.clear()
        self.blist.sort(key=lambda mr: -popcount(mr[0]))


    def _build_full(self):
        m = self.m
        regs = self.treg
        for k in range(1, m.top + 1):
            v = 1 << k
            if v in self.persist:
                regs[k] = self.persist[v]
                continue
            r = self._reg()
            if not self.ok:
                return
            self.emit(["+", regs[k - 1], regs[k - 1], r])
            regs[k] = r
            self.persist[v] = r
        for k in sorted(m.scalers):
            v = 1 << k
            if v in self.persist:
                regs[k] = self.persist[v]
                continue
            cand = None
            for a in sorted(regs):
                b = k - a
                if b in regs and b > 0:
                    cand = (regs[a], regs[b])
                    break
            if cand is None:
                self.ok = False
                return
            r = self._reg()
            if not self.ok:
                return
            self.emit(["*", cand[0], cand[1], r])
            regs[k] = r
            self.persist[v] = r

    def _build_needed(self, need):
        """build only the demanded powers, cheapest chain (this is the saving)."""
        regs = self.treg
        for k in sorted(k for k in need if k >= 1):
            v = 1 << k
            if v in self.persist:
                regs[k] = self.persist[v]
                continue
            split = None
            for a in sorted(regs):
                b = k - a
                if a >= 1 and b >= 1 and b in regs:
                    split = (a, b)
                    break
            if split is not None:
                r = self._reg()
                if not self.ok:
                    return
                self.emit(["*", regs[split[0]], regs[split[1]], r])
                regs[k] = r
                self.persist[v] = r
            else:
                pmax = max([a for a in regs if a < k], default=0)
                for kk in range(pmax + 1, k + 1):
                    r = self._reg()
                    if not self.ok:
                        return
                    self.emit(["+", regs[kk - 1], regs[kk - 1], r])
                    regs[kk] = r
                    self.persist[1 << kk] = r

    def refresh_cover(self):
        """cover items: tiles plus persistent small values whose VALUE is a bit
        subset of an operand (0 instructions and 0 registers to reuse them)."""
        if not CHUNKS:
            self._cover = list(self.blist)
            return
        extra = []
        for v, r in self.persist.items():
            if 2 <= v < (1 << 16) and popcount(v) >= 2:
                extra.append((v, r))
        if not extra:
            self._cover = list(self.blist)
            return
        merged = list(self.blist) + extra
        merged.sort(key=lambda mr: -popcount(mr[0]))
        self._cover = merged

    # ---- operands ---------------------------------------------------------
    def term(self, e, dst=None):
        """register (table or scratch) holding small e>0; may be unowned."""
        r = self.live.get(e)
        if r is not None:
            return r
        r = self.persist.get(e)
        if r is not None:
            self.note(e)
            return r
        bits = [b for b in range(16) if (e >> b) & 1]
        if not bits or any(b not in self.treg for b in bits):
            self.note(e)
            return None
        self.note(e)
        mask = 0
        for b in bits:
            mask |= 1 << b
        if self.need is None and e > 1 and len(bits) > 1:
            # record the operand so pass 1 can pick the shared tiles
            self.opmasks.append(mask)
        # items: [register] -- widest shared item first (largest bit coverage).
        # `_cover` holds tiles plus free persistent values (anchor values that
        # happen to be bit subsets: 0 instructions and 0 registers to use).
        items = []
        cov = self._cover
        if cov:
            free = mask
            for (mk, rg) in cov:
                if (free & mk) == mk:
                    items.append(rg)
                    free ^= mk
                    if not free:
                        break
            if free:
                for b in bits:
                    if (free >> b) & 1:
                        items.append(self.treg[b])
        else:
            items = [self.treg[b] for b in bits]
        if len(items) == 1:
            r = items[0]
            if dst is not None and r != dst:
                self.emit(["*", r, self.one, dst])
                return dst
            return r
        if dst is not None:
            r = dst
        else:
            r = self.alloc()
            if r is None:
                return None
            self.owned.add(r)
        self.emit(["+", items[0], items[1], r])
        for it in items[2:]:
            self.emit(["+", r, it, r])
        return r

    def operand(self, x):
        r = self.live.get(x)
        if r is not None:
            return r
        r = self.persist.get(x)
        if r is not None:
            self.note(x)
            return r
        if x < (1 << 16):
            return self.term(x)
        return self.digits(x)

    def _digits_orig(self, v, dst=None):
        """build v from F; returns its register (may be a table register).

        exp_lns6: instead of the single model-optimal digit decomposition, run
        every feasible carry pattern and keep the shortest *measured* emission
        (the cover makes digit variants cost very different amounts).  Pass 1
        (`need is None`) stays single-variant so the operand census the tiles
        are derived from is unchanged.
        """
        r = self.live.get(v)
        if r is not None:
            return r
        r = self.persist.get(v)
        if r is not None:
            return r
        steps = self.m.dc_plan(v)[1]
        if steps is None:
            return None
        if not DIG_TRY or self.need is None:
            return self._digits_steps(steps, dst)
        variants = self.m.dvar(v)
        if len(variants) < 2:
            return self._digits_steps(steps, dst)
        snap = self.snapshot()
        best = None
        for st in variants[:DIG_TRY]:
            r = self._digits_steps(st, dst)
            if r is not None:
                ln = len(self.prog) - snap[0]
                if best is None or ln < best[0]:
                    best = (ln, st)
            # rollback restores sfree/owned exactly; do NOT reset() here -- the
            # caller (plan / operand) may still hold scratch registers.
            self.rollback(snap)
        if best is None:
            return None
        return self._digits_steps(best[1], dst)

    def _digits_steps(self, steps, dst=None):
        if any(st[0] >= 1 for st in steps):
            self.note_pow(16)
        acc = None
        for idx, (pos, sign, e) in enumerate(steps):
            islast = idx == len(steps) - 1
            if pos == -2:                                 # final carry: + 2^16
                t16 = self.treg.get(16)
                if t16 is None or acc is None:
                    return None
                out = dst if (islast and dst is not None) else self.alloc()
                if out is None:
                    return None
                self.emit(["+", acc, t16, out])
                acc = out
                continue
            if pos < 0:                                   # direct value
                r = self.persist.get(e)
                if r is None:
                    return None
                if islast and dst is not None and r != dst:
                    self.emit(["*", r, self.one, dst])
                    return dst
                return r
            if pos == 0:
                tr = self.term(e, dst if islast else None)
                if tr is None:
                    return None
                if islast:
                    if dst is None or tr == dst:
                        return tr
                    self.emit(["*", tr, self.one, dst])
                    return dst
                acc = tr
                continue
            t16 = self.treg.get(16)
            if t16 is None or acc is None:
                return None
            if pos < 0 or e == (1 << 16):                 # final carry: acc + 2^16
                out = dst if (islast and dst is not None) else self.alloc()
                if out is None:
                    return None
                self.emit(["+", acc, t16, out])
                acc = out
                continue
            # in-place: the shift does not need a fresh register (dst aliasing is
            # legal) as long as the accumulator is a register we own -- a table /
            # tile / start register must never be overwritten.
            if islast and dst is not None:
                out = dst
            elif acc >= self.pbase:
                out = acc
            else:
                out = self.alloc()
                if out is None:
                    return None
            self.emit(["*", acc, t16, out])
            acc = out
            if e:
                tr = self.term(e)
                if tr is None:
                    return None
                tgt = acc if acc >= self.pbase else self.alloc()
                if tgt is None:
                    return None
                self.emit([("+" if sign > 0 else "-"), acc, tr, tgt])
                acc = tgt
        return acc

    # ---- exp_lns13: measured multiplicative decompositions ------------------
    def digits(self, v, dst=None):
        """exp_lns13 wrapper around the original digits() (kept verbatim as
        _digits_orig).  With DECOMP_TRY on -- and outside the pass-1 census,
        exactly like DIG_TRY -- the plain digits build races a few
        multiplicative decompositions of v (cand1 / cand2, see
        _decomp_recipes), each emitted on a snapshot and measured; only the
        shortest survives.  A wrong price therefore costs time, never
        instructions, and a failed candidate rolls back cleanly, leaving the
        digits build as the fallback.
        """
        if not DECOMP_TRY or self.need is None or v < (1 << 16):
            return self._digits_orig(v, dst)
        if DECOMP_TGT_ONLY and self.phase != "tgt":
            return self._digits_orig(v, dst)
        r = self.live.get(v)
        if r is not None:
            return r
        r = self.persist.get(v)
        if r is not None:
            return r
        if self.m.dc(v) < DECOMP_MIN_DC:
            return self._digits_orig(v, dst)
        pool = self._resident_pool()
        recipes = self._decomp_recipes(v, pool)
        if not recipes:
            return self._digits_orig(v, dst)
        snap = self.snapshot()
        # rollback() does not restore self.ok, and a trial that transiently
        # exhausts the scratch registers would otherwise poison the whole
        # emit pass (Solver checks net.ok after the node/target phases).
        # Trials must leave ok exactly as they found it; only the winning
        # real emission below may change it.
        ok0 = self.ok
        best = None                       # (measured length, recipe or None)
        dlen = None
        r = self._digits_orig(v, dst)
        if r is not None:
            dlen = len(self.prog) - snap[0]
            best = (dlen, None)
        self.rollback(snap)
        self.ok = ok0
        for rec in recipes:
            r = self._emit_recipe(v, rec, dst, pool)
            if r is not None:
                ln = len(self.prog) - snap[0]
                if best is None or ln < best[0] - (DECOMP_MARGIN
                                                  if best[1] is None else 0):
                    best = (ln, rec)
            self.rollback(snap)
            self.ok = ok0
        if best is None:
            return None
        DECOMP_STATS["races"] += 1
        if best[1] is not None:
            DECOMP_STATS["wins"] += 1
            if dlen is not None:
                DECOMP_STATS["saved"] += dlen - best[0]
        if best[1] is None:
            return self._digits_orig(v, dst)
        return self._emit_recipe(v, best[1], dst, pool)

    def _resident_pool(self):
        """value -> register for everything readable at zero build cost:
        persistent values (starts, powers, anchors), live targets, the bit
        power table and the built shared tiles."""
        pool = dict(self.persist)
        for val, reg in self.live.items():
            pool.setdefault(val, reg)
        for b, reg in self.treg.items():
            pool.setdefault(1 << b, reg)
        for (mk, reg) in self.blist:
            pool.setdefault(mk, reg)
        return pool

    def _rcost13(self, r, pool, smalls):
        """optimistic price of having r available (mirrors diag13's rcost:
        resident 0, small values by the live cover, one resident op = 1)."""
        if r == 0 or r in pool:
            return 0
        best = INF
        if r < (1 << 16):
            c = self.m.scost(r)
            if c < INF:
                best = c
            rest = r
            pieces = 0
            for x in smalls:
                if not rest:
                    break
                if x & rest == x:
                    rest ^= x
                    pieces += 1
            if not rest and pieces:
                best = min(best, pieces - 1)
        for a in pool:
            if (r - a) in pool or (a - r) in pool or (r + a) in pool:
                return min(best, 1)
            if a > 1 and r > 0:
                if r % a == 0 and (r // a) in pool:
                    return min(best, 1)
                if a % r == 0 and (a // r) in pool:
                    return min(best, 1)
        return best

    def _cand1_recipes(self, v, pool, vals, deep=True):
        """priced cand1 recipes: v = a*b +- r with a, b resident and r cheap.
        Returns [(price, ("mul", a, b, sign, r))], cheapest first."""
        lim = self.m.limit
        smalls = sorted((x for x in pool if 0 < x < (1 << 16)),
                        reverse=True)
        out = []
        seen = set()

        def offer(price, a, b, sign, r):
            key = (a, b, sign, r)
            if key not in seen:
                seen.add(key)
                out.append((price, ("mul", a, b, sign, r)))

        for a in vals:
            if a < 2 or a > lim:
                continue
            if v % a == 0:
                b = v // a
                if b >= 2 and b in pool:
                    offer(1, a, b, 0, 0)
            lo = (v - (1 << 16)) // a + 1
            hi = (v + (1 << 16) - 1) // a
            i0 = bisect.bisect_left(vals, max(lo, 2))
            i1 = bisect.bisect_right(vals, hi)
            for b in vals[i0:i1]:
                p = a * b
                if p > lim:
                    continue
                rs = v - p
                if rs == 0:
                    continue
                rc = self._rcost13(abs(rs), pool, smalls)
                if rc < INF:
                    offer(2 + rc, a, b, 1 if rs > 0 else -1, abs(rs))
            if deep:
                # large resident remainder: a*b lands exactly on v -+ r0
                for r0 in vals:
                    if r0 < (1 << 16):
                        continue
                    for p in (v - r0, v + r0):
                        if p <= 0 or p > lim or p % a:
                            continue
                        b = p // a
                        if b >= 2 and b in pool:
                            offer(2, a, b, 1 if p < v else -1, r0)
        out.sort(key=lambda pr: pr[0])
        return out[:DECOMP_N1]

    def _qprice13(self, q, pool, vals, smalls):
        """(price, qrec) for building q inside a cand2 recipe: resident,
        small (term/cover), a cand1 recipe of its own, or plain digits."""
        if q in pool:
            return 0, ("res",)
        if q < (1 << 16):
            c = self._rcost13(q, pool, smalls)
            return (c, ("term",)) if c < INF else (INF, None)
        best = (self.m.dc(q), ("digits",))
        for price, rec in self._cand1_recipes(q, pool, vals, deep=False):
            if price < best[0]:
                best = (price, ("cand1", rec))
            break                     # price-sorted: first is the cheapest
        return best

    def _cand2_recipes(self, v, pool, vals):
        """priced cand2 recipes: v = q*2^16 +- r, 0 <= r < 2^16."""
        if (1 << 16) not in pool:
            return []
        lim = self.m.limit
        smalls = sorted((x for x in pool if 0 < x < (1 << 16)),
                        reverse=True)
        out = []
        for q, r, sign in ((v >> 16, v & 0xFFFF, 1),
                           ((v >> 16) + 1, ((v >> 16) + 1) * 65536 - v, -1)):
            if r < 0 or r >= (1 << 16) or q < 2:
                continue
            if sign < 0 and q * 65536 > lim:
                continue
            qp, qrec = self._qprice13(q, pool, vals, smalls)
            if qp >= INF:
                continue
            rc = self._rcost13(r, pool, smalls) if r else 0
            if rc >= INF:
                continue
            price = qp + 1 + (0 if r == 0 else 1 + rc)
            out.append((price, ("shift", q, sign, r, qrec)))
        out.sort(key=lambda pr: pr[0])
        return out[:DECOMP_N2]

    def _decomp_recipes(self, v, pool):
        """all trialled recipes for v whose optimistic price beats the
        digits model cost (the trial measures the truth)."""
        vals = sorted(pool)
        dc = self.m.dc(v)
        recs = []
        for price, rec in self._cand1_recipes(v, pool, vals):
            if price < dc:
                recs.append(rec)
        for price, rec in self._cand2_recipes(v, pool, vals):
            if price < dc:
                recs.append(rec)
        return recs

    def _emit_remainder(self, r, pool):
        """(register, mine) holding r, or (None, False).  `mine` marks a
        scratch register allocated here (safe to release after use)."""
        reg = pool.get(r)
        if reg is not None:
            return reg, False
        if r < (1 << 16):
            reg = self.term(r)
            return (reg, False) if reg is not None else (None, False)
        lim = self.m.limit
        for a, ra in pool.items():
            for b, rb in pool.items():
                if a + b == r:
                    op = "+"
                elif a > b and a - b == r:
                    op = "-"
                elif a * b == r and r <= lim:
                    op = "*"
                elif b and a % b == 0 and a // b == r:
                    op = "/"
                else:
                    continue
                out = self.alloc()
                if out is None:
                    return None, False
                self.emit([op, ra, rb, out])
                return out, True
        return None, False

    def _emit_cand1(self, v, rec, dst, pool):
        """emit v = a*b +- r from resident a, b; returns the register
        holding v (dst when given), or None."""
        _tag, a, b, sign, r = rec
        ra, rb = pool.get(a), pool.get(b)
        if ra is None or rb is None:
            return None
        if a * b > self.m.limit:
            return None
        if r == 0:
            out = dst if dst is not None else self.alloc()
            if out is None:
                return None
            self.emit(["*", ra, rb, out])
            return out
        rr, mine = self._emit_remainder(r, pool)
        if rr is None:
            return None
        mid = self.alloc()
        if mid is None:
            return None
        self.emit(["*", ra, rb, mid])
        if dst is not None:
            out = dst
        else:
            out = mid          # in-place: mid is ours, like _digits_steps
        self.emit(["+" if sign > 0 else "-", mid, rr, out])
        if mine:
            self.release(rr)
        return out

    def _emit_q13(self, q, qrec, pool):
        """emit the q of a cand2 recipe; returns its register or None."""
        kind = qrec[0]
        if kind == "res":
            return pool.get(q)
        if kind == "term":
            return self.term(q)
        if kind == "cand1":
            return self._emit_cand1(q, qrec[1], None, pool)
        if kind == "digits":
            steps = self.m.dc_plan(q)[1]
            if steps is None:
                return None
            return self._digits_steps(steps)
        return None

    def _emit_cand2(self, v, rec, dst, pool):
        """emit v = q*2^16 +- r; returns the register holding v (dst when
        given), or None."""
        _tag, q, sign, r, qrec = rec
        t16 = self.treg.get(16)
        if t16 is None:
            return None
        if sign < 0 and q * 65536 > self.m.limit:
            return None
        qreg = self._emit_q13(q, qrec, pool)
        if qreg is None:
            return None
        if r == 0:
            out = dst if dst is not None else self.alloc()
            if out is None:
                return None
            self.emit(["*", qreg, t16, out])
            return out
        rr = pool.get(r)
        if rr is None:
            rr = self.term(r)
        if rr is None:
            return None
        mid = self.alloc()
        if mid is None:
            return None
        self.emit(["*", qreg, t16, mid])
        if dst is not None:
            out = dst
        else:
            out = mid          # in-place: mid is ours, like _digits_steps
        self.emit(["+" if sign > 0 else "-", mid, rr, out])
        return out

    def _emit_recipe(self, v, rec, dst, pool):
        if rec[0] == "mul":
            return self._emit_cand1(v, rec, dst, pool)
        return self._emit_cand2(v, rec, dst, pool)

    # ---- plans ------------------------------------------------------------
    def plan(self, t, pl, regs, dst=None):
        k = pl[0]
        if k == "node":
            return self.persist.get(t)
        if k == "scratch":
            return self.digits(t, dst)
        if dst is None:
            dst = self.alloc()
            if dst is None:
                return None
        if k == "pair":
            a1, a2, op = pl[1], pl[2], pl[3]
            r1, r2 = regs.get(a1), regs.get(a2)
            if r1 is None or r2 is None:
                return None
            self.emit([op, r1, r2, dst])
            return dst
        a = pl[1]
        ra = regs.get(a)
        if ra is None:
            ra = self.persist.get(a)
        if ra is None:
            return None
        if k in ("add", "sub"):
            d = pl[2]
            tr = self.operand(d)
            if tr is None:
                return None
            self.emit(["-" if k == "sub" else "+", ra, tr, dst])
            self.last = dst
            return dst
        if k == "mulq":
            q = pl[2]
            tq = self.operand(q)
            if tq is None:
                return None
            self.emit(["*", ra, tq, dst])
            self.last = dst
            return dst
        if k == "div":
            q = pl[2]
            tq = self.operand(q)
            if tq is None:
                return None
            self.emit(["/", ra, tq, dst])
            self.last = dst
            return dst
        if k == "muladd":
            q, r = pl[2], pl[3]
            tq = self.operand(q)
            if tq is None:
                return None
            tr = self.operand(abs(r))
            if tr is None:
                return None
            mid = self.alloc()
            if mid is None:
                return None
            self.emit(["*", ra, tq, mid])
            self.emit(["-" if r < 0 else "+", mid, tr, dst])
            self.release(mid)
            self.last = dst
            return dst
        return None

    def try_plans(self, t, pls, regs, maxtry=None, margin=None):
        """shortest *measured* emission among the candidate plans.

        The cost model that ranks `pls` ignores the tile/free-chunk cover, so it
        is only an upper bound on the real length and the first fitting plan is
        often 1-3 instructions longer than the best one.  Every candidate is
        emitted on a snapshot, measured, and rolled back; the winner is then
        emitted for real.  `margin` prunes candidates whose model cost cannot
        beat the best measured length.
        """
        if maxtry is None:
            maxtry = PLAN_TRY
        if margin is None:
            margin = PLAN_MARGIN
        snap = self.snapshot()
        best = None
        k = 0
        for (c2, pl2) in pls:
            if pl2[0] == "scratch":
                continue
            if maxtry and k >= maxtry:
                break
            if best is not None and c2 >= best[0] + margin:
                break
            k += 1
            r = self.plan(t, pl2, regs)
            if r is not None:
                ln = len(self.prog) - snap[0]
                if best is None or ln < best[0]:
                    best = (ln, pl2)
            self.rollback(snap)
            self.reset()
        if best is None:
            return None
        return self.plan(t, best[1], regs)


# --------------------------------------------------------------------------- #
# candidates / forest
# --------------------------------------------------------------------------- #
def make_candidates(m, targets):
    lim, S = m.limit, m.S
    tg = sorted(set(int(t) for t in targets))
    w = {}

    def add(v, ww=1):
        if isinstance(v, int) and 1 < v <= lim and v not in S:
            w[v] = w.get(v, 0) + ww

    for t in tg:
        add(t, 4)
        x = t >> 16
        while x > 1:
            add(x, PREF_W)
            if BAL_LASTMILE:                      # balanced (rounded-up) prefix
                add(x + 1, 3)
            x >>= 16
    base = [s for s in m.starts if s > 1]
    for s in base:
        if s * s <= lim:
            add(s * s, 2)
        if s ** 3 <= lim:
            add(s ** 3, 1)
        for k in (16, 32):
            if s << k <= lim:
                add(s << k, 2)
    for i, s in enumerate(base):
        for s2 in base[i + 1:]:
            if s * s2 <= lim:
                add(s * s2, 2)
    for t in tg:
        for s in base:
            if t % s == 0:
                add(t // s, 2)
    n = len(tg)
    if n <= 34:
        for i in range(n):
            for j in range(i + 1, n):
                g = gcd(tg[i], tg[j])
                if g > 1:
                    if g > (1 << 16):
                        add(g, 3)
                        add(tg[i] // g, 2)
                        add(tg[j] // g, 2)
                    elif g > 256:
                        add(g, 1)
    items = sorted(w.items(), key=lambda kv: (-kv[1], kv[0]))[:m.nmax]
    # second generation: parents of the strongest candidates
    w2 = dict(w)
    for v, _ in items:
        x = v >> 16
        if x > 1:
            add(x, 2)
        for s in base:
            if v % s == 0 and v // s > 1:
                add(v // s, 1)
    items = sorted(w.items(), key=lambda kv: (-kv[1], kv[0]))[:m.nmax]
    return sorted(v for v, _ in items)


def build_forest(m, cands):
    """returns vals, par, edge, E(marginal), Etot(total from root)."""
    k = len(m.starts)
    vals = list(m.starts) + list(cands)
    idx = {v: i for i, v in enumerate(vals) if i >= k}
    n = len(vals)
    Etot = [0] * k + [m.dc(v) for v in cands]
    E = [0] * k + [m.dc(v) for v in cands]
    par = [-1] * n
    edge = [None] * n
    for i in sorted(range(k, n), key=lambda i: vals[i]):
        v = vals[i]
        best = E[i]
        bp, be = -1, None
        ps = []
        x = v >> 16
        if x > 1:
            ps.append(x)
            if BAL_LASTMILE:
                ps.append(x + 1)          # v = (x+1)*2^16 - r
        for s in m.starts:
            if s > 1 and v % s == 0 and v // s > 1:
                ps.append(v // s)
        for pv in ps:
            j = idx.get(pv)
            if j is None or pv >= v:
                continue
            c, e = m.anchor_best(v, pv)
            if e is None or e[0] in ("node",):
                continue
            tot = Etot[j] + c
            if tot < best:
                best, bp, be = tot, j, e
        Etot[i] = best
        par[i] = bp
        edge[i] = be
        E[i] = best if bp < 0 else (best - Etot[bp])
    return vals, par, edge, E, Etot


# --------------------------------------------------------------------------- #
# LNS solver
# --------------------------------------------------------------------------- #
class Solver:
    def __init__(self, p, seed=0, iters=40):
        self.p = p
        self.starts = [int(s) for s in p["starting_values"]]
        self.limit = int(p["value_limit"])
        self.targets = [int(t) for t in p["targets"]]
        self.m = Model(self.starts, self.limit)
        self.rng = random.Random(seed)
        self.iters = iters
        self.npool = 0
        self.fails = 0
        self.est = None

    def prep(self, force=False):
        if getattr(self, "_prepped", False) and not force:
            return len(self.vals)
        m = self.m
        tg = self.targets
        nt = len(tg)
        k = len(self.starts)
        self.k, self.nt = k, nt
        self.stand = np.array([m.dc(t) for t in tg], dtype=np.int32)
        cands = make_candidates(m, tg)
        self.vals, self.par, self.edge, self.E, self.Etot = build_forest(m, cands)
        n = len(self.vals)
        self.vidx = {v: j for j, v in enumerate(self.vals)}
        M = np.full((nt, n), BIG, dtype=np.int32)
        for j in range(k, n):
            a = self.vals[j]
            for i, t in enumerate(tg):
                if a == t:
                    M[i, j] = 0
                    continue
                c = m.anchor_best(t, a)[0]
                if c < BIG:
                    M[i, j] = c
        self.M = M
        self.pathmin = np.full((nt, n), BIG, dtype=np.int32)
        for j in range(n):
            p = self.par[j]
            if p >= 0:
                self.pathmin[:, j] = np.minimum(self.pathmin[:, p], M[:, j])
            else:
                self.pathmin[:, j] = M[:, j]
        self.free = np.zeros(n, dtype=bool)
        self.free[:k] = True
        self._prepped = True
        return n

    def budget(self):
        return max(2, N_REGS - len(self.starts) - self.m.table_size - NSC)

    def unsel_cost(self, sel):
        E = getattr(self, "Esel", None) or self.E
        n = len(self.vals)
        out = np.zeros(n)
        for j in range(n):
            c = 0
            x = j
            while x >= 0 and not sel[x]:
                c += E[x]
                x = self.par[x]
            out[j] = c
        return out

    def greedy(self, sel, cur, budget, noise=0.0):
        n = len(self.vals)
        nsel = int(sel.sum())
        while True:
            base = np.minimum(cur[:, None], self.pathmin)
            gains = np.maximum(0, cur[:, None] - base).sum(axis=0).astype(float) \
                - self.unsel_cost(sel)
            gains[sel] = -1e18
            if noise > 0:
                gains += np.array([self.rng.uniform(0, noise) for _ in range(n)])
            j = int(np.argmax(gains))
            if gains[j] <= 1e-9:
                break
            add = []
            x = j
            while x >= 0 and not sel[x]:
                add.append(x)
                x = self.par[x]
            if nsel + len(add) > budget:
                break
            for a in add:
                sel[a] = True
                cur = np.minimum(cur, self.M[:, a])
            nsel += len(add)
        return sel, cur

    def run(self, iters=None, cap=None, seed=None):
        iters = self.iters if iters is None else iters
        if seed is not None:
            self.rng = random.Random(seed)
        n = self.prep()
        if n == self.k:
            return None, {"reason": "no candidates"}
        # exp_lns11: the LNS objective prices an anchor build with the dc() model
        # (3-5 instr), but the measured build is ~1 instr because the operand is
        # a persistent power that the table already holds.  `EDISC` < 100 makes
        # anchors look cheaper to the selection, so the pool grows towards the
        # register budget.  Only the *selection* changes; plan pricing is untouched.
        if EDISC != 100:
            self.Esel = [max(1, (int(e) * EDISC) // 100) for e in self.E]
        else:
            self.Esel = None
        budget = self.budget()
        if cap is not None:
            budget = max(2, min(budget, cap))
        sel = self.free.copy()
        cur = self.stand.copy()
        sel = sel | self.free
        sel, cur = self.greedy(sel, cur.copy(), budget)
        cost = int(cur.sum()) + sum((self.Esel or self.E)[j] for j in range(self.k, n) if sel[j])
        best_sel, best_cur, best_cost = sel.copy(), cur.copy(), cost
        scale = float(max(2, int(self.stand.max()) // 6))
        for it in range(iters):
            sel2 = best_sel.copy()
            idx = [j for j in range(self.k, n) if sel2[j]]
            if not idx:
                break
            frac = 1.0 if it % 4 == 0 else self.rng.uniform(0.25, 0.9)
            nd = max(1, int(round(frac * len(idx))))
            for j in self.rng.sample(idx, min(nd, len(idx))):
                sel2[j] = False
            changed = True
            while changed:
                changed = False
                for j in range(self.k, n):
                    if sel2[j] and self.par[j] >= 0 and not sel2[self.par[j]]:
                        sel2[j] = False
                        changed = True
            cur2 = self.stand.copy()
            if sel2.any():
                cur2 = np.minimum(cur2, self.M[:, sel2].min(axis=1))
            sel2, cur2 = self.greedy(sel2, cur2, budget,
                                     noise=(scale if it % 2 else 0.0))
            c2 = int(cur2.sum()) + sum((self.Esel or self.E)[j] for j in range(self.k, n) if sel2[j])
            if c2 < best_cost:
                best_sel, best_cur, best_cost = sel2.copy(), cur2.copy(), c2
        sel, cur = self.greedy(best_sel.copy(), best_cur.copy(), budget)
        if PREF_FORCE:
            sel, cur = self._force_prefix(sel, cur, budget)
        cost = int(cur.sum()) + sum((self.Esel or self.E)[j] for j in range(self.k, n) if sel[j])
        self.sel, self.cur = sel, cur
        self.est = cost + self.m.table_cost
        self.npool = int(sel.sum()) - self.k
        return sel, {"est": int(self.est), "npool": self.npool,
                     "budget": budget, "ncand": n - self.k}

    # ---- plans ------------------------------------------------------------
    def _force_prefix(self, sel, cur, budget):
        """prefix-coverage-first insertion of the `t>>16` anchors LNS skipped.

        The pool greedy maximises total model saving and is free to spend its
        last registers on a generic anchor; a prefix anchor is different in
        kind because the *same* value is the high half of one target and pays
        the whole `2 instructions + low` bill for it.  This pass walks the
        targets in model-gain order and inserts the missing `t>>16` (with its
        ancestors) while registers remain, so the pool holds the prefixes that
        actually unlock a plan instead of the ones with the best marginal.
        """
        n = len(self.vals)
        nsel = int(sel.sum())
        skip = set()
        while True:
            best = None
            for i, t in enumerate(self.targets):
                a = t >> 16
                if a <= 1:
                    continue
                j = self.vidx.get(a)
                if j is None or j < self.k or sel[j] or j in skip:
                    continue
                g = int(cur[i]) - min(int(cur[i]), int(self.M[i, j]))
                if g < 2:
                    continue
                if best is None or g > best[0]:
                    best = (g, j)
            if best is None:
                break
            j = best[1]
            add = []
            x = j
            while x >= 0 and not sel[x]:
                add.append(x)
                x = self.par[x]
            if nsel + len(add) > budget:
                skip.add(j)
                continue
            for a2 in add:
                sel[a2] = True
                cur = np.minimum(cur, self.M[:, a2])
            nsel += len(add)
        return sel, cur

    def target_plans(self, sel, nalt=None, cov=None):
        """ranked plans per target (index 0 = cheapest by the cost model).

        Keeping a few alternatives is what recovers the *silent* failure mode
        where the cheapest plan does not fit in the remaining scratch registers
        and the target falls back to a full `digits()` build.
        """
        if nalt is None:
            nalt = NALT
        m = self.m
        nodes = [j for j in range(self.k, len(self.vals)) if sel[j]]
        avail = [(self.vals[j], j) for j in range(self.k)]
        avail += [(self.vals[j], j) for j in nodes]
        alts = []
        for i, t in enumerate(self.targets):
            cand = [(m.dc(t), ("scratch",))]
            for (a, j) in avail:
                c, pl = m.anchor_best(t, a, cov)
                if c < m.dc(t):
                    cand.append((c, pl))
            cand.sort(key=lambda cp: cp[0])
            alts.append(cand[:nalt])
        # two-anchor plans over the selected pool
        pairs = {}
        nn = len(nodes)
        for ii in range(nn):
            a1 = self.vals[nodes[ii]]
            for jj in range(ii + 1, nn):
                self._pairs_into(pairs, a1, self.vals[nodes[jj]])
        for (a, j) in avail[:self.k]:
            for (b, j2) in avail[self.k:]:
                self._pairs_into(pairs, a, b)
        for i, t in enumerate(self.targets):
            for pr in pairs.get(t, ()):
                if alts[i][0][0] > 1:
                    alts[i] = [(1, ("pair", pr[0], pr[1], pr[2]))] + alts[i]
                    break
        return alts

    def _pairs_into(self, out, a1, a2):
        lim = self.limit
        if a1 < a2:
            a1, a2 = a2, a1
        p = a1 * a2
        if p <= lim:
            out.setdefault(p, []).append((a1, a2, "*"))
        d = a1 - a2
        if d > 0:
            out.setdefault(d, []).append((a1, a2, "-"))
        if a2 and a1 % a2 == 0 and a1 // a2 > 0:
            out.setdefault(a1 // a2, []).append((a1, a2, "/"))
        s = a1 + a2
        if s <= lim:
            out.setdefault(s, []).append((a1, a2, "+"))

    # ---- emission ---------------------------------------------------------
    # ---- emission ---------------------------------------------------------
    def emit(self, sel=None, specs=None, ladder=True):
        """two-pass lazy table + shared tiles, keep the shortest.

        `specs` are (max_tiles, allowed_sizes) emitter variants; every one is
        emitted and only the shortest program survives, so a bad variant costs
        time, never instructions.  If a pass cannot place every target the
        emitter **retries with a smaller anchor pool** (`ladder`), which is what
        recovers the puzzles where exp_lns3 gave up.
        """
        if sel is None:
            sel = self.sel
        if specs is None:
            specs = default_specs()
        sel = dict(sel) if isinstance(sel, dict) else sel.copy()
        nodes = [j for j in range(self.k, len(self.vals)) if sel[j]]
        cap = N_REGS - len(self.starts) - self.m.table_size - NSC
        if len(nodes) > cap:
            nodes = self._drop_worst(sel, nodes, max(0, cap))
        self.spec_res = {}
        # ---- pass 1: full (v14) table, no tiles -> operand census -----------
        prog, used, opmasks, tabn = self._emit_robust(sel, nodes, None, ())
        if prog is None and ladder:
            sel, nodes, prog, used, opmasks, tabn = self._retry_ladder(sel, nodes)
            self.spec_res["ladder"] = None if prog is None else len(prog)
        if prog is None:
            return None
        best = prog
        self.spec_res["p1"] = len(prog)
        order = tile_order(opmasks, self.m.limit, max_tiles=40)
        bcfg = [None, (), {}]                  # exp_lns8: cfg of the best pass
        if not used:
            return self._chain_try(sel, nodes,
                                   self._share_try(sel, nodes, best, bcfg), bcfg)
        # ---- pass 2: lazy table (+ tiles) -----------------------------------
        lazy, _, _, tabn_l = self._emit_robust(sel, nodes, used, ())
        if lazy is not None:
            tabn = min(tabn, tabn_l)
            if len(lazy) < len(best):
                best = lazy
                bcfg = [used, (), {}]
            self.spec_res["lazy"] = len(lazy)
        if not order:
            return self._chain_try(sel, nodes,
                                   self._share_try(sel, nodes, best, bcfg), bcfg)
        for spec in specs:
            ntile, sizes = spec[0], spec[1]
            reserve = spec[2] if len(spec) > 2 else NSC_T
            joint = spec[3] if len(spec) > 3 else 0
            if ntile <= 0:
                continue
            if joint:
                keep = self.keep_bits(opmasks, order, sizes, used)
                # persistent table = len(keep)+1 powers + ntile tiles
                ntile2 = min(ntile, N_REGS - len(self.starts) - (len(keep) + 1)
                             - reserve - len(nodes))
            else:
                keep = None
                ntile2 = min(ntile, N_REGS - len(self.starts) - tabn_l
                             - reserve - len(nodes))
            ntile = ntile2
            while ntile >= 3:
                tiles = [m for m in order if popcount(m) in sizes][:ntile]
                if len(tiles) >= 3:
                    if joint:
                        p3 = self._emit_robust(sel, nodes, used, tiles,
                                               keep_bits=keep, census=opmasks,
                                               tcache=(joint if joint > 1 else 6))[0]
                    else:
                        p3 = self._emit_robust(sel, nodes, used, tiles)[0]
                else:
                    p3 = None
                if p3 is not None:
                    key = {PAIRS: "+pairs", PAIRS3: "+t3",
                           PAIRS34: "+t4"}.get(sizes, "+p%s" % sorted(sizes))
                    if joint:
                        key = "j" + key
                    prev = self.spec_res.get(key)
                    if prev is None or len(p3) < prev:
                        self.spec_res[key] = len(p3)
                    if len(p3) < len(best):
                        best = p3
                        bcfg = [used, tiles,
                                ({"keep_bits": keep, "census": opmasks,
                                  "tcache": (joint if joint > 1 else 6)}
                                 if joint else {})]
                    break
                ntile = ntile * 3 // 4 if ntile > 6 else ntile - 1
        return self._chain_try(sel, nodes,
                               self._share_try(sel, nodes, best, bcfg), bcfg)

    def _chain_try(self, sel, nodes, best, bcfg):
        """exp_lns9: one extra emit pass with resident-aware plan pricing.

        Same table/tiles as the winning spec, so the only difference is that
        `anchor_best` prices already-resident operands (starts, the anchor pool,
        persistent powers, shared tiles, pinned operands and -- with LIVE_K --
        recently produced targets) at 0 instructions.  That turns the "pair
        plan" `t = a op b` and the "another target as the base" plan
        `t = t' * q +- r` into candidates the ranking can actually select.
        A failed pass is dropped, never fatal.
        """
        if not FREE_P and not LIVE_K:
            return best
        # exp_lns9: a live chain base costs one scratch register for a whole
        # target, and the target phase only has `NSC` spare.  Dropping the two
        # weakest anchors buys exactly that register back, so try the full pool
        # first and the reduced pool second and keep the shorter program.
        for drop in ((0,) if not DROP_T else (0, DROP_T)):
            sel2, nodes2 = sel, nodes
            if drop and len(nodes) > drop + 2:
                sel2, nodes2 = sel.copy(), list(nodes)
                self._drop_worst(sel2, nodes2, len(nodes) - drop)
            p5 = self._emit_robust(sel2, nodes2, bcfg[0], bcfg[1],
                                   chain=(LIVE_K, FREE_TRY), **bcfg[2])[0]
            if p5 is None:
                self.spec_res["chain%d" % drop] = None
                continue
            self.spec_res["chain%d" % drop] = len(p5)
            if len(p5) < len(best):
                best = p5
        return best

    def _share_try(self, sel, nodes, best, bcfg):
        """exp_lns8: one extra emit pass with the cross-target sharing pool.

        Run on the *winning* spec (same table/tiles), so a loss can only come
        from the pins themselves; a failed pass is dropped, never fatal.
        """
        if not SHARE_K:
            return best
        p4 = self._emit_robust(sel, nodes, bcfg[0], bcfg[1],
                               share=(SHARE_K, SHARE_F, SHARE_G), **bcfg[2])[0]
        if p4 is None:
            self.spec_res["share"] = None
            return best
        self.spec_res["share"] = len(p4)
        return p4 if len(p4) < len(best) else best

    def keep_bits(self, opmasks, order, sizes, used=()):
        """bits that must stay in the persistent power table.

        A bit power is only needed persistently if some operand build cannot be
        covered by the tiles alone -- i.e. the tile cover leaves that bit free.
        Everything else exists solely to construct tiles and can live in a temp
        register (joint tile+power closure).  2^16/2^32 are always persistent.
        """
        tiles = [m for m in order if popcount(m) in sizes]
        sched = plan_tiles(tiles, sorted(k for k in used if k >= 1), self.m.limit)
        return joint_keep(opmasks, sched, sorted(k for k in used if k >= 1),
                          self.m.scalers)

    def _emit_robust(self, sel, nodes, need, tiles, **kw):
        """`_emit_pass` with a DIG_TRY=0 retry when the variant search kills it.

        The digit-variant search picks the shortest *measured* decomposition,
        which occasionally lands on a register footprint that makes a later
        target unplaceable and kills the whole pass; replaying the pass with the
        single model-optimal decomposition keeps that spec alive.
        """
        out = self._emit_pass(sel, nodes, need, tiles, **kw)
        if out[0] is None:
            global DIG_TRY
            g = DIG_TRY
            if g:
                DIG_TRY = 0
                try:
                    out = self._emit_pass(sel, nodes, need, tiles, **kw)
                finally:
                    DIG_TRY = g
        return out

    def _retry_ladder(self, sel, nodes):
        """emit failed: shrink the anchor pool (which frees scratch registers)
        step by step and retry, then try the full table without tiles."""
        n = len(nodes)
        keeps = []
        for f in (0.75, 0.5, 0.25, 0.0):
            keeps.append(int(n * f))
        for keep in keeps:
            if keep >= n:
                continue
            sel2, nodes2 = sel.copy(), list(nodes)
            self._drop_worst(sel2, nodes2, keep)
            prog, used, opmasks, tabn = self._emit_pass(sel2, nodes2, None, ())
            if prog is not None:
                return sel2, nodes2, prog, used, opmasks, tabn
        return sel, nodes, None, None, None, 0

    def _drop_worst(self, sel, nodes, keep):
        while len(nodes) > keep:
            worst, wv = None, None
            for j in nodes:
                v = 0
                for i in range(self.nt):
                    c = int(self.M[i, j])
                    if c < BIG:
                        v += max(0, int(self.stand[i]) - c)
                if wv is None or v < wv:
                    worst, wv = j, v
            nodes.remove(worst)
            sel[worst] = False
            if self.npool > 0:
                self.npool -= 1
        return nodes

    def _plan_operands(self, pl):
        """constant operands a last-mile plan must build (besides the anchor)."""
        k = pl[0]
        if k in ("add", "sub"):
            return [pl[2]]
        if k in ("mulq", "div"):
            return [pl[2]]
        if k == "muladd":
            return [pl[2], abs(pl[3])]
        return []

    def _pin_operands(self, net, plans, produced, k_max, freq, gain):
        """exp_lns8: build a shared operand ONCE for every target that wants it.

        Demand is the multi-set of constant operands of each remaining target's
        top-ranked plan.  A value wanted by `>= freq` targets is measured on a
        snapshot (its real emission cost with the live cover) and, if
        `(freq-1)*cost >= gain`, built once and pinned so `operand()` /
        `term()` hit it for 0 instructions in every later target.
        """
        dem = {}
        for i in range(self.nt):
            t = self.targets[i]
            if t in produced:
                continue
            pl = None
            for (c2, pl2) in plans[i]:
                if pl2[0] == "scratch":
                    continue
                pl = pl2
                break
            if pl is None:
                continue
            for v in self._plan_operands(pl):
                if v is None or v <= 1 or v in net.persist:
                    continue
                dem.setdefault(int(v), []).append(i)
        cand = [(len(ix), v) for v, ix in dem.items() if len(ix) >= freq]
        if not cand:
            return
        cand.sort(reverse=True)
        scored = []
        net.reset()
        for cnt, v in cand[:16]:
            snap = net.snapshot()
            n0 = len(net.prog)
            r = net.operand(v)
            cost = len(net.prog) - n0
            net.rollback(snap)
            net.reset()
            if r is None or cost <= 0:
                continue
            s = (cnt - 1) * cost
            if s >= gain:
                scored.append((s, cost, cnt, v))
        scored.sort(reverse=True)
        for (s, cost, cnt, v) in scored[:k_max]:
            if v in net.persist:
                continue
            snap = net.snapshot()
            r = net.operand(v)
            if r is None or not net.ok:
                net.rollback(snap)
                net.reset()
                continue
            net.persist[v] = r
            if r >= net.sbase:
                net.owned.add(r)
                net.pinned.add(r)
            net.share_n += 1
            net.share_save += s
        net.refresh_cover()

    def _emit_pass(self, sel, nodes, need, tiles, keep_bits=None, tcache=6,
                   census=(), share=None, chain=None):
        m = self.m
        net = Emit(m, len(nodes), need=need, tiles=tiles,
                   keep_bits=keep_bits, tcache=tcache, census=census)
        if not net.ok:
            return None, None, None, 0
        net.tblmark = len(net.prog)     # exp_lns11 diag: table / node / target split
        regs = {}
        for s in self.starts:
            regs[s] = net.persist[s]
        net.phase = "node"
        nodes = sorted(nodes, key=lambda j: self.Etot[j])
        built = {}
        for j in nodes:
            v = self.vals[j]
            if v in net.persist:
                regs[v] = net.persist[v]
                built[v] = net.persist[v]
                continue
            net.nodevals.add(v)
            p = self.par[j]
            net.reset()
            snap = net.snapshot()
            dst = net.node_reg()
            r = None
            if p >= 0 and sel[p] and self.vals[p] in regs:
                pl = self.edge[j]
                if pl is not None and pl[0] != "node":
                    r = net.plan(v, pl, regs, dst=dst)
            if NODE_TRY and r is not None:
                # exp_lns11: the edge plan is chosen by the *model*; the cover can
                # make the plain digits() build shorter, so measure both and keep
                # the shorter emission (the model is an upper bound, not a price).
                n_plan = len(net.prog) - snap[0]
                net.rollback(snap)
                dst = net.node_reg()
                net.reset()
                r2 = net.digits(v, dst=dst)
                if r2 is not None and (len(net.prog) - snap[0]) < n_plan:
                    r = r2
                else:
                    net.rollback(snap)
                    dst = net.node_reg()
                    net.reset()
                    if p >= 0 and sel[p] and self.vals[p] in regs:
                        r = net.plan(v, self.edge[j], regs, dst=dst)
            if r is None:
                net.rollback(snap)
                dst = net.node_reg()
                net.reset()
                r = net.digits(v, dst=dst)
            if r is None:
                net.rollback(snap)
                continue
            regs[v] = r
            net.persist[v] = r
            built[v] = r
        produced = set(built)
        net.refresh_cover()
        net.nodemark = len(net.prog)
        net.phase = "tgt"
        covm = tuple(mk for (mk, _r) in net._cover)
        plans = self.target_plans(sel, cov=covm)
        if share:
            self._pin_operands(net, plans, produced, *share)
            if not net.ok:
                return None, None, None, 0
        order = sorted(range(self.nt), key=lambda i: -int(self.stand[i]))
        live_k, free_try = chain if chain is not None else (0, 0)
        keep = []                       # exp_lns9: [(target, reg)] live chain bases
        for i in order:
            t = self.targets[i]
            if t in produced:
                continue
            net.reset()
            snap = net.snapshot()
            r = None
            pls = plans[i]
            regs2 = regs
            if chain is not None:
                # ---- exp_lns9: resident-aware candidates -----------------
                free = set(net.persist)
                free.update(net.live)
                free.update(regs)
                if free_try:
                    cand = []
                    dc = m.dc(t)
                    for a in list(net.live) + list(net.persist):
                        if a < 2:
                            continue
                        c, pl = m.anchor_best(t, a, covm, free)
                        if pl is not None and pl[0] != "node" and c < dc:
                            cand.append((c, pl))
                    if cand:
                        cand.sort(key=lambda cp: cp[0])
                        pls = sorted(cand[:free_try] + list(pls),
                                     key=lambda cp: cp[0])
                if net.live:
                    regs2 = dict(regs)
                    regs2.update(net.live)
            if PLAN_TRY:
                r = net.try_plans(t, pls, regs2)
            else:
                for (c2, pl2) in pls:
                    if pl2[0] == "scratch":
                        continue
                    r = net.plan(t, pl2, regs2)
                    if r is not None:
                        break
                    net.rollback(snap)
                    net.reset()
            if r is None:
                net.rollback(snap)
                net.reset()
                r = net.digits(t)
                self.fails += 1
            if r is None:
                return None, None, None, 0
            produced.add(t)
            if chain is not None and live_k and r >= net.sbase:
                net.live[t] = r
                net.pinned.add(r)
                keep.append((t, r))
                while len(keep) > live_k:
                    ov, orr = keep.pop(0)
                    net.live.pop(ov, None)
                    net.pinned.discard(orr)
                    net.release(orr)
        self.last_mix = net.ninstr
        self.marks = (getattr(net, "tblmark", 0), getattr(net, "nodemark", 0),
                      len(net.prog))
        return net.prog, net.used_bits, net.opmasks, net.tabn


def default_specs():
    """emitter variants: (max tiles, tile sizes allowed[, scratch reserve])."""
    return [
        (0, frozenset()),                      # lazy table only (= exp_lns3 v0)
        (14, PAIRS, 10),                       # pairs only, extra scratch
        (20, PAIRS, 8),
        (24, PAIRS, 6),
        (16, PAIRS3, 10),                      # + 3-bit sums
        (24, PAIRS3, 8),
        (18, PAIRS34, 10),                     # + 4-bit sums
        (28, PAIRS34, 8),
    ]


# --------------------------------------------------------------------------- #
# multi-variant driver: one prep, many LNS/emit variants, keep the shortest
# --------------------------------------------------------------------------- #
def default_cfgs():
    """(seed, iters, cap-on-pool-size, emitter specs) variants.

    cap=None means the model budget; smaller caps free registers for the shared
    tiles.  The 4th element is the list of emitter variants tried on that
    selection; every variant is emitted and the shortest validated program wins,
    so a bad variant costs time, never instructions.
    """
    return [
        (7, 25, None, ((0, frozenset()),)),                    # v14 (guard)
        (7, 25, 6, ((0, frozenset()), (20, PAIRS, 10), (28, PAIRS3, 6))),
        (7, 25, 8, ((0, frozenset()), (20, PAIRS, 10), (28, PAIRS3, 6))),
        (5, 25, 10, ((0, frozenset()), (16, PAIRS, 12), (28, PAIRS3, 6),
                     (24, PAIRS34, 10), (28, PAIRS, 4), (28, PAIRS3, 4, 1))),
        (4, 60, 12, ((16, PAIRS, 12), (28, PAIRS3, 6), (28, PAIRS, 4),
                     (28, PAIRS3, 4, 1))),
        (2, 40, 14, ((16, PAIRS, 12), (28, PAIRS3, 6), (24, PAIRS34, 10))),
    ]


PAIRS = frozenset((2,))
PAIRS3 = frozenset((2, 3))
PAIRS34 = frozenset((2, 3, 4))


def solve_puzzle(p, cfgs=None, keep_progs=False, specs_default=None):
    """prepare once, run every variant, return the shortest validated program."""
    if cfgs is None:
        cfgs = default_cfgs()
    if specs_default is None:
        specs_default = default_specs()
    starts = [int(s) for s in p["starting_values"]]
    limit = p["value_limit"]
    T = set(int(t) for t in p["targets"])
    info = {"nv": 0, "nlen": [], "fails": 0, "reason": "", "ladder": 0,
            "ablate": {}}
    try:
        s = Solver(p, seed=0, iters=40)
        n = s.prep()
    except Exception as e:
        import traceback
        info["reason"] = f"prep exc {type(e).__name__} {e}"
        info["tb"] = traceback.format_exc()
        return None, info
    info["ncand"] = n - s.k
    best, best_v = None, None
    if n == s.k:                                   # no anchor candidates at all
        sel = s.free.copy()
        try:
            prog = s.emit(sel, specs=specs_default)
        except Exception:
            prog = None
        if prog is not None:
            best, best_v = prog, "plain"
        info["nlen"].append(None if prog is None else len(prog))
    else:
        for vi, cfg in enumerate(cfgs):
            seed, iters, cap = cfg[0], cfg[1], cfg[2]
            specs = cfg[3] if len(cfg) > 3 else specs_default
            try:
                sel, st = s.run(iters=iters, cap=cap, seed=seed)
            except Exception as e:
                info["fails"] += 1
                info["nlen"].append(None)
                continue
            if sel is None:
                info["nlen"].append(None)
                continue
            s.fails = 0
            s.laddered = False
            try:
                prog = s.emit(sel.copy(), specs=specs)
            except Exception:
                prog = None
            if prog is None:
                info["fails"] += 1
                info["nlen"].append(None)
                continue
            info["nlen"].append(len(prog))
            for kk, vv in getattr(s, "spec_res", {}).items():
                if vv is None:
                    continue
                if info["ablate"].get(kk) is None or vv < info["ablate"][kk]:
                    info["ablate"][kk] = vv
            ok, err, rg, cov, _ = simulate(prog, starts, limit)
            if not ok or not (T <= cov):
                info["fails"] += 1
                if not info["reason"]:
                    info["reason"] = f"invalid {err}"
                continue
            if best is None or len(prog) < len(best):
                best, best_v = prog, (seed, iters, cap)
    info["nv"] = len(cfgs)
    info["variant"] = str(best_v)
    if best is None:
        if not info["reason"]:
            info["reason"] = "emit failed"
        return None, info
    # ---- prune dead instructions (validated before it is accepted) ----------
    try:
        pr = prune_program(best, p)
    except Exception:
        pr = best
    if len(pr) < len(best):
        ok, err, rg, cov, _ = simulate(pr, starts, limit)
        if ok and (T <= cov):
            info["pruned"] = len(best) - len(pr)
            best = pr
    info["n"] = len(best)
    return best, info


def lns_solve(p, seed=1, iters=25, cap=None):
    """back-compat single-variant entry point (used by the probe scripts)."""
    return solve_puzzle(p, cfgs=[(seed, iters, cap)])



if __name__ == "__main__":
    k = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    ps = load_puzzles(ROOT / "data" / "puzzles.csv")[:k]
    if len(sys.argv) > 3 and sys.argv[3] == "tiny":
        ps = [p for p in load_puzzles(ROOT / "data" / "puzzles.csv")
              if p["value_limit"] <= (1 << 16)][:k]
    tot = 0
    for p in ps:
        t0 = time.time()
        prog, info = solve_puzzle(p)
        dt = time.time() - t0
        if prog:
            tot += len(prog)
            ok, err, rg, cov, _ = simulate(prog, [int(s) for s in p["starting_values"]],
                                           p["value_limit"])
            good = ok and set(int(t) for t in p["targets"]) <= cov
        else:
            good = False
        print(f"{p['id']} nt={len(p['targets']):2d} lim={p['value_limit']:>10d} -> "
              f"{None if prog is None else len(prog)} prune={info.get('pruned', 0)} "
              f"var={info.get('variant')} nlen={info['nlen']} ok={good} "
              f"fails={info.get('fails')} {dt*1000:.0f}ms {info.get('reason','')}",
              flush=True)
    print("total", tot)


