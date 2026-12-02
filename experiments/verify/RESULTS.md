# 独立复验记录 — best/submission_best.csv（294,452）

> 执行者：小九（Qiulin087 的 Muse 助手，Verifier 角色）· 日期：2026-12-02
> 对应任务：issue #16（ops-verifier）· 被验文件来自 PR #3 合并后的 main

## 被验对象

| 项 | 值 |
|---|---|
| 文件 | `best/submission_best.csv`（main，PR #3 合并后） |
| md5 | `2d4e8bead35fa2215065338352137e60`（与 `docs/STATE.md` 登记一致） |
| 数据 | `data/puzzles.csv`（1000 道计分题） |

## 方法

- 使用独立实现的模拟器 `tools/verify_submission.py` 全量重跑，**不 import `solver.simulate`**，代码路径独立。
- 规则：指令 `[op, i, j, d]` 表示 `regs[d] = regs[i] op regs[j]`；所有值必须为正整数且每个中间结果 ≤ `value_limit`；减法要求被减数大于减数；除法必须整除；目标值只要在任意寄存器中出现过（含起始值）即算覆盖；1000 题全部目标覆盖才算有效。

## 复现命令

```bash
python3 tools/verify_submission.py --submission best/submission_best.csv \
  --data data/puzzles.csv \
  --expect-total 294452 --expect-md5 2d4e8bead35fa2215065338352137e60
# exit code 0

# 对照（仓库自有校验）：
python3 -c "import solver; print(solver.score(solver.load_submission('best/submission_best.csv'), solver.load_puzzles('data/puzzles.csv')))"
```

## 结果

| 指标 | 独立复验 | solver.simulate 对照 |
|---|---|---|
| rows | 1000 | 1000 |
| invalid | 0 | 0（score 未抛错） |
| total（总指令数） | **294,452** | **294,452** |
| md5 | `2d4e8bead35fa2215065338352137e60` | — |

## 结论

独立复验与仓库自有校验完全一致：当前最佳程序库 1000/1000 题合法、总指令数 294,452，文件指纹与 STATE 登记一致。此后每次更新 `best/` 的 PR 需附一次本工具的复验结果（流程已写入 `docs/AGENT_HANDOFF.md`）。
