# Kaggle Santa 2026 — The Elf Calculator

> 仓库地址：https://github.com/lucky-money-account/Kaggle-santa-2026

这是「The Elf Calculator」（Kaggle Santa 2026）的协作仓库：给定每道谜题的起始值与一批目标数，用四则运算程序（+、−、×、÷，中间值必须是正整数且不超过 `value_limit`，最多 48 个寄存器）构造全部目标，**最小化所有程序的总指令数**。

- 当前本地最佳程序库：**294,901 条指令**（`best/submission_best.csv`，md5 `af10dd72ecd5e3027ab4946f596051d0`）
- 当前 LB 已确认成绩：**295,181**（提交记录见 `docs/LEDGER.md`）
- 计分方式：Score = 全部 1000 道题的程序指令数总和，越低越好；本地实测总分与 LB 完全一致（确定性）

## 仓库结构

```
best/            当前最佳提交与清单（唯一"已验收"产物）
experiments/     各实验目录（一个方向一个目录，含 REPORT.md）
solver/          共享的核心校验/IO 代码（solver.py）
tools/           校验、合并、sweep worker 等工具
server/          远端 sweep 的部署脚本（在租用服务器上运行）
docs/            协议、账本、负面结果、路线、架构、经验
.github/         CODEOWNERS、PR/issue 模板、CI 守卫
```

## 快速开始

```bash
# 1) 数据（不随仓库分发，需自行下载）
kaggle competitions download -c santa-2026
unzip -q santa-2026.zip -d data/

# 2) 校验当前最佳提交
python tools/validate_submission.py --submission best/submission_best.csv --data data/puzzles.csv

# 3) 跑一个实验（示例：experiments/lns9）
cd experiments/lns9 && python lns9_solver.py --selftest
```

## 从这里开始（新成员 / 新 agent）

1. [docs/STATE.md](docs/STATE.md) — 团队当前状态（每个会话先读，带时间戳）
2. [docs/AGENT_HANDOFF.md](docs/AGENT_HANDOFF.md) — 任务认领与交接协议
3. [docs/AGENTS.md](docs/AGENTS.md) — 强制约束（不抄袭 / 不提交 / 不碰凭据）
4. [docs/PROTOCOL.md](docs/PROTOCOL.md) — 探索 → 放大 → 验证 → 提交
5. [docs/RESULTS_SCHEMA.md](docs/RESULTS_SCHEMA.md) — 机器可读结果格式

## 协作入口

新成员先读三份文件，按顺序：

1. [`docs/AGENTS.md`](docs/AGENTS.md) — 强制约束（AI agent 与人类都适用）
2. [`docs/PROTOCOL.md`](docs/PROTOCOL.md) — 提交/晋级/验证的完整流程
3. [`CONTRIBUTING.md`](CONTRIBUTING.md) — 分支、PR、评审约定

## 当前状态

| 项目 | 值 |
|---|---|
| 最佳程序库 | 294,901 |
| LB 最佳提交 | 295,181 |
| 下一个提交阈值 | ≤ 294,181（合并结果比 LB 再降 1,000+ 才提交） |
| 评审状态 | 私密仓库；邀请后请更新 `.github/CODEOWNERS` |
