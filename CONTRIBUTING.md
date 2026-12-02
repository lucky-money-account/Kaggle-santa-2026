# 贡献指南（人类与 AI agent 通用）

## 流程分级（现行策略）

| 类别 | 例子 | 要求 |
|---|---|---|
| **重要更新** | 最佳分数变化（est/ 与 docs/LEDGER.md）、协议/约束文件、核心求解器（solver/）、提交操作 | **必须** 新分支 + PR + 1 人批准 + CI 绿 |
| 简单更新 | 错别字、小幅文档补充、实验报告补记、issue 标签 | 维护者可直接 push main（仍需 CI 绿） |

判断标准：会改变团队当前最佳成绩、提交内容或协作规则的是重要更新；其他都算简单更新。

## 标准工作流（必须）

`ash
git checkout main && git pull
git checkout -b exp/<你的名字>/<主题>
# ... 写代码/文档 ...
git add -A && git commit -m "[exp] 一句话描述"
git push -u origin HEAD
gh pr create --fill --base main
# 等 CI 三个检查变绿 + 另一个人 Approve，再合并
`

**禁止直接 push main**；合并后删除远端分支；PR 描述必须填满模板四栏。

## 分支模型

| 分支 | 用途 | 谁能推 |
|---|---|---|
| `main` | 唯一可发布状态 | 仅通过 PR + 合并队列 |
| `exp/<name>/<topic>` | 实验（如 `exp/lns9/free-pricing`） | 该实验 owner |
| `docs/<topic>` | 文档、账本、负面结果 | Curator |
| `ops/<topic>` | server 脚本、CI、工具 | Promoter/运维 |

分支生命周期不超过 3 天；超过就拆小或封存（写进负面结果）。

## PR 规则

1. 一个 PR 只做一件事；标题格式 `[exp|docs|ops] 一句话描述`
2. 必须填满 PR 模板的四个栏目：基线 / 结果 / 校验 / 无效或负面结论
3. 改动范围：只能改自己 `CODEOWNERS` 的目录；共享文件（`docs/LEDGER.md`、`docs/NEGATIVE_RESULTS.md`、`tools/`、`solver/`）的改动需要 owner 评审
4. CI 必须全绿（提交完整性、溯源审计、密钥扫描）
5. 同一人/agent 同时最多 1 个 open PR

## 晋级与提交

- 实验晋级门槛、服务器 sweep 规则、提交流程见 [`docs/PROTOCOL.md`](docs/PROTOCOL.md)
- **只有 `best/submission_best.csv` 可以提交 Kaggle**，且必须由人工在提交 PR 中批准
- 直接向 Kaggle 提交实验阶段文件是明确禁止的（浪费每日提交配额）

## 代码规范

- 实验代码必须自包含：`experiments/<name>/` 下可独立复现，不修改其他实验目录
- 共享逻辑放 `solver/` 或 `tools/`，通过 PR 引入，附单元测试或校验脚本
- 所有程序产物必须经过 `solver.simulate` 全量校验（1000/1000、48 寄存器、正整数、≤ limit、目标全覆盖）
- 禁止提交：数据文件（`data/`）、sweep 原始 jsonl、日志、密钥、SSH 配置

## 沟通

- 任务认领与状态交接见 [docs/AGENT_HANDOFF.md](docs/AGENT_HANDOFF.md)；团队当前状态见 [docs/STATE.md](docs/STATE.md)

- 一个探索方向一个 issue（`explore` 标签），状态变更写 issue 评论，不在 PR 里讨论方向
- 负面结论必须写进 `docs/NEGATIVE_RESULTS.md` 并附证据链接，否则视为未完成
- 每周一次 review：更新 `docs/LEDGER.md`、`docs/ROADMAP.md`，封存无效方向
