"""Santa 2026 - calculator program utilities (our own implementation).

Puzzle: registers 48, instructions [op, i, j, d] with op in '+','-','*','/'.
- values are positive ints, all results <= value_limit
- subtraction requires a > b; division must be exact
- a target counts as produced if its value ever appears in any register
Score = total number of instructions across all puzzles (lower is better).
"""
import json
import csv
import pathlib

N_REGS = 48


def simulate(program, starts, value_limit, n_regs=N_REGS):
    """Return (ok, err, regs, covered, n_instr)."""
    regs = [None] * n_regs
    for i, v in enumerate(starts):
        if i >= n_regs:
            return False, "too many starting values", None, None, 0
        regs[i] = int(v)
    covered = set(v for v in regs if v is not None)
    for step, ins in enumerate(program):
        if not (isinstance(ins, list) and len(ins) == 4):
            return False, f"instr {step} malformed: {ins!r}", None, None, 0
        op, i, j, d = ins
        if op not in ("+", "-", "*", "/"):
            return False, f"instr {step} bad op {op!r}", None, None, 0
        for idx, nm in ((i, "i"), (j, "j"), (d, "d")):
            if not isinstance(idx, int) or not (0 <= idx < n_regs):
                return False, f"instr {step} bad register {nm}={idx!r}", None, None, 0
        a, b = regs[i], regs[j]
        if a is None or b is None:
            return False, f"instr {step} undefined source regs ({i},{j})", None, None, 0
        if op == "+":
            r = a + b
        elif op == "-":
            if a <= b:
                return False, f"instr {step} subtraction not positive ({a}-{b})", None, None, 0
            r = a - b
        elif op == "*":
            r = a * b
        else:
            if b == 0 or a % b != 0:
                return False, f"instr {step} division not exact ({a}/{b})", None, None, 0
            r = a // b
        if r <= 0:
            return False, f"instr {step} result not positive", None, None, 0
        if r > value_limit:
            return False, f"instr {step} result {r} > limit {value_limit}", None, None, 0
        regs[d] = r
        covered.add(r)
    return True, None, regs, covered, len(program)


def check_puzzle(program, puzzle):
    ok, err, regs, covered, n = simulate(program, puzzle["starting_values"], puzzle["value_limit"])
    if not ok:
        return False, err
    missing = set(puzzle["targets"]) - covered
    if missing:
        return False, f"missing {len(missing)} targets e.g. {sorted(missing)[:5]}"
    return True, None


def score(programs, puzzles):
    """programs: dict puzzle_id -> program; returns total instructions or raises."""
    total = 0
    for p in puzzles:
        prog = programs[p["id"]]
        ok, err = check_puzzle(prog, p)
        if not ok:
            raise ValueError(f"{p['id']}: {err}")
        total += len(prog)
    return total


def load_puzzles(path):
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out.append({
                "id": row["id"],
                "starting_values": json.loads(row["starting_values"]),
                "targets": json.loads(row["targets"]),
                "value_limit": int(row["value_limit"]),
                "registers": int(row.get("registers") or N_REGS),
            })
    return out


def load_submission(path):
    progs = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            progs[row["id"]] = json.loads(row["program"])
    return progs


def write_submission(path, programs, ids):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "program"])
        for pid in ids:
            w.writerow([pid, json.dumps(programs[pid], separators=(",", ":"))])


def prune_program(program, puzzle):
    """Drop instructions that contribute nothing to covering targets.

    Backward pass over values: an instruction is useful if its result is a
    still-needed target, or if its result is read by a later useful instruction.
    """
    starts = [int(v) for v in puzzle["starting_values"]]
    limit = puzzle["value_limit"]
    regs = [None] * N_REGS
    for i, v in enumerate(starts):
        regs[i] = v
    timeline = []  # per instr: (dest_value, (val_i, val_j))
    for ins in program:
        op, i, j, d = ins
        a, b = regs[i], regs[j]
        timeline.append((None if a is None or b is None else None, None))
        # compute result
        if a is None or b is None:
            return program  # invalid, don't touch
        if op == "+":
            r = a + b
        elif op == "-":
            if a <= b:
                return program
            r = a - b
        elif op == "*":
            r = a * b
        else:
            if b == 0 or a % b:
                return program
            r = a // b
        if r <= 0 or r > limit:
            return program
        timeline[-1] = (r, (a, b))
        regs[d] = r

    needed = set(puzzle["targets"]) - set(starts)
    keep = [False] * len(program)
    for idx in range(len(program) - 1, -1, -1):
        r, src = timeline[idx]
        if r is None:
            continue
        if r in needed:
            keep[idx] = True
            needed.discard(r)
            needed.update(src)
    kept = [ins for ins, k in zip(program, keep) if k]
    return kept
