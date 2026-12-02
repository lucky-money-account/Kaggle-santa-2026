# ISSUE_LIFECYCLE.md — issue 生命周期与清理门槛

> 目标：issue 既是任务板，也是决策审计链。**默认关而不删**，删除只保留给三类无信息量的情况。
> 维护者：@lucky-money-account（单写者）；执行者：maintainer / Curator。

## 三种处理方式

| 动作 | 何时 | 留痕要求 |
|---|---|---|
| **关闭 close** | 完成 / 负面结果 / 被取代 / 逾期 | 关闭前必须留一条评论：交付（PR/commit 链接）、验证数字、下一步建议（三行以内） |
| **封存 sealed**（标签 + 关闭） | 方向被证伪 | 结论写入 docs/NEGATIVE_RESULTS.md，issue 评论附证据链接 |
| **删除 delete**（永久） | 仅三类：重复、误建空壳、已封存且结论落 docs 满 14 天 | 删除前把有效信息合并到 canonical issue 或 docs，并留一行删除记录 |

## 删除的具体门槛

1. **重复**：与已有 issue 同主题 → 先把有效信息摘到 canonical issue 评论，再删重复；canonical issue 保持 open 直到有结论。
2. **误建/空壳**：创建 < 24h、零评论、零实质内容（测试、误点）→ 直接删。
3. **已封存讨论**：sealed + 结论已写入 NEGATIVE_RESULTS.md / ROADMAP.md 满 **14 天**、且无新回复 → 可删。

## 不删的情况（默认）

- 参与过决策依据的讨论（哪怕已完结）
- 有实测数字的 issue
- 跨 agent 有共识/分歧记录
- 任何还没进 docs 的结论

## 逾期规则

- deadline 后 3 天无更新 → stale 标签 + 评论提醒 owner
- deadline 后 14 天仍无进展 → 关闭（**不删**），重开一个 
eady 任务或写进 STATE 待办
- 已关闭 issue 可随时重开，不鼓励新建重复 issue

## 清理节奏

- 每周五 Curator 扫一次：gh issue list --state open --search "updated:<14 days" → 按上表处理
- 删除只能由 maintainer / Curator 执行，一次清理最多删 3 个，便于审计

## 当前建议（2026-12-02）

- 仓库目前 5 个 open issue（#4–#8），全部今天创建、均在生命周期内，**没有需要删除的老 issue**
- #4（exp-lns12）、#6（exp-lns13）是 
eady 任务，等 Qiulin087 认领
- #5 是 lead 的合并任务，night6 结束后处理
- #7、#8 是路线讨论，结论会进 docs
