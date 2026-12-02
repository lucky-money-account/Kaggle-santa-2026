"""The independent verifier must agree with solver.simulate on a tiny fixture."""
import csv
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "solver"))

from solver import simulate  # noqa: E402

PUZZLES = [
    {"id": "p1", "starting_values": [2], "targets": [4, 16], "value_limit": 64, "registers": 48},
    {"id": "p2", "starting_values": [3], "targets": [9, 81], "value_limit": 1000, "registers": 48},
]
# start 2: reg0=4, reg1=16 ; start 3: reg0=9, reg1=81  (two instructions each)
PROGRAMS = {
    "p1": [["*", 0, 0, 0], ["*", 0, 0, 1]],
    "p2": [["*", 0, 0, 0], ["*", 0, 0, 1]],
}


def write_fixture(tmp_path):
    data = tmp_path / "puzzles.csv"
    with open(data, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "starting_values", "targets", "value_limit", "registers"])
        for p in PUZZLES:
            w.writerow([p["id"], json.dumps(p["starting_values"]), json.dumps(p["targets"]),
                        p["value_limit"], p["registers"]])
    sub = tmp_path / "submission.csv"
    with open(sub, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "program"])
        for pid, prog in PROGRAMS.items():
            w.writerow([pid, json.dumps(prog)])
    return data, sub


def test_solver_agrees_with_fixture():
    for p in PUZZLES:
        ok, err, _, covered, n = simulate(PROGRAMS[p["id"]], p["starting_values"], p["value_limit"])
        assert ok, err
        assert set(p["targets"]) <= covered


def test_verifier_matches_solver(tmp_path):
    data, sub = write_fixture(tmp_path)
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "verify_submission.py"),
         "--submission", str(sub), "--data", str(data)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "rows: 2" in out
    assert "invalid: 0" in out
    assert "total: 4" in out


def test_verifier_fails_on_bad_expectation(tmp_path):
    data, sub = write_fixture(tmp_path)
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "verify_submission.py"),
         "--submission", str(sub), "--data", str(data), "--expect-total", "3"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert r.returncode != 0
