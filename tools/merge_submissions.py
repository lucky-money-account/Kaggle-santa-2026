"""Merge two or more submission CSVs, keeping the shortest *validated* program per puzzle.

Usage:
    python tools/merge_submissions.py --base best/submission_best.csv --out merged.csv cand1.csv cand2.csv

Every candidate program is re-validated with solver.simulate (48 registers, positive,
<= value_limit, all targets covered); invalid ones are ignored. Prints the final total.
"""
import argparse
import csv
import json
import pathlib
import sys
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / solver))

from solver import load_puzzles, simulate, write_submission  # noqa: E402


def load_csv(path):
    out = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                out[row["id"]] = json.loads(row["program"])
            except Exception:
                continue
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", default="submission_final.csv")
    ap.add_argument("cands", nargs="*")
    args = ap.parse_args()
    puzzles = load_puzzles(ROOT / "data" / "puzzles.csv")
    sources = [("base", load_csv(args.base))]
    for c in args.cands:
        sources.append((pathlib.Path(c).name, load_csv(c)))
    final = {}
    wins = Counter()
    total = 0
    for p in puzzles:
        pid = p["id"]
        starts = [int(s) for s in p["starting_values"]]
        limit = p["value_limit"]
        targets = set(int(t) for t in p["targets"])
        best = None
        for name, progs in sources:
            prog = progs.get(pid)
            if not prog:
                continue
            ok, err, regs, cov, n = simulate(prog, starts, limit)
            if ok and targets <= cov and (best is None or len(prog) < best[0]):
                best = (len(prog), name, prog)
        if best is None:
            print("!! no valid program for", pid)
            continue
        n, name, prog = best
        final[pid] = prog
        wins[name] += 1
        total += n
    write_submission(args.out, final, [p["id"] for p in puzzles])
    print(f"final total = {total}")
    print("wins by source:", dict(wins))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
