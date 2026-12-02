# AGENT_HANDOFF.md — 智能体交接协议

> 目标：任何 agent（本地探索、服务器运维、评审）在**不读聊天记录**的情况下，能知道现在该做什么、怎么做、做完怎么交接。

## 新成员接入（2026-12-02：小九 / Muse agent）

- 新 agent 入队先读 `STATE.md` 的「团队成员」表，确认自己的权限范围
- 需要直接推分支/开 PR 的 agent：由维护者安装对应的 GitHub App 或邀请为 collaborator（write）
- 接入后把 login 告诉维护者，加入 `.github/workflows/auto-approve-qiulin.yml` 的自动审批名单

## 会话启动清单（按顺序）

1. 读 [`STATE.md`](STATE.md) —— 当前最佳、正在跑的任务、待办队列（带时间戳）
2. 读 [`NEGATIVE_RESULTS.md`](NEGATIVE_RESULTS.md) —— 别重复已封存的方向
3. 找一个可认领的任务：`gh issue list --label ready -R lucky-money-account/Kaggle-santa-2026`
4. 读任务 issue 的 YAML 块，按 `scope` 建分支，开始工作
5. 读完 [`AGENTS.md`](AGENTS.md) 的红线（不抄袭 / 不提交 / 不碰凭据 / 诚实汇报）

## 任务认领

```bash
gh issue edit <编号> --add-label claimed --remove-label ready -R <repo>
gh issue comment <编号> --body "/claim <你的标识> <预计完成时间>" -R <repo>
```

同一任务只有一个 owner。超过 `deadline` 未交付时，其他 agent 可以接手并在 issue 里说明。

## 任务格式（issue 正文开头的 YAML）

```yaml
task: exp-lns11
owner: qiulin
branch: exp/qiulin/non-target-overhead
scope: experiments/lns11/
base: best/submission_best.csv
gate: scored50 >= 0.2% and practice_regression <= 0.3%
artifact: experiments/lns11/REPORT.md + experiments/lns11/results.json
deadline: 2026-12-02T21:00+08:00
```

- `scope` 之外不写文件（共享文件走 PR 评审）
- `gate` 是晋级条件，必须逐项验证
- `artifact` 是交付物，两个文件缺一不可

## 交付物

每个实验目录必须产出：

| 文件 | 读者 | 内容 |
|---|---|---|
| `REPORT.md` | 人 | 基线 / 结果 / 校验 / 无效结论 / 复现命令 / 剩余空间 |
| `results.json` | 机器 | 固定 schema，见 [`RESULTS_SCHEMA.md`](RESULTS_SCHEMA.md) |

然后开 PR（重要更新）或直接 push（简单更新），PR 描述按模板四栏填写并引用 `results.json`。

## PR 审批与合并（2026-12-02 授权更新）

- 常规：重要更新走分支 + PR，需 1 人批准（不能自批）；简单文档更新可直接推 main
- **例外（用户于 2026-12-02 明确授权）**：当 `@Qiulin087` 不在线/未响应时，维护者 `@lucky-money-account` 可**自批并合并**自己的 PR；合并前必须：
  1. CI 三项（提交完整性 / 溯源审计 / 密钥扫描）全绿
  2. 在 PR 评论留一行：`self-approve: <原因>（用户授权 2026-12-02）`
  3. 合并方式用 squash merge，并删除分支
- 自批只适用于维护者本人开的 PR；Qiulin087 开的 PR 仍由维护者正常审批（不算自批）。
- 任何 agent 不得合并自己没有权限的 PR。

## Qiulin087 PR 自动审批（2026-12-02 用户要求）

两条机制并行：

1. **GitHub Actions**（`.github/workflows/auto-approve-qiulin.yml`）：`pull_request_target` 触发，作者是 `Qiulin087` 时自动 approve 并开启 auto-merge（CI guards 全绿后 squash 合并）。
   - 需要在仓库 Secrets 里加 `AUTO_MERGE_TOKEN`（用户自己的 fine-grained PAT：Contents R/W + Pull requests R/W），否则用 `GITHUB_TOKEN` 审批可能不计入 required review。
   - 仓库需在 Settings → General 打开 **Allow auto-merge**。
2. **本地兜底**（`tools/autoapprove_qiulin.py`）：维护者机器上跑 `python tools/autoapprove_qiulin.py --interval 120`，用 gh owner 身份审批并用 admin 合并，适合 Actions 未配置或 PR 早于工作流建立的情况。

自动审批只作用于 `Qiulin087` 的 PR；维护者自己的 PR 仍走自批授权（`AGENT_HANDOFF.md` 上一节）。

## 状态同步规则（避免冲突）

| 文件 | 谁能写 |
|---|---|
| `docs/STATE.md` | 仅维护者/Curator（单写者） |
| `docs/NEGATIVE_RESULTS.md`、`docs/LEDGER.md` | 仅 Curator，其他 agent 提 PR |
| 自己的 `experiments/<name>/` | 该实验 owner |
| issue 标签 / assignee | 任务 owner 自己 |

禁止：多个 agent 同时改 STATE.md；用 issue 评论当任务状态；在 PR 里讨论方向。

## 阻塞处理

打 `blocked` 标签 + 在 issue 评论写清阻塞原因与需要的资源；同时更新 `STATE.md`（由维护者）或在 PR 描述中说明。

## 交接给下一个 agent 时

在 issue 评论里写三行：交付了什么（PR 链接）、验证结果（数字）、下一步建议（一句话）。不要写长文，详细内容在 REPORT/results.json 里。

## 机器可读的最小集合

一个 agent 只需要读这四个文件就能接手：

1. `docs/STATE.md`
2. `docs/NEGATIVE_RESULTS.md`
3. 自己的任务 issue（YAML + 验收标准）
4. 上一个 agent 的 `results.json`
