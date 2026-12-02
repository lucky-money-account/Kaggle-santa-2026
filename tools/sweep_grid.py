"""LNS5 config grid: breadth around cap 11 with 22-32 tiles (the v18 sweet spot).

Per the exp_lns5 interim: do not sweep ntile beyond the planner's effective tile
budget (~18-32 usable), do not sweep the joint tile+power closure (dead end), and
prefer breadth — every distinct config adds a few puzzles to the merged minimum.

Usage:
    python sweep_grid5.py --n 480 --out cfgs5.jsonl
"""
import argparse
import json
import pathlib
import random

CAPS = [11, 11, 11, 11, 10, 12]
TILE_MAX = [22, 24, 26, 28, 30, 32]
SIZE_SETS = [(2,), (2,), (2, 3), (2, 3, 4)]
RESERVES = [4, 6, 8]
SEEDS = [7, 11, 17, 23, 5, 4, 2, 13, 19, 29]
ITERS = [25, 25, 40]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=480)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--out", default="cfgs5.jsonl")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    rows = []
    seen = set()
    while len(rows) < args.n:
        cap = rng.choice(CAPS)
        ntile = rng.choice(TILE_MAX)
        sizes = list(rng.choice(SIZE_SETS))
        reserve = rng.choice(RESERVES)
        seed = rng.choice(SEEDS)
        iters = rng.choice(ITERS)
        specs = [[ntile, sizes, reserve]]
        key = (cap, ntile, tuple(sizes), reserve, seed, iters)
        if key in seen:
            continue
        seen.add(key)
        rows.append({"id": f"v5{len(rows):03d}", "seed": seed, "iters": iters,
                     "cap": cap, "specs": specs})
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print(f"wrote {out} ({len(rows)} configs)")


if __name__ == "__main__":
    main()
