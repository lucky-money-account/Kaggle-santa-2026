# best/submission_best.csv — 当前最佳程序集（已入库，公开可见）

> 团队决定将程序集公开在仓库中，便于协作与复现。注意：公开后其他参赛者可直接使用该程序集的分数；这是团队知情后的选择。

md5: b27d242d1187263e3a16009ed347ed91
total: 293667
rows: 1000

## 校验记录

- 2026-12-02：solver.simulate 全量校验通过（1000/1000，48 寄存器、正整数、≤ limit、目标全覆盖），ad = 0
- 2026-12-02：独立复验 	ools/verify_submission.py 通过（rows 1000 / invalid 0 / total 293,667），与 solver 结果一致
- 来源：lns11 程序库（294,452）+ night6 服务器 sweep（320 配置 × 4 个 lns11 变体）逐题 min 合并，256 题胜出

## 说明

- 本地仿真总分 == LB 分数（确定性）；本次合并值 293,667 已提交（见 docs/LEDGER.md）
