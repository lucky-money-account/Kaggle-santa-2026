# experiments/ — 实验目录

每个子目录是一个独立实验，命名 `lns<N>`（求解器代际）或 `<主题>`。

## 目录规则

- 一个实验一个目录，一个 owner（见 `.github/CODEOWNERS`）
- 必须包含 `REPORT.md`（结构见 `docs/AGENTS.md`）
- 求解器文件命名 `<name>_solver.py`，与其他实验完全隔离（只允许 import `solver/`）
- 不提交数据、jsonl、日志、submission 候选（只有 `best/` 可入库）

## 当前实验

| 目录 | 机制 | 结果 |
|---|---|---|
| `lns7/` | PREF_Q0：`2^16` 常驻值计价修复 | 296,293（LB 确认） |
| `lns8/` | 跨目标 operand 共享（有限收益） | 合并 −150 |
| `lns9/` | FREE_P / LIVE_K：常驻值 0 定价 + live 层 | **294,901**（当前最佳） |

## 添加新实验

1. 建 issue（`explore` 标签），写明假设与上界
2. 复制上一个最佳求解器到 `experiments/<name>/`，在其上修改（不要原地改）
3. 小样本验证通过后提 PR，按模板填四栏
