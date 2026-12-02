#!/usr/bin/env python3
"""PR auto-review: run the repository guards plus scope/schema checks and emit a verdict.

Environment:
    BASE_REF   base branch name (default: main)
    PR_AUTHOR  pull request author login (used for scope checks)

Outputs (in repo root):
    review_body.md   markdown review text (posted by the workflow)
    verdict.txt      "approve" or "request_changes"
"""
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REQUIRED_RESULTS_KEYS = (
    "task", "solver", "changed", "base_total", "invalid", "gate_passed", "conclusion",
)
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
    problems = []
    warnings = []

    # 1) repository guards (same checks as .github/workflows/guards.yml)
    for mode in ("submission", "provenance", "secrets"):
        rc, out = run([sys.executable, "tools/ci_checks.py", mode, "--repo", "."])
        if rc != 0:
            problems.append(f"仓库守卫 `{mode}` 未通过：\n```\n{out[-1500:]}\n```")

    # 2) forbidden artifacts
    for f in files:
        p = pathlib.Path(f)
        if p.suffix.lower() in FORBIDDEN_EXT:
            problems.append(f"禁止提交的产物文件：`{f}`")
        if p.name in FORBIDDEN_NAMES:
            problems.append(f"禁止提交的凭据/密钥文件：`{f}`")

    # 3) experiments: REPORT.md + results.json schema
    exp_dirs = sorted({f.split("/")[1] for f in files
                       if f.startswith("experiments/") and f.count("/") >= 2})
    for name in exp_dirs:
        d = ROOT / "experiments" / name
        rep = d / "REPORT.md"
        if not rep.exists():
            problems.append(f"`experiments/{name}/` 缺少 `REPORT.md`（AGENTS.md 要求必填）")
        else:
            txt = rep.read_text(encoding="utf-8", errors="replace")
            if len(txt) < 800:
                warnings.append(f"`experiments/{name}/REPORT.md` 偏短（{len(txt)} 字符），确认包含完整证据")
            for section in ("结果", "复现"):
                if section not in txt:
                    warnings.append(f"`experiments/{name}/REPORT.md` 未找到「{section}」相关内容")
        res = d / "results.json"
        if not res.exists():
            problems.append(f"`experiments/{name}/` 缺少 `results.json`（RESULTS_SCHEMA.md 要求）")
        else:
            try:
                data = json.loads(res.read_text(encoding="utf-8"))
            except Exception as exc:
                problems.append(f"`experiments/{name}/results.json` 不是合法 JSON：{exc}")
            else:
                missing = [k for k in REQUIRED_RESULTS_KEYS if k not in data]
                if missing:
                    problems.append(f"`experiments/{name}/results.json` 缺少字段 {missing}")
                if data.get("invalid", 0) not in (0, None):
                    problems.append(f"`experiments/{name}/results.json` 的 `invalid` 不为 0")
                if not isinstance(data.get("changed"), list):
                    problems.append(f"`experiments/{name}/results.json` 的 `changed` 必须是数组")
                if data.get("gate_passed") is True and data.get("invalid") not in (0, None):
                    problems.append(f"`experiments/{name}/results.json` 声称通过但 invalid 非 0")

    # 4) scope: non-maintainers may not touch shared/protected paths
    if author and author != MAINTAINER:
        for f in files:
            if f.startswith(PROTECTED_PREFIX) or f in PROTECTED_FILES:
                problems.append(f"越权修改 `{f}`（该路径仅维护者或 Curator 可改）")

    # 5) PR body quality (warning only; the workflow may not pass it)
    body_path = os.environ.get("PR_BODY_FILE", "").strip()
    if body_path:
        body_file = pathlib.Path(body_path)
        if body_file.is_file():
            body = body_file.read_text(encoding="utf-8", errors="replace")
            if "##" not in body:
                warnings.append("PR 描述缺少分节标题（建议按模板四栏填写）")

    lines = ["## 自动评审结果", ""]
    if problems:
        lines += [f"**结论：request changes**（{len(problems)} 个阻塞项）", ""]
        lines += [f"### 阻塞项 {i + 1}\n{p}\n" for i, p in enumerate(problems)]
    else:
        lines += ["**结论：approve** —— 守卫与范围检查全部通过", ""]
    if warnings:
        lines += ["### 建议（不阻塞）"] + [f"- {w}" for w in warnings]
    if not problems and not warnings:
        lines += ["无问题。"]
    lines += ["", "---", f"_自动评审 · 作者 `{author or '?'}` · 变更文件 {len(files)} 个_"]

    (ROOT / "review_body.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ROOT / "verdict.txt").write_text("request_changes" if problems else "approve",
                                      encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
