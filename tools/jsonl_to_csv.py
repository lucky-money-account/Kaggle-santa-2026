#!/usr/bin/env python3
"""把 sweep 产出的多个 jsonl（每个配置一个）逐题取最短程序，写成提交 CSV。

用法：
    python tools/jsonl_to_csv.py --out candidate.csv sweep_out/*.jsonl
"""
import argparse
import json
import pathlib
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()
    best = {}
    for f in args.files:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                    pid, prog = r["id"], r["prog"]
                except Exception:
                    continue
                if pid not in best or len(prog) < len(best[pid]):
                    best[pid] = prog
    out = pathlib.Path(args.out)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        import csv
        w = csv.writer(fh)
        w.writerow(["id", "program"])
        for pid in sorted(best):
            w.writerow([pid, json.dumps(best[pid], separators=(",", ":"))])
    print(f"wrote {out} ({len(best)} puzzles)")
    return 0 if len(best) == 1000 else 1


if __name__ == "__main__":
    sys.exit(main())
