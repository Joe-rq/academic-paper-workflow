---
name: research-workflow
description: |
  科研项目编排器 — 从研究简报、假设、研究记录到论文的可追溯工作流。
  用 hNNN 假设卡 + 冻结判据 + sNNN 研究记录 + ledger.json 账本，把论文断言接到研究证据；
  论文阶段委托 paper-workflow，证据审计委托 paper-evidence-audit。
  用于开新科研项目、管理假设与实验记录、从研究账本生成论文项目、投稿前追溯证据。
argument-hint: '[init|hypo|freeze|study|conclude|check|paper|status|doctor] [参数]'
user-invocable: true
allowed-tools: 'Read, Write, Edit, Bash, AskUserQuestion, Agent'
version: 2.0.0
---

# Research Workflow — 科研项目编排器

## 定位

**研究先于论文。** 论文是研究账本的一个视图，不是根。

本 skill 管三件事：

1. **研究单元**：研究简报 → 假设 `hNNN` → 研究记录 `sNNN` → 三态结论。
2. **账本**：把 `hNNN` / `sNNN` / `registry/` 生成 `papers/<slug>/ledger.json`，让论文断言可追溯。
3. **成文交接**：在 `papers/<slug>/` 建标准 `paper-workflow` 项目，种子 `project_context.md`，然后交给 `/paper-workflow`。

不写论文正文，不评审，不构建，不替作者跑研究。

## 两个环

```text
研究环（每条假设跑一遍；被证伪的也算走完）
  brief ─→ survey ─→ hNNN ─→ sNNN ─→ conclusion
                     ↑                  │
                     └──── evolve ←─────┘

成文环（论文是视图）
  hNNN + sNNN ──ledger.json──→ papers/<slug>/ ─→ write ─→ audit ─→ review ─→ revise ─→ build
```

## 命令

| 命令 | 做什么 | 产物 | 验证 |
|---|---|---|---|
| `init` | 从 `templates/research-project/` 建项目骨架 | 项目目录 + `brief.md` + `registry/` + `log/` | `doctor` |
| `hypo "<陈述>"` | 建 `research/hNNN-<slug>/`，写假设卡与 prereg 草稿 | `hypothesis.md`、`prereg.md` | `freeze` 前检查 |
| `freeze hNNN` | 检查 H1 / 对立解释 / 三档判据 / 先验接触声明，冻结哈希 | `prereg.lock.json` | 哈希锁定 |
| `study hNNN --type <类型>` | 建 `studies/sNNN-<slug>/record.md` | 研究记录 | `check` |
| `conclude hNNN --status <三态>` | 写 `conclusion.md`，更新假设状态 | 三态结论 + 边界 | `check` |
| `check` | 校验假设卡、prereg 哈希、研究记录、结论、账本 | 错误/警告清单 | 退出码 |
| `paper "<题>"` | 建论文项目 + 种子 context + `ledger.json` | `papers/<slug>/` | 门禁：假设已结论、哈希一致 |
| `status` | 显示当前假设 / 记录 / 论文 / 下一步 | 终端输出 | — |
| `doctor` | 检查骨架、脚本、外部依赖 | 终端输出 | — |

## 各命令执行要点

### init

```bash
uv run python .claude/skills/research-workflow/scripts/init_research.py \
  -n "项目名" -o ./my-research --question "一句话研究问题"
```

已有的文件不覆盖，重跑安全。不 `git init`——输出目录可能就在现有仓库里；需要独立仓库时作者自己 `git init`。

初始化后先做一件事：打开 `brief.md`，填研究问题、答案以什么为准、范围和完成标准。填完之前 `check` 会一直提醒。

### hypo

```bash
uv run python .claude/skills/research-workflow/scripts/new_unit.py hypo \
  "在结构化选项下，校准后的模型比未校准模型在分布偏移时准确率高 5 个百分点以上" \
  --slug calibration --type experiment
```

- `--type`：`experiment` / `corpus` / `fieldwork` / `archive` / `formal` / `simulation`。
- 自动编号 `h001` 起，不复用。
- 同时生成 `prereg.md` 草稿。**先填卡再冻结**：对立解释至少一条，三档判据每档要有可核对条件。
- 陈述或标题是中文时另给 `--slug`（目录短名只接受小写字母、数字与连字符）。

### freeze

```bash
uv run python .claude/skills/research-workflow/scripts/new_unit.py freeze h001
```

冻结前检查：

- 假设卡：假设 / 对立解释 / 判别预测 / 判据 / 边界非空；判据三档条件非空。
- prereg：H1、至少一条对立解释、分析计划、三档判据、先验接触声明勾选。

冻结后写 `prereg.lock.json`（`sha256` + `frozen_at`）。**任何研究记录开跑前必须有 lock。** 改判据必须重冻并在 prereg §9 登记。

### study

```bash
uv run python .claude/skills/research-workflow/scripts/new_unit.py study h001 --type experiment --slug pilot
```

- 先验 lock 哈希；没有 lock 或哈希不符直接拒绝。
- 编号 `sNNN` 全项目连续。
- 记录模板含公共 10 节 + 类型附加字段。`status: completed` 前必须补齐公共节与类型必备字段；`check` 会逐项验。
- 产物写成 `` `路径` — sha256: <hex> ``，路径相对项目根。

### conclude

```bash
uv run python .claude/skills/research-workflow/scripts/new_unit.py conclude h001 --status supported
```

- 三态：`supported` / `refuted` / `inconclusive`；也可以 `parked`。
- 非 `parked` 必须至少一条研究记录。
- 写 `conclusion.md`：结论 / 证据 / 边界 / 下一步。证据要链到 `sNNN` 的具体小节，不能只写「见实验」。

### check

```bash
uv run python .claude/skills/research-workflow/scripts/check_research.py
```

检查：

- 假设卡必填节、状态枚举、判据表三档。
- `prereg.md` 与 `prereg.lock.json` 哈希一致；有研究记录必须有 lock。
- 完成的研究记录：10 节 + 类型字段 + 产物存在且哈希一致 + 复现路径 + 偏离声明。
- 已结论假设：`conclusion.md` 存在、状态一致、四节非空。
- 论文账本：路径存在、哈希一致、状态与假设卡一致。

退出码 1 = 有错误，不得进入下一步。警告不阻断。

### paper

```bash
uv run python .claude/skills/research-workflow/scripts/seed_paper.py \
  -n "论文标题" --hypothesis h001 --slug calibration-paper
```

门禁：

- 每条纳入的假设必须已结论（`--allow-open` 可放行草稿）。
- 假设卡、prereg 哈希、研究记录必须通过 `check`。
- 生成 `papers/<slug>/ledger.json`，路径全部相对账本文件，带 `sha256`。
- `project_context.md` 只写派生字段（假设 / 设计 / 材料 / 结果 / 结论 / 边界），每条带来源注释；贡献、定位、目标期刊留 `待作者`。

生成后交给 `/paper-workflow`：

```bash
cd papers/<slug>
/paper-workflow outline
/paper-workflow write
```

### status / doctor

`status` 读 `brief.md`、`log/status.md`，数 `hNNN` / `sNNN` / `papers/*`，给下一步。
`doctor` 检查模板、脚本、`paper-workflow`、`paper-evidence-audit` 是否可用，并跑一次 `check`。

## 研究纪律（门禁）

1. **G1 简报已填**：`brief.md` 里不能留占位符。
2. **G2 先冻后跑**：没有 `prereg.lock.json` 不得建研究记录。
3. **G3 记录可复现**：`check` 不过不得写结论。
4. **G4 结论三态**：`supported` / `refuted` / `inconclusive`；不得把 `inconclusive` 写成支持。
5. **G5 账本有效**：`ledger.json` 由脚本生成；哈希不符时 audit 判 `INCOMPLETE`。
6. **G6 不伪造上游事实**：许可、费用、版本、他人结论，查不到写「未核实」。

## 与 paper-workflow / audit 的衔接

| 环节 | 谁做 | 怎么接 |
|---|---|---|
| 论文正文 | `paper-workflow` | `paper` 命令建标准项目，`project_context.md` 已种子 |
| 证据审计 | `paper-evidence-audit` | 审计开始时展开 `ledger.json`（`ledger_sources.py`），逐 prereg 做 delta |
| 质量评审 | `paper-review-team` | 不变；只评论文，不评研究记录 |
| 修改验收 | `paper-revise-loop` | 不变 |
| 构建 | `paper-workflow build` | 构建前 audit 必须 `PASS` |

**审计展开命令**（audit 的 lead 可直接用）：

```bash
uv run python .claude/skills/research-workflow/scripts/ledger_sources.py papers/<slug>/ledger.json
```

## 证据链

```text
论文断言
  → papers/<slug>/ledger.json
    → research/hNNN/prereg.md（判据）
    → research/hNNN/studies/sNNN/record.md（记录）
      → 产物路径 + sha256
    → registry/（来源、决策、许可）
```

一条 claim 追不到这条链，就不是「有证据」，是「有说法」。

## 脚本与参考

脚本（`scripts/`）：

| 脚本 | 用途 |
|---|---|
| `init_research.py` | 建项目骨架 |
| `new_unit.py` | `hypo` / `freeze` / `study` / `conclude` |
| `check_research.py` | 研究项目校验（退出码 1 = 有错误） |
| `seed_paper.py` | 建论文项目 + 种子 context + ledger |
| `ledger_sources.py` | 账本展开为审计证据源 |
| `_research_common.py` | 共享：定位、编号、front matter、章节、哈希 |

参考（`references/`）：

| 文档 | 用途 |
|---|---|
| `research-gates.md` | 六道门禁的判定细则 |
| `ledger-schema.md` | `ledger.json` 字段与路径规则 |

模板：

- `templates/research-project/` — 项目骨架。
- `templates/*.tpl` — 假设卡 / prereg / 研究记录 / 结论的实例模板。

**路径可移植性**：命令里的 `.claude/skills/research-workflow/scripts/` 按本仓库安装位置写；全局安装时改为 `~/.claude/skills/research-workflow/scripts/`，并把 `templates/research-project/` 复制到 `~/.claude/templates/`（或 skill 目录内）。`seed_paper.py` 会自动找 `paper-workflow/scripts/init_project.py`（仓库内或全局）。

## 风险与克制

- **骨架保持精简**：项目骨架只写每次开工都要照做的约束，解释留在本 skill 的文档里，不跟着骨架复制进每个项目。骨架变厚了就删，不加。
- **不把状态文件做成流水账**：`log/status.md` 只放当前状态（≤200 行），每轮覆盖；历史看 git log。
- **不替作者写叙事**：论文种子只搬运派生字段；贡献、定位、贡献表述必须作者写。
- **不要求所有研究都是实验**：六种研究类型；人文社科用 `archive` / `corpus` / `fieldwork`，不硬套实验。
- **不把 `check` 当评审**：`check` 只判规则可判的东西；研究设计好不好，归人。

## 项目结构

```text
<research-project>/
├── brief.md（研究简报）· CLAUDE.md · README.md · .gitignore
├── research/hNNN-<slug>/
│   ├── hypothesis.md · prereg.md · prereg.lock.json
│   ├── studies/sNNN-<slug>/record.md
│   └── conclusion.md
├── papers/<slug>/（paper-workflow 项目 + ledger.json）
├── registry/（sources.md · decisions.md · licenses.md）
├── log/（status.md · lessons/）
├── survey/ · standards/ · materials/ · scripts/
└── _scratch/（不入库）
```
