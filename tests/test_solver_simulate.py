"""Invariant tests for solver.simulate (the core rules of the puzzle)."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "solver"))

from solver import simulate  # noqa: E402


def test_simple_valid_program():
    # start 2 -> reg0 = 4, then reg1 = 4 + 4 = 8
    prog = [["*", 0, 0, 0], ["+", 0, 0, 1]]
    ok, err, regs, covered, n = simulate(prog, [2], 64)
    assert ok is True and err is None
    assert n == 2
    assert {4, 8} <= covered


def test_subtraction_must_stay_positive():
    ok, err, _, _, _ = simulate([["-", 0, 1, 2]], [2, 5], 100)
    assert ok is False and err


def test_division_must_be_exact():
    ok, err, _, _, _ = simulate([["/", 0, 1, 2]], [7, 2], 100)
    assert ok is False and err


def test_value_limit_enforced():
    ok, err, _, _, _ = simulate([["*", 0, 0, 1]], [100], 1000)  # 100*100 > 1000
    assert ok is False and err


def test_malformed_instruction_rejected():
    ok, err, _, _, _ = simulate([["*", 0, 0]], [2], 64)
    assert ok is False and err


def test_starting_values_are_covered():
    ok, _, regs, covered, n = simulate([], [3, 5], 100)
    assert ok is True and n == 0
    assert {3, 5} <= covered
