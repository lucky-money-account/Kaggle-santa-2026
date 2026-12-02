"""Run one LNS config over all scored puzzles and write per-puzzle programs.

Supports both solver generations:
    --solver lns9   (experiments/lns9/lns9_solver.py)

Configs come either from sweep_grid.GRID (default) or from a JSONL file (--cfg-file).

Usage:
    python sweep_worker.py --ids c01,c02 --out-dir sweep_out
    python tools/sweep_worker.py --solver lns9 --cfg-file cfgs.jsonl --ids c001 --out-dir sweep_out
"""
import argparse
import importlib
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / solver))
sys.path.insert(0, str(HERE))

from solver import load_puzzles, simulate          # noqa: E402

try:
    from sweep_grid import GRID
except Exception:
    GRID = []


def load_solver(name):
    sys.path.insert(0, str(ROOT / f"exp_{name}"))
    return importlib.import_module(f"{name}_solver")


def spec_tuple(specs):
    out = []
    for s in specs:
        mt, sizes = int(s[0]), frozenset(int(x) for x in s[1])
        if len(s) > 2:
            out.append((mt, sizes, int(s[2])))
        else:
            out.append((mt, sizes))
    return tuple(out)


def load_grid(cfg_file):
    if cfg_file:
        rows = []
        with open(cfg_file, encoding="utf-8") as fh:
            for line in fh:
                try:
                    rows.append(json.loads(line))
                except Exception:
                    continue
        return {r["id"]: r for r in rows}
    return {g["id"]: g for g in GRID}


def solve(L, p, cfgs):
    try:
        return L.solve_puzzle(p, cfgs=cfgs)
    except TypeError:
        return L.solve_puzzle(p, cfgs=cfgs, keep_progs=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="all")
    ap.add_argument("--out-dir", default="sweep_out")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--cfg-file", default=None)
    ap.add_argument("--solver", default="lns4")
    args = ap.parse_args()
    L = load_solver(args.solver)
    grid = load_grid(args.cfg_file)
    ids = list(grid.keys()) if args.ids == "all" else args.ids.split(",")
    puzzles = load_puzzles(ROOT / "data" / "puzzles.csv")
    if args.limit:
        puzzles = puzzles[: args.limit]
    outdir = pathlib.Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    for cid in ids:
        g = grid.get(cid)
        if g is None:
            print(f"WARN unknown config {cid}", flush=True)
            continue
        cfgs = [(g["seed"], g["iters"], g["cap"], spec_tuple(g["specs"]))]
        out = outdir / f"{cid}.jsonl"
        t0 = time.time()
        total = 0
        ok = 0
        with open(out, "w", encoding="utf-8") as fh:
            for i, p in enumerate(puzzles):
                prog, info = solve(L, p, cfgs)
                if prog is not None:
                    starts = [int(s) for s in p["starting_values"]]
                    lim = p["value_limit"]
                    T = set(int(t) for t in p["targets"])
                    vok, err, regs, cov, n = simulate(prog, starts, lim)
                    if vok and T <= cov:
                        fh.write(json.dumps({"id": p["id"], "n": len(prog), "prog": prog}) + "\n")
                        total += len(prog)
                        ok += 1
                if (i + 1) % 250 == 0:
                    print(f"  {cid} {i+1}/{len(puzzles)} total={total} ok={ok}", flush=True)
        print(f"DONE {cid}: ok={ok}/{len(puzzles)} total={total} "
              f"({time.time()-t0:.0f}s) -> {out}", flush=True)


if __name__ == "__main__":
    main()
