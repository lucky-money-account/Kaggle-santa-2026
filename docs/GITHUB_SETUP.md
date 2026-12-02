# GITHUB_SETUP.md — 仓库初始化设置（gh CLI）

> 需要 `gh auth login` 一次（仓库 admin 权限）。以下命令在仓库根目录执行。
> 如果使用 fine-grained PAT，权限见 `docs/PUBLISH.md`；此处的操作需要 `Administration: Read and write`。

```bash
REPO=lucky-money-account/Kaggle-santa-2026
```

## 0. 计划限制（重要）

**私有仓库的分支保护 / rulesets 需要 GitHub Pro（约 /月）或组织计划**，免费个人账号的私有仓库会返回 403。三个选项：

1. 升级 GitHub Pro：最省事，开启后直接跑下面的命令
2. 把仓库改成 public：免费可用，但会公开全部策略与代码（比赛允许公开代码，但等于把方案送给对手）
3. 保持私有并接受软约束：CI 仍会跑、PR 模板仍在、CODEOWNERS 仍可评审，但 GitHub 不会阻止直接 push。此时靠 CONTRIBUTING.md 的约定 + 合并前人工确认 CI 绿

本仓库当前选择：**已切换为 public**，分支保护已启用（见下）。

> 注意：仓库公开后，原始程序集 est/submission_best.csv 已从 git 历史中移除（防止其他队伍直接拿去提交）。程序文件在成员本地 / 服务器上，通过私有渠道同步；est/MANIFEST.md 只保留 md5 与总分。

## 1. 分支保护（main）

```bash
gh api -X PUT "repos/$REPO/branches/main/protection" \
  --input tools/github_protection.json
```

保护内容：必须走 PR、至少 1 个批准、三个 CI 检查必须通过、禁止强推/删分支、要求对话解决。

查看：

```bash
gh api "repos/$REPO/branches/main/protection"
```

## 2. 标签（issue 状态机）

```bash
gh label create explore --color 0e8a16 --description "探索中的方向"
gh label create promote --color 1d76db --description "待服务器放大"
gh label create verify  --color fbca04 --description "待独立验证"
gh label create sealed  --color 6e7781 --description "已封存（负面结果）"
gh label create blocked --color d93f0b --description "被阻塞"
```

## 3. 邀请成员

```bash
gh api -X PUT "repos/$REPO/collaborators/<用户名>" -F permission=push
```

邀请后更新 `.github/CODEOWNERS` 的目录归属。

## 4. 可选：合并队列

网页 Settings → General → Merge queue → 勾选 `main`（多人并行时有用，单人开发可跳过）。

## 5. 验证

```bash
gh repo view "$REPO" --json visibility,defaultBranchRef
gh run list -R "$REPO" --limit 5      # guards 三个 job 应为 success
gh label list -R "$REPO"
```

## 备注

- CI 的检查名就是 job 名：`提交完整性`、`溯源审计`、`密钥扫描`
- `best/submission_best.csv` 的 md5 是**规范化文本**（LF）计算的，避免 Windows CRLF 检出导致误报
