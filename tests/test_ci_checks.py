"""CI guards must fail on inconsistent MANIFEST and on experiments without REPORT.md."""
import csv
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import ci_checks  # noqa: E402


def make_repo(tmp_path, manifest_md5=None):
    best = tmp_path / "best"
    best.mkdir(parents=True)
    csv_path = best / "submission_best.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "program"])
        for i in range(1000):
            w.writerow([f"p{i}", json.dumps([["+", 0, 0, 0]])])
    text = csv_path.read_text(encoding="utf-8")
    md5 = manifest_md5 or hashlib.md5(text.encode()).hexdigest()
    (best / "MANIFEST.md").write_text(
        f"md5: {md5}\ntotal: 1000\nrows: 1000\n", encoding="utf-8")
    return tmp_path


def test_submission_guard_ok(tmp_path):
    repo = make_repo(tmp_path)
    assert ci_checks.check_submission(repo) == 0


def test_submission_guard_md5_mismatch(tmp_path):
    repo = make_repo(tmp_path, manifest_md5="deadbeef")
    assert ci_checks.check_submission(repo) == 1


def test_provenance_requires_report(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "experiments" / "demo").mkdir(parents=True)
    assert ci_checks.check_provenance(repo) == 1
    (repo / "experiments" / "demo" / "REPORT.md").write_text("# demo\n", encoding="utf-8")
    assert ci_checks.check_provenance(repo) == 0
