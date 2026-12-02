# 发布到 GitHub（已完成）

> 状态：已推送到 https://github.com/lucky-money-account/Kaggle-santa-2026（main 分支，41 个文件）。以下步骤保留作为以后迁移/重建时的参考。

仓库已在本地初始化并提交（`main` 分支，首个 commit `06efbdd`）。本机 SSH 到 GitHub 已认证（账号 `lucky-money-account`），所以**只差一个远端仓库**。

## 方式 A：网页建空仓库 + SSH 推送（最快）

1. GitHub 网页新建仓库 `kaggle-santa-2026`，**Private**，不要勾 README/LICENSE/.gitignore（本地已有）
2. 本地执行：

```bash
cd kaggle-santa-2026
git remote add origin git@github.com:lucky-money-account/kaggle-santa-2026.git
git push -u origin main
```

## 方式 B：gh CLI 登录后一键建仓

```bash
gh auth login          # GitHub.com → HTTPS → 浏览器授权
cd kaggle-santa-2026
gh repo create kaggle-santa-2026 --private --source=. --remote=origin --push
```

## 方式 C：已有仓库、用 HTTPS

```bash
cd kaggle-santa-2026
git remote add origin https://github.com/<用户名>/kaggle-santa-2026.git
git push -u origin main
```

## 推送后的仓库设置（建议立即做）

| 设置 | 路径 | 建议 |
|---|---|---|
| 分支保护 | Settings → Branches → `main` | 要求 PR、要求 CI 通过、禁止直接 push |
| 必需检查 | 同上 | 勾选 `guards / 提交完整性`、`guards / 溯源审计`、`guards / 密钥扫描` |
| 邀请成员 | Settings → Collaborators | 邀请后同步更新 `.github/CODEOWNERS` |
| 合并队列 | Settings → General → Merge queue | 勾选 `main`（可选，多人并行时有用） |
| Issue 标签 | Issues → Labels | 建 `explore`、`promote`、`verify`、`sealed`、`blocked` |

## 首次提交内容

- 完整项目架构：`docs/`（协议/账本/负面结果/路线/架构/经验）、`.github/`（CODEOWNERS、PR/issue 模板、CI 守卫）、`tools/`、`solver/`、`server/`、`experiments/`
- 已有路线：架构演进 v4→lns9（`docs/ARCHITECTURE.md`）、成绩账本（`docs/LEDGER.md`）、经验教训（`docs/LEARNING.md`）
- 最好尝试：`best/submission_best.csv`（294,901，md5 `af10dd72ecd5e3027ab4946f596051d0`）+ 三个代表性实验的求解器与报告（lns7/lns8/lns9）

## 注意

- **不要**在仓库里放 `data/`、`kaggle.json`、SSH 密钥、服务器地址（`.gitignore` 与 CI 已覆盖）
- 提交 Kaggle 只能由维护者用 `best/submission_best.csv` 人工执行
