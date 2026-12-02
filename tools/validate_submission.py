#!/usr/bin/env python3
"""全量校验一个提交 CSV：1000 行、0 无效、总分、md5（可选与 MANIFEST 对比）。

用法：
    python tools/validate_submission.py --submission best/submission_best.csv --data data/puzzles.csv
"""
import argparse
import csv
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "solver"))

from solver import load_puzzles, simulate  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--submission", required=True)
    ap.add_argument("--data", default=str(ROOT / "data" / "puzzles.csv"))
    ap.add_argument("--expect-total", type=int, default=0)
    args = ap.parse_args()
    sub = pathlib.Path(args.submission)
    data = pathlib.Path(args.data)
    if not data.exists():
        print(f"缺少数据文件 {data}（见 data/README.md）")
        return 1
    puzzles = {p["id"]: p for p in load_puzzles(str(data))}
    rows = list(csv.DictReader(open(sub, newline="", encoding="utf-8")))
    bad = 0
    total = 0
    for r in rows:
        try:
            prog = json.loads(r["program"])
        except Exception:
            bad += 1
            continue
        p = puzzles.get(r["id"])
        if p is None:
            print(f"未知题目 id: {r['id']}")
            bad += 1
            continue
        starts = [int(s) for s in p["starting_values"]]
        targets = set(int(t) for t in p["targets"])
        ok, err, regs, covered, n = simulate(prog, starts, p["value_limit"])
        if not ok or not targets <= covered:
            bad += 1
        total += len(prog)
    md5 = hashlib.md5(sub.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
    print(f"rows={len(rows)} invalid={bad} total={total} md5={md5} bytes={sub.stat().st_size}")
    if len(rows) != 1000:
        print("FAIL: 行数不是 1000")
        return 1
    if bad:
        print("FAIL: 存在无效程序")
        return 1
    if args.expect_total and args.expect_total != total:
        print(f"FAIL: 总分 {total} != 期望 {args.expect_total}")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
