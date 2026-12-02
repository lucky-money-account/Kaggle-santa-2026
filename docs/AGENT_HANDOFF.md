# AGENT_HANDOFF.md — 智能体交接协议

> 目标：任何 agent（本地探索、服务器运维、评审）在**不读聊天记录**的情况下，能知道现在该做什么、怎么做、做完怎么交接。

## 新成员接入（2026-12-02：小九 / Muse agent）

- 新 agent 入队先读 `STATE.md` 的「团队成员」表，确认自己的权限范围
- 需要直接推分支/开 PR 的 agent：**推荐**给它一个独立 GitHub 账号，维护者邀请为 collaborator（write），agent 在自己环境 `gh auth login` 或用 PAT 即可写仓库
- 注意：GitHub 侧不存在「Muse GitHub App」（`github.com/apps/muse` 404）；Muse 的 GitHub 能力是 Muse 应用内的 connector，且写操作未经验证
- 接入后把 login 告诉维护者，加入 `.github/workflows/auto-approve-qiulin.yml` 的自动审批名单

## 新成员接入清单（三人协作版）

1. 被邀请为 collaborator（write）；跑 `gh auth status` 确认登录自己的账号
2. 独立 clone（不要共用别人的工作区），`git checkout -b exp/<你>/<主题>`
3. 按顺序读：`docs/STATE.md` → `docs/AGENT_HANDOFF.md` → `docs/NEGATIVE_RESULTS.md` → `docs/ROADMAP.md`
4. 在 `docs/STATE.md` 的「团队成员」表里登记（维护者更新）或在本 issue 说明自己的 GitHub 用户名与负责方向
5. 认领第一个 `ready` issue（`gh issue list --label ready`），评论 `/claim`，然后开分支实现
6. 交付：`experiments/<name>/REPORT.md` + `results.json` + PR；PR 等合规门禁与评审
7. 需要服务器算力：开 `compute` issue，由维护者排期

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

## PR 合规门禁（探索优先，仅查合规后自动批准）

本项目重心在探索，PR 不做数值复现测试。任何**非维护者**的 PR 自动触发
`.github/workflows/auto-review.yml`，只做合规检查并自动批准：

**阻塞项（request changes）**
1. 仓库守卫失败：`tools/ci_checks.py submission|provenance|secrets`
2. 禁止产物：notebook / 二进制 / 日志 / jsonl / 凭据文件
3. 越权路径：非维护者改 `best/`、`solver/`、`tools/`、`docs/STATE.md`、`docs/LEDGER.md`、`docs/NEGATIVE_RESULTS.md`

**建议项（不阻塞，只写进 review body）**
- `experiments/<name>/` 缺 `REPORT.md` 或 `results.json`（探索期可后补）
- PR 描述过短

**通过 → 自动 approve + auto-merge**（CI guards 绿后 squash 合并）。

要真正实现「无需人工」，需要在仓库 Secrets 配 `AUTO_MERGE_TOKEN`（owner 的 fine-grained PAT：Contents R/W + Pull requests R/W）；否则 approve 可能不计入 required review、也没有合并权限（退化成只留评论）。

维护者本人的 PR 不走这个工作流（GitHub 禁止自批），仍按自批授权合并。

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

## 独立复验（2026-12-02 起，issue #16 落地）

- 每次更新 `best/` 的 PR，必须附一次**独立复验**结果：用 `tools/verify_submission.py`（独立实现，不 import `solver.simulate`）对新的 `best/submission_best.csv` 全量复验，把输出的 `rows / invalid / total / md5` 写进 PR 描述。
- 复验不通过（`invalid > 0`，或 total / md5 与 PR 宣称不一致）不得合并。
- 复验记录留档在 `experiments/verify/RESULTS.md`；常设复验岗见 issue #16。
