# research/ — 假设

每个假设单独占一个目录 `research/hNNN-<slug>/`。编号从 h001 起，顺序使用，不复用；被证伪的假设也留在这里，它是结果的一部分。

## 目录里有什么

| 文件 | 谁创建 | 放什么 |
|---|---|---|
| `hypothesis.md` | `hypo` | 假设卡：假设、对立解释、判别预测、三档判据、边界。状态记在文件头的 `status:` |
| `prereg.md` | `hypo` | 预注册，从研究问题到变更记录。冻结之后，它就是判据的事前版本 |
| `prereg.lock.json` | `freeze` | `prereg.md` 的 sha256 与冻结时间 |
| `studies/sNNN-<slug>/record.md` | `study` | 研究记录，必填字段见 `standards/study-record.md`。编号 s001 起，全项目连续 |
| `conclusion.md` | `conclude` | 三态结论、证据、边界、下一步 |

## 怎么推进

1. `/research-workflow hypo "可证伪的假设"` 建目录。填假设卡的对立解释、判别预测、判据和边界，填 `prereg.md`。
2. `/research-workflow freeze hNNN` 冻结。假设卡或预注册的必填项只留着模板注释、没填实的，冻不上。
3. `/research-workflow study hNNN` 建研究记录，这一步同时定研究类型（六种，见 `standards/README.md`；不说的话默认按实验）。没冻结，或冻结后 `prereg.md` 被改过，这一步会被拒绝。
4. `/research-workflow check` 通过后，`/research-workflow conclude hNNN` 下结论。

## 状态

状态记在 `hypothesis.md` 文件头的 `status:` 一行：open → testing → supported / refuted / inconclusive。`hypo` 建卡时写 open，`conclude` 写结论状态；testing 和 parked 由人改这一行。

parked 表示暂时搁置：在假设卡里写清为什么停、什么条件下重启。目录和已有的记录都保留，不是删除。
