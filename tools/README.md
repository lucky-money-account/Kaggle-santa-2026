# tools/ — 校验、合并、sweep 工具

| 文件 | 用途 |
|---|---|
| `ci_checks.py` | CI 守卫（提交完整性 / 溯源审计 / 密钥扫描） |
| `validate_submission.py` | 用 `solver.simulate` 全量校验一个提交 CSV |
| `merge_submissions.py` | 多个提交 CSV 逐题取 min（每个程序重新校验），用于合并实验/ sweep 结果 |
| `sweep_worker.py` | 跑单个配置（seed/iters/cap/specs）覆盖全部题目，输出 jsonl |
| `sweep_grid.py` | 生成 sweep 配置网格（cap 10–12、22–32 tiles 的已知最优空间） |

## 常用命令

```bash
# 校验最佳提交
python tools/validate_submission.py --submission best/submission_best.csv --data data/puzzles.csv

# 合并两个候选（输出比基线更短的逐题程序）
python tools/merge_submissions.py --base a.csv --out merged.csv b.csv

# 一个配置的全量运行（需要 experiments/<name>/<name>_solver.py）
python tools/sweep_worker.py --solver lns9 --cfg-file cfgs.jsonl --ids c001 --out-dir sweep_out

# 生成 500 个配置
python tools/sweep_grid.py --n 500 --seed 2026120206 --out cfgs.jsonl
```

## 注意

- 所有工具单线程运行（服务器上由 sweep 驱动并行）
- 合并工具会对每个候选程序重新 `simulate`，无效的自动丢弃
- 大产物（jsonl、合并中间文件）不入库
