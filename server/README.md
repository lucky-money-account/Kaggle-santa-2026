# server/ — 远端 sweep 部署脚本

服务器用于**放大已验证方向**：把本地探索出的求解器跑 400–500 个配置，逐题 min 合并进程序库。

## 部署布局（服务器上）

```
santa-2026/
├── solver/solver.py
├── experiments/<name>/<name>_solver.py
├── tools/{sweep_worker.py,sweep_grid.py,merge_submissions.py}
├── data/puzzles.csv
├── best_base.csv                  # 合并基线的程序集（从本地同步）
└── sweeps/<tag>/                  # 每个配置一个 jsonl（不入库）
```

## 典型用法

```bash
# 通用 sweep 腿：<solver> <配置数> <seed> <基线csv> <输出csv> <tag>
bash server/generic_sweep.sh lns9 500 2026120206 best_base.csv submission_lns9.csv lns9
```

脚本会：生成配置 → 18 进程并行跑 → 逐题 min 合并（重新校验）→ 输出 CSV → 校验留档。

## 约定

- 同一时间只跑一个 sweep（20 vCPU 会被打满）
- 服务器只负责"跑 + 合并"，**不负责提交 Kaggle**
- 服务器凭据、SSH 信息不入库（见 `SECURITY.md`）
- 结果 CSV 拉回本地后走 `tools/merge_submissions.py` + Verifier 流程

## 计算排队协议（三人协作起）

- 服务器是**单机单队列**，同一时间只允许一个 ≥100 配置的 sweep 在跑
- 申请方式：开 `compute` issue（见 issue 模板），写清求解器、配置数、预计时长、产物路径
- 只有维护者执行服务器命令（统一入口），避免多人同时抢 CPU/内存
- 长任务用 `setsid nohup bash <chain>.sh` 启动，状态写入 `exp_sweep/*.log`；完成后把产物路径与分数回报到 issue
