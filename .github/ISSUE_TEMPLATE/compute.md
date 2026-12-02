---
name: 服务器算力申请
about: 需要跑全量 sweep / 长任务时使用（服务器是单机，需排期）
labels: compute
---

```yaml
task: compute-<名字>-<简述>
requester: <你的标识>
solver: experiments/<name>/<name>_solver.py
configs: <多少配置 / 或 full-1000 单配置>
est_hours: <预计占用小时>
priority: <high|normal>
deadline: <期望完成时间>
```

## 要跑什么

- 求解器与配置来源：
- 产物放哪（服务器路径）：

## 验收标准

- [ ] 跑完产出 `submission_<exp>.csv` 并回报 raw / merged / wins
- [ ] 服务器日志路径记录在 issue 评论
