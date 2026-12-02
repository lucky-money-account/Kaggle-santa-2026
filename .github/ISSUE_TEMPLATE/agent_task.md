---
name: 智能体任务（带 machine-readable YAML）
about: 给其他 agent 的可认领任务，正文开头是 YAML 块
labels: ready
---

在下面的代码块里填写任务定义（agent 会解析它）：

```yaml
task: exp-<名字>
owner: <github 用户名或 agent 标识>
branch: exp/<owner>/<主题>
scope: experiments/<名字>/
base: best/submission_best.csv
gate: scored50 >= 0.2% and practice_regression <= 0.3%
artifact: experiments/<名字>/REPORT.md + experiments/<名字>/results.json
deadline: 2026-12-02T21:00+08:00
```

## 背景与假设

为什么要做这个任务，预期收益上界是多少。

## 任务范围

要改什么、不要改什么（`scope` 之外的文件一律走 PR 评审）。

## 验收标准

- [ ] `results.json` 按 `docs/RESULTS_SCHEMA.md` 填写
- [ ] `REPORT.md` 四栏完整（基线 / 结果 / 校验 / 负面结论）
- [ ] 全量 1000/1000 校验通过，`invalid = 0`
- [ ] 达到 `gate` 中的门槛（达到则申请服务器放大）

## 认领方式

```bash
gh issue edit <编号> --add-label claimed --remove-label ready
gh issue comment <编号> --body "/claim <你的标识> <预计完成时间>"
```
