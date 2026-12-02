"""PR compliance gate (exploration-first): check compliance only, then approve.

This project is exploration-first, so the bot does NOT try to reproduce numbers.
It blocks only compliance violations and lets everything else through:
  BLOCK: repo guards fail / forbidden artifacts or credentials / out-of-scope paths
  WARN : missing REPORT.md, missing or incomplete results.json, short PR body
  PASS : approve + enable auto-merge immediately

Environment:
    BASE_REF   base branch name (default: main)
    PR_AUTHOR  pull request author login (used for scope checks)

Outputs (repo root): review_body.md, verdict.txt
"""
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REQUIRED_RESULTS_KEYS = ("task", "solver", "base_total", "invalid", "conclusion")
FORBIDDEN_EXT = {".ip" + "ynb", ".npy", ".parquet", ".pkl", ".log", ".jsonl"}
FORBIDDEN_NAMES = {"kaggle.json", "id_rsa", "id_ed25519"}
MAINTAINER = "lucky-money-account"
PROTECTED_PREFIX = ("best/", "solver/", "tools/")
PROTECTED_FILES = {"docs/STATE.md", "docs/LEDGER.md", "docs/NEGATIVE_RESULTS.md"}


def run(cmd):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def changed_files(base):
    rc, out = run(["git", "diff", "--name-only", f"origin/{base}...HEAD"])
    if rc != 0:
        rc, out = run(["git", "diff", "--name-only", f"{base}...HEAD"])
    return [line.strip() for line in out.splitlines() if line.strip()]


def main():
    base = os.environ.get("BASE_REF", "main")
    author = os.environ.get("PR_AUTHOR", "")
    files = changed_files(base)
    blockers = []
    warnings = []

    # 1) repository guards (compliance: integrity / provenance / secrets)
    for mode in ("submission", "provenance", "secrets"):
        rc, out = run([sys.executable, "tools/ci_checks.py", mode, "--repo", "."])
        if rc != 0:
            blockers.append(f"仓库守卫 `{mode}` 未通过：\n```\n{out[-1200:]}\n```")

    # 2) forbidden artifacts / credentials
    for f in files:
        p = pathlib.Path(f)
        if p.suffix.lower() in FORBIDDEN_EXT:
            blockers.append(f"禁止提交的产物文件：`{f}`")
        if p.name in FORBIDDEN_NAMES or p.suffix.lower() in (".pem", ".key"):
            blockers.append(f"禁止提交的凭据/密钥文件：`{f}`")

    # 3) scope guard: non-maintainers may not touch shared/protected paths.
    #    Exception: they MAY add new files under tools/ (tasks often need new tooling,
    #    e.g. issue #16 asked for tools/verify_submission.py); modifying existing tools
    #    is still blocked because the guards execute from the PR branch.
    if author and author != MAINTAINER:
        for f in files:
            if f in PROTECTED_FILES or f.startswith("best/") or f.startswith("solver/"):
                blockers.append(f"越权修改 `{f}`（该路径仅维护者或 Curator 可改）")
            elif f.startswith("tools/"):
                rc, _ = run(["git", "cat-file", "-e", f"origin/{base}:{f}"])
                if rc == 0:
                    blockers.append(f"越权修改已存在的工具 `{f}`（非维护者只能新增工具文件）")
                else:
                    warnings.append(f"新增工具文件 `{f}`（允许，合并后由维护者检查是否接入 CI）")

    # 4) exploration deliverables: WARN only, never block a PR
    exp_dirs = sorted({f.split("/")[1] for f in files
                       if f.startswith("experiments/") and f.count("/") >= 2})
    for name in exp_dirs:
        d = ROOT / "experiments" / name
        if not (d / "REPORT.md").exists():
            warnings.append(f"`experiments/{name}/` 没有 REPORT.md（探索期可后补）")
        res = d / "results.json"
        if not res.exists():
            warnings.append(f"`experiments/{name}/` 没有 results.json（探索期可后补）")
        else:
            try:
                data = json.loads(res.read_text(encoding="utf-8"))
            except Exception as exc:
                warnings.append(f"`experiments/{name}/results.json` 解析失败：{exc}")
            else:
                missing = [k for k in REQUIRED_RESULTS_KEYS if k not in data]
                if missing:
                    warnings.append(f"`experiments/{name}/results.json` 缺少字段 {missing}")

    body_path = os.environ.get("PR_BODY_FILE", "").strip()
    if body_path:
        body_file = pathlib.Path(body_path)
        if body_file.is_file():
            body = body_file.read_text(encoding="utf-8", errors="replace")
            if len(body.strip()) < 80:
                warnings.append("PR 描述偏短，建议写清改了什么、验证数字（不阻塞）")

    lines = ["## 自动合规检查", ""]
    if blockers:
        lines += [f"**结论：request changes**（{len(blockers)} 个合规问题）", ""]
        lines += [f"### 合规问题 {i + 1}\n{b}\n" for i, b in enumerate(blockers)]
    else:
        lines += ["**结论：approve（合规通过）** —— 本项目探索优先，不做数值复现测试", ""]
    if warnings:
        lines += ["### 建议（不阻塞）"] + [f"- {w}" for w in warnings]
    if not blockers and not warnings:
        lines += ["无问题。"]
    lines += ["", "---", f"_合规门禁 · 作者 `{author or '?'}` · 变更文件 {len(files)} 个_"]

    (ROOT / "review_body.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ROOT / "verdict.txt").write_text("request_changes" if blockers else "approve",
                                      encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
