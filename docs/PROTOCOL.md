# PROTOCOL.md — 从探索到提交的完整流程

## 总览

```
explore（本地, 小样本） → promote（服务器, 全量 + sweep） → verify（独立校验） → submit（人工批准）
        ↑                                                              ↓
        └──────────────── negative_results / roadmap 更新 ────────────┘
```

## 阶段 1：explore（本地探索）

| 项 | 规则 |
|---|---|
| 输入 | 一个新假设，或 `docs/ROADMAP.md` 中列出的候选方向 |
| 样本 | 计分 50 题 + 练习集 200 题（按 family 分组报告） |
| 时间盒 | 80 分钟 |
| 产出 | `experiments/<name>/REPORT.md` + 代码 + 可选 submission 候选 |
| 失败处理 | 写进 `docs/NEGATIVE_RESULTS.md`（含证据），封存方向 |

**晋级门槛**（两点硬性 + 两点质量）：

- 计分 50 题合并改善 ≥ 0.2%
- 练习集 200 题退化 ≤ 0.3%
- 全量校验 1000/1000 通过
- REPORT.md 完整、含单独贡献拆分

## 阶段 2：promote（服务器放大）

通过门槛后：

1. 把求解器代码同步到服务器（不提交凭据）
2. 跑一次**全量单配置**（约 5 分钟），确认 raw 与本地一致
3. 排队 sweep：400–500 个配置（cap 10–12 / 22–32 tiles 的已知最优形状空间）
4. sweep 完成后自动：逐题 min 合并 → 全量 `simulate` 校验 → 产出 `submission_<exp>.csv`
5. 结果写 PR 描述，更新 `docs/LEDGER.md`（Curator）

服务器任务必须串行排队（一个 sweep 跑完再下一个），避免争抢 20 vCPU。

## 阶段 3：verify（独立验证）

Verifier 角色（人或 agent）在**干净环境**重跑：

- 1000 行、0 无效、总分与报告一致（本地总分 = LB 分数，确定性）
- md5 与 `best/MANIFEST.md` 一致
- 溯源审计：新增文件无外部程序引用（CI 的 `provenance-audit` job）
- 通过后由 Verifier 在 PR 上留 comment 才能进入 `best/`

## 阶段 4：submit（人工批准）

| 条件 | 值 |
|---|---|
| 提交阈值 | 比 LB 当前最佳再降 ≥ 1,000 |
| 提交者 | 维护者（人类） |
| 提交文件 | `best/submission_best.csv` |
| 提交后 | 记录 ref 到 `docs/LEDGER.md`，更新 `best/MANIFEST.md` |

## 产物命名约定

| 类型 | 命名 | 位置 |
|---|---|---|
| 唯一最佳 | `submission_best.csv` | `best/` |
| 实验候选 | `submission_<exp>.csv` | 不入库（本地/服务器） |
| sweep 原始 | `sweep_*/<config>.jsonl` | 不入库 |
| 实验报告 | `REPORT.md` | `experiments/<name>/` |

## 状态标签（issue）

`explore`（探索中）· `promote`（待放大）· `verify`（待验证）· `sealed`（已封存）· `blocked`（被阻塞）
