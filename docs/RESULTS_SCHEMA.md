# RESULTS_SCHEMA.md — 机器可读结果格式

每个实验目录的 `results.json` 使用固定字段，便于下一个 agent/脚本直接消费。

## Schema

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `task` | string | 是 | 任务 id，与 issue 的 `task` 一致 |
| `solver` | string | 是 | 求解器文件（如 `experiments/lns9/lns9_solver.py`） |
| `changed` | string[] | 是 | 本次改动列表（每项一句话） |
| `base_total` | int | 是 | 基线程序库总分 |
| `raw_total` | int | 是 | 本实验单配置全量 raw 总分（未合并） |
| `merged_total` | int | 是 | 与基线逐题 min 合并后的总分 |
| `scored50_delta_pct` | float | 是 | 计分 50 题合并相对基线的变化（负数=改善，%） |
| `practice_delta_pct` | float | 否 | 练习集 200 题相对基线变化（负数=改善，%） |
| `wins` | int | 否 | 严格更短的题数 |
| `invalid` | int | 是 | 校验失败数（必须为 0 才算通过） |
| `runtime_s` | float | 否 | 单线程全量运行秒数 |
| `gate_passed` | bool | 是 | 是否达到晋级门槛 |
| `conclusion` | string | 是 | 一句话结论 |
| `negative` | string[] | 否 | 本次证伪/无效的子方向 |
| `submission` | string | 否 | 产物路径（未入库的写本地/服务器路径） |

## 示例（真实数据）

```json
{
  "task": "exp-lns9",
  "solver": "experiments/lns9/lns9_solver.py",
  "changed": ["FREE_P: 常驻值按 0 计价", "LIVE_K=2: 保留上两步产出的目标", "FREE_TRY=8, NALT=16"],
  "base_total": 295181,
  "raw_total": 301015,
  "merged_total": 294901,
  "scored50_delta_pct": -0.56,
  "practice_delta_pct": -0.46,
  "wins": 248,
  "invalid": 0,
  "runtime_s": 404,
  "gate_passed": true,
  "conclusion": "常驻值定价修复带来 raw -1,342；合并后 -280，值得上服务器 sweep",
  "negative": ["DIG_TRY>0 更差", "DROP_T 零收益", "LIVE_K>=3 更差"],
  "submission": "best/submission_best.csv"
}
```

## 约定

- 金额/分数都是**指令数**（越小越好），`delta_pct` 负数表示改善
- `invalid` 必须为 0 才能 `gate_passed: true`
- `negative` 里的条目如果值得长期封存，由 Curator 汇总进 `NEGATIVE_RESULTS.md`
- 不要在 JSON 里塞长文，细节放 `REPORT.md`
