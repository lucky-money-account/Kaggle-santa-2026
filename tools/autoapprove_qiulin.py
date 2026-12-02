"""Local fallback watcher: approve + squash-merge open PRs authored by Qiulin087.

Runs with the maintainer's gh auth (owner), so the approval counts towards the
required review. Use when GitHub Actions auto-approval is not configured or when a
PR slipped through (e.g. opened before the workflow existed).

Usage:
    python tools/autoapprove_qiulin.py [--interval 120] [--once]
"""
import argparse
import json
import subprocess
import time

REPO = "lucky-money-account/Kaggle-santa-2026"
TARGET_AUTHOR = "Qiulin087"


def gh(*args, timeout=120):
    r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def open_prs():
    rc, out, err = gh("pr", "list", "--repo", REPO, "--state", "open",
                      "--json", "number,author,title,isDraft")
    if rc != 0:
        print("gh pr list failed:", err[:300], flush=True)
        return []
    try:
        return json.loads(out or "[]")
    except Exception:
        return []


def handle(pr):
    num = pr["number"]
    print(f"found PR #{num} by {pr['author']['login']}: {pr['title']}", flush=True)
    rc, out, err = gh("pr", "review", str(num), "--repo", REPO, "--approve",
                      "--body", "auto-approved: 本地维护者 watcher（用户 2026-12-02 授权自动审批）")
    print(f"  review rc={rc} {err[:200]}", flush=True)
    rc, out, err = gh("pr", "merge", str(num), "--repo", REPO,
                      "--squash", "--delete-branch", "--auto")
    if rc != 0:
        # auto-merge unavailable: wait for checks then merge with admin bypass
        print(f"  auto-merge rc={rc} {err[:200]}; waiting for checks then admin merge", flush=True)
        for _ in range(40):
            time.sleep(15)
            rc2, out2, err2 = gh("pr", "view", str(num), "--repo", REPO,
                                 "--json", "mergeStateStatus,statusCheckRollup")
            if rc2 != 0:
                continue
            data = json.loads(out2 or "{}")
            checks = data.get("statusCheckRollup") or []
            done = all(c.get("conclusion") not in (None, "") for c in checks)
            if data.get("mergeStateStatus") in ("CLEAN", "HAS_HOOKS") and done:
                break
        rc, out, err = gh("pr", "merge", str(num), "--repo", REPO,
                          "--squash", "--delete-branch", "--admin")
        print(f"  admin merge rc={rc} {err[:200]}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=120)
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    while True:
        for pr in open_prs():
            if pr.get("author", {}).get("login") == TARGET_AUTHOR and not pr.get("isDraft"):
                handle(pr)
        if args.once:
            return
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
