# STATE.md — 团队状态（唯一入口）

> 更新于 **2026-12-02 19:30 CST** · 维护者：`@lucky-money-account`（单写者）
> 每个 agent 会话开始时先读本文件，再读 [`AGENT_HANDOFF.md`](AGENT_HANDOFF.md)。本文件只由维护者/Curator 更新，其他 agent 只读。

## 当前最佳

| 项 | 值 |
|---|---|
| 本地程序库 | **294,452**（`best/submission_best.csv`，md5 `2d4e8bead35fa2215065338352137e60`，PR #3 已合并） |
| LB 最佳提交 | **295,181**（v27，ref 59243781，2026-12-02） |
| 下一提交阈值 | ≤ **294,181**（比 LB 再降 1,000 才提交；当前差 271） |
| 提交配额 | 100 次/天，今日已用 7 次 |

## 团队成员

| 成员 | 角色 | 权限 | 备注 |
|---|---|---|---|
| `@lucky-money-account` | 维护者 / 服务器运维 / 提交 | admin | 本会话 lead；PR 自批授权（2026-12-02） |
| `@Qiulin087` | 实验目录 owner（`experiments/`） | write | 认领 `ready` 任务；PR 自动审批已配置 |
| `@小九`（Muse agent） | 新入队：本地实验 / 推分支 / 开 PR | 待接入 | 需要维护者安装并授权 Muse GitHub App，或邀请其 GitHub 账号为 collaborator（write） |

> 小九的接入方式（二选一）：
> 1. **Muse GitHub App**：由仓库 owner 在浏览器完成安装/授权（Settings → Applications → Muse → Configure → 选择 `Kaggle-santa-2026`），权限最小集合：Contents R/W、Pull requests R/W、Issues R/W（不要给 admin）。
> 2. **Collaborator**：把 小九 的 GitHub 账号加到仓库（write 权限），用其自身 token 推送分支、开 PR。
>
> 接入后告知维护者其 GitHub login（或 app bot login，如 `muse[bot]`），以扩展自动审批规则。

## 正在跑 / 排队（服务器 20 vCPU，仅 lead 运维）

| 任务 | 状态 | 预计完成 |
|---|---|---|
| night3 批次 B：500 个 lns7q 配置 | 约 430/500 | 20:00 |
| night6：320 个配置 × 4 个 lns11 变体（NODE_TRY=1 / EDISC=130/160/200） | 排队（night3 结束后自动启动） | 22:30 |
| 本地 watcher（自动下载 + 合并 + 校验，不提交） | 运行中 | 随上表 |

> night5（lns9q 500 配置）已取消：lns9 已被 lns11 取代，算力改投 night6。

## 待办队列（按顺序）

1. **night3 合并**：结果并入库
2. **night6 合并**：lns11 变体结果并入库；若 ≤294,181 则更新 `best/` + `LEDGER.md` → 维护者提交 Kaggle
3. **按「胜出题数」筛配置**（lns11 新结论：合并程序库应按 win count 而非 raw 总分排序；`EDISC=130` 尚未全量测）
4. **下一个结构性方向**：见 [`ROADMAP.md`](ROADMAP.md)

## 开放 PR（待批准）

| PR | 内容 | 状态 |
|---|---|---|
| [#3](https://github.com/lucky-money-account/Kaggle-santa-2026/pull/3) | best/ 更新到 294,452 + experiments/lns10、lns11 交接 | CI 绿，待 Qiulin087 批准 |

## 最近封存方向

见 [`NEGATIVE_RESULTS.md`](NEGATIVE_RESULTS.md)（15 条，含证据）。开工前先扫一遍，避免重复劳动。

## 环境与约定

- 服务器访问凭据只在维护者本地（`SECURITY.md`），不入库
- 服务器任务必须串行排队；单个 sweep ≤500 配置
- 提交 Kaggle **只能**由维护者用 `best/submission_best.csv` 执行
- PR 审批：Qiulin087 不可用时维护者可自批合并（用户 2026-12-02 授权，见 `AGENT_HANDOFF.md`）
- 数据（`data/puzzles.csv`）不入库，各自下载
