#!/usr/bin/env python3
"""Independent submission verifier for Santa 2026 - The Elf Calculator.

Written as a separate implementation from solver/solver.py on purpose:
the point of this tool is to check submission files without trusting the
same code path that produced them (no import of solver.simulate).

Rules implemented (from the competition / docs):
- A program is a list of instructions [op, i, j, d] with op in + - * /.
  Executing an instruction sets regs[d] = regs[i] <op> regs[j].
- Registers start with the puzzle's starting_values in regs[0..k-1];
  there are 48 registers.
- Every value must be a positive integer and every intermediate result
  must be <= the puzzle's value_limit.
- Subtraction requires regs[i] > regs[j] (result stays positive);
  division must be exact.
- A target counts as produced if its value ever appears in any register
  (starting values included). A puzzle is valid only if every target is
  produced.
- Score = total number of instructions across all puzzles (lower wins).

Usage:
  python3 tools/verify_submission.py --submission best/submission_best.csv
  python3 tools/verify_submission.py --submission X.csv \
      --expect-total 294452 --expect-md5 2d4e8bea...

Data file defaults to data/puzzles.csv (override with --data).
Output lines: rows / invalid / total / md5.
Exit code: 0 when every row is valid and all given expectations hold,
1 otherwise.
"""
import argparse
import csv
import hashlib
import json
import sys

N_REGS = 48


def simulate(program, starts, value_limit, n_regs=N_REGS):
    """Return (ok, error, covered_values). Independent implementation."""
    regs = [None] * n_regs
    for k, v in enumerate(starts):
        if k >= n_regs:
            return False, "too many starting values", set()
        regs[k] = int(v)
    covered = set(v for v in regs if v is not None)
    for step, ins in enumerate(program):
        if not (isinstance(ins, list) and len(ins) == 4):
            return False, f"instr {step} malformed: {ins!r}", covered
        op, i, j, d = ins
        if op not in ("+", "-", "*", "/"):
            return False, f"instr {step} bad op {op!r}", covered
        for idx in (i, j, d):
            if not isinstance(idx, int) or not (0 <= idx < n_regs):
                return False, f"instr {step} bad register {idx!r}", covered
        a, b = regs[i], regs[j]
        if a is None or b is None:
            return False, f"instr {step} undefined source regs ({i},{j})", covered
        if op == "+":
            r = a + b
        elif op == "-":
            if a <= b:
                return False, f"instr {step} subtraction not positive ({a}-{b})", covered
            r = a - b
        elif op == "*":
            r = a * b
        else:
            if b == 0 or a % b != 0:
                return False, f"instr {step} division not exact ({a}/{b})", covered
            r = a // b
        if r <= 0:
            return False, f"instr {step} result not positive", covered
        if r > value_limit:
            return False, f"instr {step} result {r} > limit {value_limit}", covered
        regs[d] = r
        covered.add(r)
    return True, None, covered


def load_puzzles(path):
    puzzles = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            puzzles[row["id"]] = (
                json.loads(row["starting_values"]),
                json.loads(row["targets"]),
                int(row["value_limit"]),
                int(row.get("registers") or N_REGS),
            )
    return puzzles


def main(argv=None):
    ap = argparse.ArgumentParser(description="Independent Santa 2026 submission verifier")
    ap.add_argument("--submission", required=True, help="submission CSV to verify")
    ap.add_argument("--data", default="data/puzzles.csv", help="puzzles CSV (default: data/puzzles.csv)")
    ap.add_argument("--expect-md5", default=None, help="fail unless the file md5 equals this value")
    ap.add_argument("--expect-total", type=int, default=None, help="fail unless total instructions equal this value")
    args = ap.parse_args(argv)

    with open(args.submission, "rb") as f:
        md5 = hashlib.md5(f.read()).hexdigest()

    puzzles = load_puzzles(args.data)
    rows = 0
    invalid = 0
    total = 0
    errors = []
    seen = set()
    with open(args.submission, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows += 1
            pid = row["id"]
            seen.add(pid)
            if pid not in puzzles:
                invalid += 1
                errors.append(f"{pid}: id not in puzzles data")
                continue
            starts, targets, limit, n_regs = puzzles[pid]
            try:
                program = json.loads(row["program"])
            except Exception as e:
                invalid += 1
                errors.append(f"{pid}: program is not valid JSON ({e})")
                continue
            ok, err, covered = simulate(program, starts, limit, n_regs)
            if not ok:
                invalid += 1
                errors.append(f"{pid}: {err}")
                continue
            missing = set(targets) - covered
            if missing:
                invalid += 1
                errors.append(f"{pid}: missing {len(missing)} targets e.g. {sorted(missing)[:3]}")
                continue
            total += len(program)
    missing_rows = sorted(set(puzzles) - seen)
    if missing_rows:
        invalid += len(missing_rows)
        errors.append(f"{len(missing_rows)} puzzles have no submission row e.g. {missing_rows[:3]}")

    print(f"rows: {rows}")
    print(f"invalid: {invalid}")
    print(f"total: {total}")
    print(f"md5: {md5}")
    for e in errors[:20]:
        print(f"error: {e}", file=sys.stderr)

    ok = invalid == 0
    if args.expect_total is not None and args.expect_total != total:
        print(f"expect-total failed: expected {args.expect_total}, got {total}", file=sys.stderr)
        ok = False
    if args.expect_md5 is not None and args.expect_md5.lower() != md5:
        print(f"expect-md5 failed: expected {args.expect_md5.lower()}, got {md5}", file=sys.stderr)
        ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
