# {{PROJECT}}

这是一个科研项目目录：先做研究，再从研究里长出论文。

## 两个环

```text
研究环  brief → survey → hNNN → sNNN → conclusion
                         ↑                  │
                         └──── evolve ←─────┘

成文环  hNNN + sNNN ──ledger.json──→ papers/<slug>/ → write → audit → review → revise → build
```

研究环里，`brief.md`（研究简报）定要回答的问题，`survey/` 放对已有工作的调研，每条可证伪的假设各占一个目录 `research/hNNN-<slug>/`，先冻结判据再收集数据，每做一次留一条研究记录 `studies/sNNN-<slug>/`，最后用 `conclusion.md` 写下三态结论。复盘结论时冒出的新想法，作为新假设派生，回到这一环的开头。

成文环里，假设与研究记录经研究账本 `papers/<slug>/ledger.json` 进入论文项目，再走写作、证据审计、评审、修改、构建。账本由 `/research-workflow paper` 生成，记下证据的位置。

## 先读哪几份

1. `brief.md`：研究问题、答案以什么为准、做到哪为止、手头有什么。
2. `CLAUDE.md`：AI 助手在这个项目里的工作约定。
3. `log/status.md`：每条假设、每条研究记录、每篇论文现在到哪了，卡在哪。

## 目录

| 位置 | 放什么 | 谁来写 |
|---|---|---|
| `brief.md` | 研究简报，研究问题的唯一出处 | 作者定稿，AI 助手可以起草 |
| `CLAUDE.md` | AI 助手在这个项目里的工作约定 | 作者 |
| `research/` | 每个假设各占一个目录：假设卡、预注册、研究记录、结论 | 脚本建目录，作者和 AI 助手填 |
| `papers/` | 每篇论文一个论文项目，含研究账本 | 脚本建项目，作者成文 |
| `registry/` | 来源、决策、许可的登记，被账本引用 | 作者和 AI 助手，只登记核实过的 |
| `log/` | `status.md` 当前状态，`lessons/` 经验 | AI 助手每轮更新，作者过目 |
| `survey/` | 调研笔记 | 作者和 AI 助手 |
| `standards/` | 命名规则和研究记录标准 | 作者维护 |
| `materials/` | 原始材料，只读 | 作者放入，AI 助手只读 |
| `scripts/` | 项目自己的检查脚本 | AI 助手写，作者审 |

各目录的细则见该目录下的说明文件：多数是 `README.md`，`registry/` 写在三份登记文件的开头。

## 起步

- 建第一条假设：`/research-workflow hypo "可证伪的假设"`
- 每做完一步：`/research-workflow check`
- 成文：`/research-workflow paper "论文标题"`，然后进入 `papers/<slug>/` 用 `/paper-workflow`

一条假设按 `hypo` → `freeze` → `study` → `conclude` 推进，每一步见 `research/README.md`。目录短名只能用小写字母、数字和连字符；中文陈述要另给一个英文 `--slug`，否则脚本报错。规则见 `standards/README.md`。

## 这个项目最看重的几条

- **判据写在数据前面。** 先冻结判据再收集数据。冻结之后要改，先在 `prereg.md` 的“变更记录”里登记，再重新冻结。看过结果再调判据，结论就检验不了任何事前的预测。
- **被证伪的假设也是完整结果。** 判据、研究记录、结论和适用边界照常保留，目录不删。它回答了一个问题，也替后来的人省下一次重复。
- **论文里的数字只能来自账本。** 每个数字都要能沿 `ledger.json` 回到出处。怎么讲这件事，由作者来写。
