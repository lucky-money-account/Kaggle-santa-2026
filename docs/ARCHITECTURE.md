# ARCHITECTURE.md — 求解器架构与演进

## 问题定义

每道谜题：1–8 个起始值（题目给定、不花指令），需要构造约 27 个目标数。可用指令：`+ − × ÷`（中间值必须是正整数、≤ `value_limit`，除法必须整除），最多 48 个寄存器。程序总指令数越少越好。本地总分与 LB 完全一致。

## 求解器代际（linage）

| 代 | 机制 | 总分 |
|---|---|---|
| v4/v5 | 2 的幂表 + base-2^16 digit 构造 | 546,793 |
| v7 | 聚簇偏移（偏移复用） | 532,790 |
| v8 | pow2 构造 + 家族锚点池 | 525,953 |
| exp_cse | 值网络 + 前缀 trie CSE | — |
| exp_family | 锚点池 + 近倍数 + 残差 | — |
| exp_mitm | MITM 合成（覆盖 44.6% 目标，均值 10.34 条） | 465,402 |
| v14 (lns2) | **链式锚点 LNS**：锚点有父锚点，边成本 1–3 条；两锚点计划进入目标函数；平衡 base-2^16 signed-digit DP | 347,829 |
| lns3 | 常量表共享 2-bit 幂和 | 312,010 |
| lns4 | 通用 tile 层（任意 bit mask 掩码）+ exact-cover operand 选择器 + pool cap 扫描 | 304,376 |
| lns5 | free chunks：常驻值本身是 operand 的 bit 子集时零成本覆盖 | 298,860 |
| lns6 | plan 按**实测发射长度**选择（模型只看上界） | 297,523 |
| lns7 | PREF_Q0 定价修复：`2^16` 常驻却按 2 条计价 | 296,293 |
| lns8 | 跨目标共享（有限收益，上界 0.43%） | — |
| lns9 | FREE_P / LIVE_K：常驻值一律按 0 计价 + 上一步目标保持活跃 | **294,901** |

## 核心部件（以 `experiments/lns9/lns9_solver.py` 为准）

- **Model**：值网络 + 成本模型（`dc`/`tl`/`anchor_best`），用于 LNS 的目标函数与路径最小化
- **Solver.prep**：生成候选锚点池（start 值、线性组合、近倍数、残差、两锚点组合）
- **LNS**：destroy/repair 锚点池选择；目标函数 = 模型成本（注意：模型是悲观上界）
- **Emit**：
  - 幂表（惰性构建：只建被用到的 bit power / 2^16 scaler）
  - tile 层：共享 bit mask 掩码（2/3/4-bit 求和，exact-cover 选择）
  - free chunks：常驻值的 bit 子集免费覆盖
  - plan 族：muladd / mulq / add / sub / div / prefix / digits 回退
  - `try_plans`：候选按实测发射长度选择（快照-发射-回滚）
- **组合驱动**：多组 (seed, iters, cap, specs) 变体，取最短程序

## 数据与文件格式

- `data/puzzles.csv`：`id, starting_values, targets, value_limit, registers`（起始值/目标为逗号分隔字符串）
- 提交 CSV：`id, program`（program 是 JSON 数组，元素为 `[op, dst, a, b]` 或起始值占位）
- 校验：`solver/solver.py` 的 `simulate`（48 寄存器、正整数、≤ limit、目标全覆盖）

## 确定性

同一程序集本地仿真的总分与 Kaggle LB 分数完全相同，所以本地总分可以作为提交前的精确分数。
