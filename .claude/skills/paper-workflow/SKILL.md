---
name: paper-workflow
description: 中文学术论文 AI 辅助写作编排器 - 10 阶段全生命周期（选题→投稿），各阶段按自带指南与脚本执行，含证据审计 / 概念图 / 可选预注册支线，附各节写作指南
argument-hint: '[命令] [参数]'
user-invocable: true
allowed-tools: 'Read, Write, Edit, Bash, AskUserQuestion, CronCreate'
version: 2.0.0
---

# Paper Workflow — 中文学术论文写作编排器

## 定位

本 skill 是**编排器**，不是全能执行体：串联 10 阶段，各阶段按路由表"实现"列执行——**自有阶段**（init/brainstorm/research/outline/write/figures/build/revise/archive + validate/verify）按自带的指南与脚本执行，多 agent 评审、修改验收和 audit 委托内置 skill。不委托外部 skill，不重复 `references/`、`scripts/` 与内置 skill 已实现的能力——这是单一信息源原则。

## 设计原则

- **规则有出处**：`references/` 里的各份指南以公开标准、官方文档或公开出版物为据，出处列在文末；写作中拿不准的事，回到这些出处核对。
- **写进正文的内容都有来路**：按 T 级标注来源（`evidence-labeling.md`），定稿只留能定位到材料、或经作者确认的内容；参考文献先在数据库里确认存在。
- **阶段之间靠检查把关**：`validate`、`verify`、`audit` 和各阶段的过关条件，是进入下一步之前要过的闸门。

## 10 阶段路由

| Stage | 命令 | 功能 | 输出物 | 实现 |
|---|---|---|---|---|
| 1 | `init` | 从模板创建项目 | 项目目录 + paper-config.json | 自有 `init_project.py` |
| 2 | `brainstorm` | 选题访谈（四道关 25 问，另按稿件类型加问） | project_context.md + interview-log.md | 自有，见 `brainstorming-guide.md`；预注册支线见 Stage 2.5 |
| 3 | `research` | 文献研究 | refs/ + 文献笔记 | 自有，见 `deep-research-guide.md` 与 `academic-search-guide.md`；有 prereg 时以其为导向 |
| 4 | `outline` | 论文大纲 | draft/paper.md 骨架 | 自有，见 `writing-workflow.md` |
| 5 | `write` | 逐节写作 | 完整初稿 | 自有，各节写法见 `section-rhetorical-moves/` |
| 6 | `figures` | 数据图 + 概念图 | figures/*.png | 数据图自有 `generate_figures.py`；概念图可选委托 AutoIllustrate（`figures --concept`） |
| 7 | `review` | 同行评审 + AI 腔检查 | 评审报告 + 修改路线图 | **建议前置 `audit`**；单 agent 自有 / 多 agent `/paper-review-team`（按类型组队 + 交叉验证）；防伪造 `verify` |
| 8 | `revise` | 按评审修改 | 修改稿 | 单 agent 自有，见 `quality-checklist.md` / 严格验收 `/paper-revise-loop` |
| 9 | `build` | md→docx + 交叉引用 | output/*.docx | 自有 `build_academic_docx.py` |
| 10 | `archive` | 版本快照 | _archive/vN/ | 自有 `archive_version.py` |

### 辅助命令

| 命令 | 功能 |
|---|---|
| `status` | 读 paper-config.json 显示当前阶段 |
| `doctor` | 检查脚本/参考文档/可选外部依赖的完整性（清单见下） |
| `validate` | 引文**编号**校验（快、离线，build 前置） |
| `verify` | 参考文献**真实性**校验（格式 + 存在性 + 撤稿，检测 AI 编造，评审用） |
| `audit` | 证据审计（断言↔证据，委托 `/paper-evidence-audit`；`audit refgap` 查引用缺口） |
| `empirical` | 预注册支线（按 `references/prereg-template.md` 写预注册并冻结） |
| `build-ppt` | 生成答辩 PPT（`slides/compile.js`） |
| `watchdog` | 进度监控 + 对齐验证 |

> **`validate` vs `verify`**：`validate`（`validate_citations.py`）查引文编号一致性；`verify`（`verify_references.py`）查参考文献真实性——Check A 格式合规（GB/T 7714 解析）+ Check B 存在性（Crossref/OpenAlex 在线核验）+ Check C 撤稿（Crossref 的更新记录里有撤稿声明，或只在 OpenAlex 核对上而它的记录被标成了已撤稿，都算必须处理；著录里已写明“已撤稿”的不算，只提示）。中文无 DOI 文献无法机器完全检测，需人工知网核实。

## 各阶段执行要点

### Stage 1 init
`/paper-workflow init -n "标题" -t journal-paper -a "作者" -j "期刊" -w 8000`
- `-t`：`journal-paper`/`thesis`/`essay`（默认 journal-paper）
- 动作：复制 `templates/{type}/` → 生成 paper-config.json → 建 draft/refs/figures/figures/concepts/research/output/
- **研究先行的项目不要在这里单独 init**：用 `/research-workflow paper` 在科研项目的 `papers/<slug>/` 下建，脚本会种子 context 与 `ledger.json`。

### Stage 2 brainstorm
按 `brainstorming-guide.md` 做选题访谈：四道关（选题 → 设计 → 论证 → 成文与发表）共 25 问，另按稿件类型加问 7 条，产出 `project_context.md` 和访谈记录 `interview-log.md`。**完成前对照指南里的「访谈完成自检表」逐项核对**；暂时答不出的标"待补"，写明缺什么、怎么补、谁来补、最晚何时补，不得静默跳过。

**研究先行的项目**（同级有 `ledger.json`）：先读账本展开的 hypothesis / study_record / registry_entry。`project_context.md` 的派生字段（假设、设计、材料、结果数字、边界）已由 `seed_paper.py` 写入，这类项目不从头访谈，只补研究问题的表述、贡献与定位、目标期刊、待补事项四样。派生字段原样保留，不改写数字，不重新发明研究设计；作者没有说的留空，不拿套话填。做法见指南「研究先行的项目」。

### Stage 2.5 empirical（可选支线）
`/paper-workflow empirical "<研究问题>"`：按 `references/prereg-template.md` 写 `research/prereg.md`（九节：研究问题、抽样、设计与变量、程序、分析计划、判据、先验接触声明、局限与风险、变更记录），作者过目后定稿留痕（`prereg.lock.json`）。产物是 Stage 3 的检索导向、Stage 5 的依据和 Stage 7 审计的对照源。**不改 10 阶段主线，不做实证的论文可跳过。**

> **论文优先 vs 研究优先**：Stage 2.5 适合「只想写一篇论文、动笔前补一份预注册」的项目；研究会长于论文的项目走 `/research-workflow`（研究简报 → 假设 → 研究记录 → 账本 → 论文），每条假设各有一份预注册。两边的预注册模板章节相同，判据都按三档写（支持 / 证伪 / 无法判定）。

### Stage 3 research
按两份指南自行执行，不委托外部 skill。已走 Stage 2.5 的，以 `research/prereg.md` 的研究问题、假设与对立解释为检索导向；研究先行的项目按 `deep-research-guide.md`「研究先行的项目」一节做定向检索。两份指南互补使用：`deep-research-guide.md` 讲**方法**（检索式怎样来、怎样筛选与评鉴、文献笔记与矩阵、研究缺口），`academic-search-guide.md` 讲**检索实操**（选哪个数据库、怎样调用接口、中文文献的检索现实与可选增强）。**中文文献发现可选增强**：在客户端配置秘塔 MCP（远程 HTTP，需自行申请 API Key），用 `metaso_web_search` 的 `paper` scope 补国际库覆盖盲区——安装与边界见 `academic-search-guide.md` §9。**铁律：AI 生成的参考文献必须经数据库确认存在后方可引用。**

### Stage 4 outline
读 project_context.md + 文献笔记 → 选框架（问题解决 / 案例分析 / 经验总结 / 比较研究 / 理论建构）→ 生成 draft/paper.md 骨架 → 用户确认锁定。见 `writing-workflow.md`。

### Stage 5 write
按 `section-rhetorical-moves/` 的分节指南逐节写作，不委托外部 skill。**来源标注**（`evidence-labeling.md`）：写进正文的每句话标 T 级——T1 材料、T2 确认、T3 推断、T4 补充；定稿只留 T1 和 T2。

### Stage 6 figures
- **数据图（默认）**：跑 `figures/generate_figures.py`（300dpi、中文 SimHei/SimSun、低饱和灰度安全；规范由脚本内置）。
- **概念图（可选，`figures --concept`）**：检测 `autoillustrate` 是否可用。已装则把方法节/系统说明导出为 brief（`.md`/`.txt`），调用 AutoIllustrate 生成可编辑 `.drawio` + PNG 到 `figures/concepts/`；未装则给安装引导（`npm install -g autoillustrate` + drawio desktop CLI），降级为 mermaid / drawio 手工模板。
- **边界**：AutoIllustrate 默认调用 OpenAI 图像模型（需 `OPENAI_API_KEY`），单图约 10–30 分钟；对英文方法学段落优化，**中文 brief 效果需人工校对图内文字**；投稿以 `.drawio` 导出的确定性 PNG 为准，AI 重绘版仅作参考。

### Stage 7 review
- **建议前置 `audit`**：`/paper-evidence-audit` 查断言↔证据一致性；FAIL 先修事实，再进评审
- 默认单 agent 按 `peer-review-simulation.md` 评审：基础四角色（主编 / 方法论专家 / 领域专家 / 魔鬼代言人）加按需角色，七个维度，产出评审表、处理决定和修改路线图；语言问题按 `ai-pattern-detection.md` 的 21 个模式检查
- 需真独立对抗评审 → `/paper-review-team`（按论文类型组队：基础 4 + 按需统计 / 复现 / 伦理，独立 agent 并行 + lead 显式交叉验证）
- **必跑** `verify` 防伪造

### Stage 8 revise
- 默认单 agent：读评审报告 → 按修改路线图逐项改（先致命、后严重、再一般）→ 改完重跑 `validate`/`verify`。验收见 `quality-checklist.md`
- **`audit` 的 findings 排在路线图最前**：CONTRADICTED / UNSUPPORTED 必须逐条处理；改完重跑 `audit` 确认未引入新的事实问题
- 需严格修改验收（独立核验评审意见改到位没）→ `/paper-revise-loop`（Worker 改 / Verifier 对抗核验，与 Stage 7 双模式对称）

### Stage 9 build
构建投稿版前必须 `audit` 为 `PASS`；`FAIL` 或 `INCOMPLETE` 都不得构建投稿版（`INCOMPLETE` 先修抽取、补证据源清单或重做覆盖率抽查，重跑至 `PASS`）。纯观点 / 随笔类（无事实断言）由作者确认后可豁免，并在构建记录中注明。
```
/paper-workflow build [--with-crossrefs]
```
调 `build_academic_docx.py --input draft/paper.md --output output/xxx.docx`（学术投稿格式：A4 / 宋体+Times New Roman / 黑体标题 / GB/T 7714 / 页码分段，规范由脚本实现）；`--with-crossrefs` 再调 `build_crossrefs.py` 注入 [n]→参考文献跳转。PPT 另用 `build-ppt`。

### Stage 10 archive
`/paper-workflow archive -m "版本说明"` → 快照到 `_archive/vN/` + 更新 config 版本号。

## 全局约束

**主张与材料**：核心主张拆成两到四条分主张，每条后面写着支撑它的材料（`brainstorming-guide.md` Q15）；关键词数量按目标期刊或学校的要求定；参考文献按首次引用顺序编号。

**来源标注**：所有内容按 T1–T4 标注来源（`evidence-labeling.md`），定稿只保留 T1 和 T2。

**阶段收尾自检**：每阶段完成后自问——本阶段的产物齐了吗？该读的输入都读了吗？有没有凭印象写进去的内容？还对着 `project_context.md` 里的研究问题吗？达到过关条件了吗？下一步做什么、卡在哪里？

**输入、过程、输出**：动手前确认输入齐全（`paper-config.json`、`project_context.md` 等）；写作中控制篇幅与引用密度（每节 ≤3000 字、引用密度 ≥1/段）；每份产物生成前先写明它要达到的标准。

**看门狗**：`/paper-workflow watchdog` → 进度 + 下一步 + 对齐验证。

**证据门禁**：`audit` 不为 `PASS` 不得进入 Stage 9 构建投稿版（纯观点 / 随笔类由作者确认后豁免）；`UNCHECKABLE` 仅限项目外非关键背景事实、不单独阻断 PASS；关键类型缺证据会判 `UNSUPPORTED`（FAIL），须补素材或收窄表述后重跑至 `PASS`；`verify` 退出码不是 0 不得生成投稿版：1 是有必须处理的问题，3 是有条目因接口不可用没能核实（先重跑；等不及就先人工核对）。

## 项目结构约定

```
论文项目/
├── paper-config.json     # 元数据（见下）
├── project_context.md    # 选题访谈的产出（Stage 2）
├── interview-log.md      # 访谈记录（Stage 2）
├── research/             # 预注册支线（Stage 2.5）：prereg.md + prereg.lock.json
├── draft/paper.md        # 唯一源文件
├── refs/                 # 参考文献 PDF + 笔记 + 文献矩阵（matrix.md）
├── figures/generate_figures.py
├── slides/               # 答辩 PPT（compile.js + slide-*.js）
├── output/               # 构建产物
└── _archive/vN/          # 版本归档
```

paper-config.json：
```json
{
  "title": "", "subtitle": "", "author": "", "affiliation": "",
  "target": "目标期刊/学校", "type": "journal-paper",
  "word_count": 8000, "citation_style": "GB/T 7714-2015", "version": 1,
  "current_stage": "init",
  "stages": {
    "init": { "status": "done", "at": "2025-06-14T10:30Z", "executor": "internal" }
  },
  "build": { "input": "draft/paper.md", "output_dir": "output/", "crossrefs": true, "toc": true }
}
```

**阶段进度追踪**：`current_stage` 记录当前所在阶段；`stages` 记录每阶段的完成状态。**每阶段完成时，执行者（脚本或 AI）必须更新该阶段条目**——这是 `watchdog` 做对齐验证的硬信号。`status` 命令读取并展示。

`stages` 条目格式：
- `status`：`done` / `in_progress` / `skipped`
- `at`：ISO 时间戳
- `executor`：`internal`（本 skill 直接执行）/ `team:skill-name`（多 agent 模式，如 `team:paper-review-team`）/ `external:skill-name`（作者自己指定委托的外部 skill；默认流程里没有）

**executor 的意义**：审计用——`status` 可展示"Stage 7 走了单 agent 评审还是多 agent 评审"；记成 `external:` 的阶段，由作者自己确认那个 skill 装没装，`doctor` 不检查。

## 脚本与参考文档

脚本（`scripts/`，`uv run python scripts/X.py`）：

| 脚本 | 用途 |
|---|---|
| `init_project.py` | Stage 1 初始化 |
| `build_academic_docx.py` | Stage 9 md→学术 docx（主） |
| `build_docx.py` | md→docx 备选路径（委托可选的 md-to-docx，未装时退到 pandoc）；主路径是 `build_academic_docx.py` |
| `build_crossrefs.py` | 引文交叉引用注入 |
| `validate_citations.py` | 引文编号校验（validate） |
| `verify_references.py` | 参考文献防伪造与撤稿检查（verify） |
| `_academic_db.py` | 共享：Crossref/OpenAlex 查询、DOI 提取、题名相似度 + GB/T 7714 归一化 |
| `archive_version.py` | Stage 10 归档 |

参考文档（`references/`）：

| 文档 | 用于 |
|---|---|
| `brainstorming-guide.md` | Stage 2 |
| `academic-search-guide.md` + `deep-research-guide.md` | Stage 3（互补：前者=检索实操与接口用法，后者=文献研究方法） |
| `writing-workflow.md` | Stage 4 |
| `section-rhetorical-moves/` | Stage 5 |
| `evidence-labeling.md` | 全程来源标注 |
| `prereg-template.md` | Stage 2.5 预注册模板 |
| `peer-review-simulation.md` / `ai-pattern-detection.md` | Stage 7 |
| `quality-checklist.md` | Stage 7-8 |
| `dynamic-workflows.md` | 何时启用 Claude Code 动态工作流 |

## doctor 检查清单

`/paper-workflow doctor` 逐项检查依赖，缺失分两档：

**必需（缺失阻塞对应阶段）**
- 本仓库：`scripts/*.py`、`references/*.md`、`templates/{journal-paper,thesis,essay}/`、`.claude/skills/paper-evidence-audit/`
- 外部 skill：无。10 个阶段都按本仓库的指南与脚本执行

**可选（缺失只提示，不报错）**
- `humanizer-cn`（降 AI 痕迹，可选；内置检查见 `ai-pattern-detection.md`）
- `md-to-docx`（备选的 md→docx 路径 `build_docx.py` 用；主路径 `build_academic_docx.py` 不需要）
- `research-workflow`（研究先行的项目的编排器；论文同级有 `ledger.json` 时，建议再跑 `/research-workflow check` 验账本哈希）
- `autoillustrate` CLI（Stage 6 概念图）、`drawio` desktop CLI
- `OPENAI_API_KEY`（AutoIllustrate 默认图像模型）
- `OPENALEX_API_KEY`、`CROSSREF_MAILTO`（`verify` 在线核验用，不设也能用：前者是 OpenAlex 的 API key，设了才有自己的额度；后者是联系邮箱，设了 Crossref 才走留给留了联系方式的请求的通道）

检查命令（项目级 `.claude/skills/` 与全局 `~/.claude/skills/` 都要看）：

```bash
ls .claude/skills/paper-workflow/scripts/*.py .claude/skills/paper-workflow/references/*.md
for s in paper-evidence-audit; do
  if [ -d ".claude/skills/$s" ] || [ -d "$HOME/.claude/skills/$s" ]; then echo "ok: $s"; else echo "MISSING: $s"; fi
done
for s in humanizer-cn research-workflow md-to-docx; do
  if [ -d ".claude/skills/$s" ] || [ -d "$HOME/.claude/skills/$s" ]; then echo "ok: $s"; else echo "optional missing: $s"; fi
done
# 研究先行项目：论文同级有 ledger.json 时，跑 research-workflow check 验账本
[ -f ledger.json ] && echo "ledger.json present — run /research-workflow check"
command -v autoillustrate || echo "optional missing: autoillustrate"
command -v drawio || echo "optional missing: drawio"
[ -n "$OPENAI_API_KEY" ] && echo "OPENAI_API_KEY set" || echo "optional missing: OPENAI_API_KEY"
[ -n "$OPENALEX_API_KEY" ] && echo "OPENALEX_API_KEY set" || echo "optional missing: OPENALEX_API_KEY"
[ -n "$CROSSREF_MAILTO" ] && echo "CROSSREF_MAILTO set" || echo "optional missing: CROSSREF_MAILTO"
```

---

> 来源与许可、致谢与论文类型说明见仓库 `README.md`；逐文件的来源见 `docs/provenance.md`。
