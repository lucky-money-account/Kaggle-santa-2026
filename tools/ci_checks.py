#!/usr/bin/env python3
"""CI 守卫检查（GitHub Actions 调用）。

用法：
    python tools/ci_checks.py submission --repo .
    python tools/ci_checks.py provenance --repo .
    python tools/ci_checks.py secrets --repo .
"""
import argparse
import csv
import hashlib
import json
import pathlib
import re
import sys

MANIFEST_KEYS = ("md5", "total", "rows")


def parse_manifest(path: pathlib.Path):
    out = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([a-z0-9_]+)\s*:\s*(\S+)\s*$", line)
        if m and m.group(1) in MANIFEST_KEYS:
            out[m.group(1)] = m.group(2)
    return out


def check_submission(repo: pathlib.Path) -> int:
    sub = repo / "best" / "submission_best.csv"
    if not sub.exists():
        print("SKIP: best/submission_best.csv 不在仓库中（程序集走私有通道，见 best/MANIFEST.md）")
        return 0
    rows = list(csv.DictReader(open(sub, newline="", encoding="utf-8")))
    total = 0
    bad = 0
    for r in rows:
        try:
            total += len(json.loads(r["program"]))
        except Exception:
            bad += 1
    md5 = hashlib.md5(sub.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
    size = sub.stat().st_size
    print(f"rows={len(rows)} total={total} invalid={bad} md5={md5} bytes={size} (normalized text md5)")
    ok = True
    if bad:
        print(f"FAIL: {bad} 行无法解析")
        ok = False
    if len(rows) != 1000:
        print(f"FAIL: 行数 {len(rows)} != 1000")
        ok = False
    man = parse_manifest(repo / "best" / "MANIFEST.md")
    for key, val in (("md5", md5), ("total", str(total)), ("rows", str(len(rows)))):
        want = man.get(key)
        if want and want != val:
            print(f"FAIL: {key} 与 MANIFEST 不一致（{want} != {val}）")
            ok = False
    return 0 if ok else 1


FORBIDDEN_PATTERNS = [
    (r"kaggle\.com/code/", "引用了他人的 Kaggle notebook 链接"),
    (r"colab\.research\.google\.com", "引用了 Colab notebook"),
    (r"\.ipynb\b", "提交了 notebook 文件"),
    (r"\boof\b.*\.(csv|npy|parquet)", "引用了外部 OOF 文件"),
    (r"public[-_ ]notebook", "引用了公开 notebook"),
]


def check_provenance(repo: pathlib.Path) -> int:
    ok = True
    exp = repo / "experiments"
    if exp.exists():
        for d in sorted(exp.iterdir()):
            if not d.is_dir():
                continue
            if not (d / "REPORT.md").exists():
                print(f"FAIL: {d.name} 缺少 REPORT.md")
                ok = False
    bad_ext = {".ipynb", ".npy", ".parquet", ".pkl"}
    for p in repo.rglob("*"):
        if not p.is_file() or ".git" in p.parts:
            continue
        if p.suffix.lower() in bad_ext:
            print(f"FAIL: 不允许提交 {p.relative_to(repo)}")
            ok = False
        if p.stat().st_size > 20 * 1024 * 1024:
            print(f"FAIL: 文件过大 {p.relative_to(repo)}（>20MB）")
            ok = False
        if p.name == "ci_checks.py":
            continue
        if p.suffix.lower() in (".md", ".py", ".txt", ".sh", ".yml", ".yaml", ".json"):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for pat, why in FORBIDDEN_PATTERNS:
                if re.search(pat, text, re.IGNORECASE):
                    print(f"FAIL: {p.relative_to(repo)} — {why}")
                    ok = False
    return 0 if ok else 1


SECRET_PATTERNS = [
    (r"-----BEGIN (RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----", "私钥"),
    (r"github_pat_[A-Za-z0-9_]{20,}", "GitHub token"),
    (r"gh[pousr]_[A-Za-z0-9]{30,}", "GitHub token"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"KAGGLE_KEY\s*=\s*\S+", "Kaggle 密钥赋值"),
    (r"KAGGLE_USERNAME\s*=\s*\S+", "Kaggle 用户名赋值"),
    (r"ssh\s+-p\s+\d+\s+\S+@", "服务器 SSH 登录信息"),
]


def check_secrets(repo: pathlib.Path) -> int:
    ok = True
    bad_names = {"kaggle.json", "id_rsa", "id_ed25519"}
    for p in repo.rglob("*"):
        if not p.is_file() or ".git" in p.parts:
            continue
        if p.name in bad_names or p.suffix.lower() in (".pem", ".key"):
            print(f"FAIL: 凭据文件 {p.relative_to(repo)}")
            ok = False
            continue
        if p.suffix.lower() in (".md", ".py", ".txt", ".sh", ".yml", ".yaml", ".json", ".cfg", ".toml"):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for pat, why in SECRET_PATTERNS:
                if re.search(pat, text):
                    print(f"FAIL: {p.relative_to(repo)} 疑似{why}")
                    ok = False
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["submission", "provenance", "secrets"])
    ap.add_argument("--repo", default=".")
    args = ap.parse_args()
    repo = pathlib.Path(args.repo).resolve()
    fn = {"submission": check_submission, "provenance": check_provenance,
          "secrets": check_secrets}[args.mode]
    sys.exit(fn(repo))


if __name__ == "__main__":
    main()
