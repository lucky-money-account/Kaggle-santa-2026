# STATE.md — 团队状态（唯一入口）

> 更新于 **2026-12-02 19:05 CST** · 维护者：`@lucky-money-account`（单写者）
> 每个 agent 会话开始时先读本文件，再读 [`AGENT_HANDOFF.md`](AGENT_HANDOFF.md)。本文件只由维护者/Curator 更新，其他 agent 只读。

## 当前最佳

| 项 | 值 |
|---|---|
| 本地程序库 | **294,901**（`best/submission_best.csv`，md5 `af10dd72ecd5e3027ab4946f596051d0`） |
| LB 最佳提交 | **295,181**（v27，ref 59243781，2026-12-02） |
| 下一提交阈值 | ≤ **294,181**（比 LB 再降 1,000 才提交） |
| 提交配额 | 100 次/天，今日已用 7 次 |

## 正在跑 / 排队（服务器 20 vCPU，仅 lead 运维）

| 任务 | 状态 | 预计完成 |
|---|---|---|
| night3 批次 B：500 个 lns7q 配置 | 396/500 | 19:45 |
| night5：500 个 lns9q 配置 | 排队 | 21:40 |
| 本地 watcher（自动下载 + 合并 + 校验，不提交） | 运行中 | 随上表 |

## 待办队列（按顺序）

1. **night3 合并**：结果 ≤294,181 则开 PR 更新 `best/` + `LEDGER.md` → 维护者提交 Kaggle（重要更新走 PR）
2. **lns11 探索**：非目标阶段开销（约 25% 指令），本地，出结果按门槛晋级
3. **night5 合并**：lns9q 500 配置结果并入库
4. **下一个结构性方向**：见 [`ROADMAP.md`](ROADMAP.md)，优先级 2（实测长度引入选择层）

## 开放 PR（待批准）

| PR | 内容 | 状态 |
|---|---|---|
| [#1](https://github.com/lucky-money-account/Kaggle-santa-2026/pull/1) | 文档：branch+PR 工作流、流程分级、CODEOWNERS | CI 绿，待批准 |
| [#2](https://github.com/lucky-money-account/Kaggle-santa-2026/pull/2) | 最佳程序集入库（294,901） | CI 绿，待批准 |

## 最近封存方向

见 [`NEGATIVE_RESULTS.md`](NEGATIVE_RESULTS.md)（13 条，含证据）。开工前先扫一遍，避免重复劳动。

## 环境与约定

- 服务器访问凭据只在维护者本地（`SECURITY.md`），不入库
- 服务器任务必须串行排队；单个 sweep ≤500 配置
- 提交 Kaggle **只能**由维护者用 `best/submission_best.csv` 执行
- 数据（`data/puzzles.csv`）不入库，各自下载
