#!/usr/bin/env python3
"""把 GitHub 上的 ready/claimed issue 汇总成 docs/QUEUE.md（单文件任务队列）。

用法：
    python tools/gen_queue.py [--repo lucky-money-account/Kaggle-santa-2026]

需要 `gh auth login`。只读操作，不修改 issue。
"""
import argparse
import datetime
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def gh(args):
    r = subprocess.run(["gh"] + args, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"gh {' '.join(args)} failed: {r.stderr[-300:]}")
    return r.stdout


def parse_yaml_block(body):
    m = re.search(r"```yaml\n(.*?)```", body or "", re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="lucky-money-account/Kaggle-santa-2026")
    args = ap.parse_args()
    issues = json.loads(gh(["issue", "list", "-R", args.repo, "--state", "open",
                            "--limit", "100", "--json",
                            "number,title,labels,assignees,body,updatedAt"]))
    rows = []
    for it in issues:
        labels = {l["name"] for l in it["labels"]}
        status = "ready" if "ready" in labels else "claimed" if "claimed" in labels else \
                 "blocked" if "blocked" in labels else "review" if "review" in labels else "open"
        meta = parse_yaml_block(it["body"])
        owner = meta.get("owner") or ", ".join(a["login"] for a in it["assignees"]) or "—"
        rows.append({
            "number": it["number"], "title": it["title"], "status": status,
            "owner": owner, "task": meta.get("task", "—"), "deadline": meta.get("deadline", "—"),
            "updated": it["updatedAt"][:16].replace("T", " "),
        })
    rows.sort(key=lambda r: r["number"])
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# QUEUE.md — 任务队列（自动生成）",
        "",
        f"> 生成于 {now} · 由 `tools/gen_queue.py` 从 GitHub issues 汇总 · 不要手改",
        "",
        "| # | 任务 | 状态 | owner | task id | deadline | 更新 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['number']} | {r['title']} | {r['status']} | {r['owner']} | "
                     f"{r['task']} | {r['deadline']} | {r['updated']} |")
    if not rows:
        lines.append("| — | 暂无 open issue | — | — | — | — | — |")
    out = ROOT / "docs" / "QUEUE.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(rows)} issues)")


if __name__ == "__main__":
    sys.exit(main())
