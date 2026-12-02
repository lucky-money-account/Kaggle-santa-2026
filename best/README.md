# best/ — 唯一可提交产物

约定：`best/` 里的文件是**已通过独立验证**的最佳程序集，任何提交只能使用这里的内容。

## MANIFEST.md 格式

```
md5: <32 位 md5>
total: <程序指令总数>
rows: 1000
bytes: <文件字节数>
```

CI 的 `submission-integrity` job 会校验 CSV 与 MANIFEST 一致；不一致说明文件被改动过或账本没更新。

## 更新流程

1. 新产物经 Verifier 独立校验（1000/1000、总分、md5）
2. 覆盖 `best/submission_best.csv`
3. 同步更新 `best/MANIFEST.md` 与 `docs/LEDGER.md`
4. PR 走评审；提交 Kaggle 由维护者人工执行
