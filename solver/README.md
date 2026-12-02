# solver/ — 共享核心代码

`solver.py` 提供：

| 函数 | 用途 |
|---|---|
| `load_puzzles(path)` | 读 `data/puzzles.csv`，解析起始值/目标 |
| `simulate(prog, starts, limit)` | 程序仿真：返回 `(ok, err, regs, covered, n_instr)`；校验 48 寄存器、正整数、≤ limit |
| `write_submission(path, programs, ids)` | 写提交 CSV（`id, program`） |
| `load_submission(path)` | 读提交 CSV |
| `prune_program(prog)` | **危险**：不安全的死代码剪枝，必须剪完重新 simulate 校验后才可使用 |

## 使用约定

- 所有实验都必须用 `simulate` 做全量校验（1000/1000）
- 本地仿真总分与 Kaggle LB 完全一致，提交前用本地总分核对
- 修改 `solver.py` 需要通过 PR 评审（它影响所有实验）
