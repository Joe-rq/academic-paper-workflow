# Academic Paper Workflow

[![CI](https://github.com/Joe-rq/academic-paper-workflow/actions/workflows/ci.yml/badge.svg)](https://github.com/Joe-rq/academic-paper-workflow/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)

从研究简报到投稿归档的中文学术工作流。研究账本把每条假设、冻结判据、研究记录和结论接到论文断言；证据审计检查正文断言是否被这些证据支持；参考文献核验检查 GB/T 7714 格式、Crossref/OpenAlex 中的存在性记录和撤稿标记。评审与修改默认使用单 agent；需要严格独立把关时，可启用多 agent 评审和修改验收。文献核验用于帮助发现疑似编造和未注明的已撤稿文献；数据库查不到不等于不存在，投稿前仍需人工核验。

研究项目的论文数字从账本取；纯写作项目没有账本，由作者维护数字与来源。叙事由作者写。手上有研究线，用 `research-workflow`；只写一篇论文，用 `paper-workflow`。

## 从研究到投稿

```mermaid
---
config:
  flowchart:
    wrappingWidth: 280
    minNodeWidth: 0
    rankSpacing: 36
    nodeSpacing: 20
    padding: 8
---
flowchart LR
  research["研究环<br/>简报 → 假设与冻结判据<br/>研究记录 → 三态结论"] --> ledger["研究账本<br/>ledger.json"]
  paperOnly["只写论文"] --> draft["draft/paper.md"]
  ledger --> draft
  draft --> checks["证据审计<br/>评审与修改<br/>可选多 agent 严格把关<br/>文献核验：编造与撤稿"] --> docx["md → docx"]
```

研究环把简报、假设、研究记录和三态结论收成 `ledger.json`。只写论文从 `paper-workflow init` 进入 `draft/paper.md`。两条路在投稿前都经过证据审计、参考文献核验和构建；Stage 7/8 默认使用单 agent 评审与修改，需要严格独立把关时可启用 `/paper-review-team` 与 `/paper-revise-loop`。证伪的假设留在账本里；假设如何演进，见下方「研究环（研究优先）」。

## 两种用法

| 你是 | 入口 | 产出 |
|---|---|---|
| 手上有一条研究线，论文只是其中一个产出 | `/research-workflow init` | 研究简报 / 假设 / 研究记录 / 账本 → `papers/<slug>/` |
| 只想写一篇论文 | `/paper-workflow init` | 10 阶段成文链 |

两者共用证据审计与构建链；研究项目里的论文仍是标准 `paper-workflow` 项目。

## 快速开始

五个 skill 都在 `.claude/skills/`。用 [Claude Code](https://code.claude.com/docs/en/overview) 打开本仓库后，下面的斜杠命令即可用。构建和校验脚本需要 Python 3.11+ 与 [uv](https://docs.astral.sh/uv/getting-started/installation/)。

```bash
git clone https://github.com/Joe-rq/academic-paper-workflow.git
cd academic-paper-workflow
uv sync --locked
```

```text
# 研究优先：建科研项目
/research-workflow init -n "研究项目名" --question "一句话研究问题"

# 只写论文：建论文项目
/paper-workflow init -n "论文标题" -t journal-paper
```

`init` 会打印新建项目目录。后续项目命令都要先进入该目录：

```bash
cd "<init 输出的项目目录>"
```

研究项目先填 `brief.md`，再走 `hypo` → `freeze` → `study` → `conclude` → `check` → `paper`。只写论文则从 `brainstorm` 进入下面的 10 阶段。

## 特点

- **研究账本** —— `research-workflow` 把每条假设、冻结判据、研究记录与结论接成 `papers/<slug>/ledger.json`；论文断言可追到具体记录与产物哈希，不是「我记得那个数」。
- **假设为工作单位** —— 每条假设各占一个 `research/hNNN-<slug>/`，证伪也完整；六种研究类型（实验 / 语料 / 田野 / 档案 / 形式化 / 仿真），不把人文社科排除在外。
- **论文是视图** —— 论文不拥有证据；研究项目的数字从账本取，纯写作项目由作者维护数字与来源，叙事由作者写。
- **可选多 agent 评审-修改闭环** —— Stage 7 按论文类型动态组队（基础 4：主编 / 方法论 / 领域 / 魔鬼代言人，按需加统计 / 复现 / 伦理），独立上下文并行对抗评审，汇总时做显式交叉验证；Stage 8 由 Worker/Verifier 对抗循环独立验收修改。突破单 agent 串行扮演多角色的"伪独立评审"，评审与修改都有真独立的对抗把关。
- **证据审计** —— `audit` 把正文断言拆成 claim 表，逐条对照项目证据（研究账本、数据、文献笔记、预注册、图表源），输出 PASS / FAIL / INCOMPLETE；`refgap` 检测写后引用缺口。补上 `verify` 查不到的一层：引用存在 ≠ 引用支持那句话。
- **10 阶段全流程** —— 从选题头脑风暴到投稿归档，覆盖期刊论文 / 毕业论文 / 征文。
- **中文论文原生** —— GB/T 7714 引用格式、21 条中文 AI 腔自查清单、中文文献检索补丁（秘塔 MCP / 知网下载引导）。
- **Markdown 即唯一源** —— 论文写为 `draft/paper.md`，格式与内容分离，git diff 可读、版本可控，脚本转 docx。
- **防 AI 编造参考文献** —— `verify` 对每条参考文献做 GB/T 7714 格式合规 + Crossref/OpenAlex 数据库存在性双重核验，再查有没有撤稿（Crossref 的撤稿声明、OpenAlex 记录里的撤稿标记），专治 AI 杜撰文献，也拦得下引用已撤稿文献。
- **自带指南与脚本** —— 文献检索、写作、构建都按仓库自带的指南和脚本执行，10 个阶段不依赖外部 skill；多 agent 评审、修改验收、证据审计是仓库内的三个独立 skill。

## 本地检查（与 CI 一致）

```bash
uv sync --locked --extra dev
uv run ruff check .
uv run python tests/smoke_research_workflow.py
uv run python tests/smoke_paper_workflow.py
uv run python tests/test_verify_references.py
```

CI（GitHub Actions）在 push / PR 时跑同样的 lint、两个端到端冒烟和一组单元测试；不联网、不构建 docx。

来源对照 `tools/check_provenance.py` 依赖上游克隆，只在本机跑，不进 CI；用法见 [docs/provenance.md](docs/provenance.md)。

## 10 阶段工作流

```
Stage 1  [init]       项目初始化    → 从模板创建论文项目
Stage 2  [brainstorm] 选题访谈        → 四道关 25 问，另按稿件类型加问（可选预注册支线 → prereg）
Stage 3  [research]   文献研究      → 按两份检索指南执行
Stage 4  [outline]    大纲设计      → 生成论文大纲
Stage 5  [write]      分节写作      → 按分节写作指南逐节写作
Stage 6  [figures]    图表制作      → matplotlib 数据图 / 可选概念图（AutoIllustrate）
Stage 7  [review]     同行评审      → 建议前置 audit → /paper-review-team（多agent）
Stage 8  [revise]     修改迭代      → /paper-revise-loop（多agent）/ 根据评审意见修改
Stage 9  [build]      构建输出      → md→docx + 交叉引用
Stage 10 [archive]    归档定稿      → 版本快照
```

## 研究环（研究优先）

```
brief → survey → hNNN（假设 + 冻结判据）→ sNNN（研究记录）→ conclusion（支持/证伪/无法判定）
                       ↑                                      │
                       └──────────── evolve ←─────────────────┘

hNNN + sNNN ──ledger.json──→ papers/<slug>/ → paper-workflow（10 阶段）
```

每条假设各是一个工作单元，证伪也保留。论文阶段仍走上面的 10 阶段，只是 `project_context.md` 由账本种子、数字从研究记录取。

## 架构

```
academic-paper-workflow/
├── .github/workflows/ci.yml        # lint + 端到端冒烟 + 单元测试
├── .claude/skills/
│   ├── research-workflow/          # 科研项目编排器（研究简报→假设→研究记录→账本→论文）
│   │   ├── SKILL.md
│   │   ├── references/             # 门禁 + 账本 schema
│   │   ├── scripts/                # init / new_unit / check / seed_paper / ledger_sources
│   │   └── templates/              # 假设卡 / prereg / 研究记录 / 结论
│   ├── paper-workflow/             # 主 Skill（10 阶段工作流）
│   │   ├── SKILL.md                # 工作流定义
│   │   ├── references/             # 写作知识库
│   │   └── scripts/                # 构建脚本
│   ├── paper-review-team/          # 多 agent 评审团队（Stage 7 增强）
│   │   └── SKILL.md                # 动态组队 + 显式交叉验证
│   ├── paper-revise-loop/          # 多 agent 修改验收（Stage 8 增强）
│   │   └── SKILL.md                # Worker/Verifier 对抗循环
│   └── paper-evidence-audit/       # 证据审计（账本展开 + 断言↔证据 + 引用缺口）
│       ├── SKILL.md
│       └── references/             # 审计标准 + 报告契约
├── templates/                      # 项目模板
│   ├── research-project/           # 科研项目（研究简报 + 假设为工作单位）
│   ├── journal-paper/              # 期刊论文
│   ├── thesis/                     # 毕业论文
│   └── essay/                      # 征文
├── tests/                          # smoke_research_workflow.py / smoke_paper_workflow.py / test_verify_references.py
└── docs/                           # 文档
```

## 来源与许可

本仓库以 MIT 协议发布（根目录 `LICENSE`），不含取自其它项目的段落、句子或代码块。构建链（md→docx、交叉引用、引文校验）与迭代模式来自作者的实际论文项目。设计上参照过下列项目，沿用的是做法与划分方式，不是表达：

| 参照的项目 | 作者 | 协议 | 沿用的做法 |
|---|---|---|---|
| [codex-claude-academic-skills](https://github.com/zLanqing/codex-claude-academic-skills) | zLanqing | MIT | 选题访谈覆盖的主题范围；四级证据的划分与顺序 |
| [academic-research-skills](https://github.com/Imbad0202/academic-research-skills) | Cheng-I Wu | CC BY-NC 4.0 | 评审的四个基础角色与"独立评审 → 汇总 → 决定与路线图"三阶段；修改验收先逐项核验；文献缺口里的证据、方法、理论三类；参考文献核验的状态划分；质量自评表的形式 |
| [Humanizer-zh](https://github.com/op7418/Humanizer-zh) | 歸藏 | MIT | AI 腔识别指向的一部分语言现象 |
| [AI-Scientist-v3](https://github.com/SakanaAI/AI-Scientist-v3) | SakanaAI | Apache-2.0 | 证据审计的流程构想：断言拆成表、逐条对照证据；写后的引用缺口检测 |
| 42ailab 的 aias-meta、aias-rd（42plugin 套包） | 活水AI实验室 | 42plugin Team License | 研究以假设为工作单位；判据开跑前冻结并校验哈希 |

逐文件的来源、改造前后的对照结果和复查方法见 [`docs/provenance.md`](docs/provenance.md)。

## 依赖 Skill

10 个阶段不需要外部 skill。下面两项只作可选增强，不装也能走完主流程：

- `humanizer-cn` — 降 AI 检测（Stage 7-8；内置检查见 `ai-pattern-detection.md`）
- `md-to-docx` — 备选的 md→docx 路径（`build_docx.py`）；主路径用自带的 `build_academic_docx.py`

## 内置增强 Skill

本项目自带以下 skill，无需额外安装：

- `research-workflow` — 科研项目编排器。`init` 建项目骨架；`hypo` / `freeze` / `study` / `conclude` 管假设与研究记录；`check` 验判据哈希、记录完整性与账本；`paper` 生成 `papers/<slug>/` 与 `ledger.json`，并种子 `project_context.md`。研究优先时用它，论文阶段仍交给 `paper-workflow`。
- `paper-workflow` — 主工作流（10 阶段）
- `paper-review-team` — 多 agent 同行评审。按论文类型动态组队（基础 4：主编 / 方法论 / 领域 / 魔鬼代言人，按需加统计 / 复现 / 伦理），独立上下文并行评审，汇总时做显式交叉验证，突破单 agent 串行扮演的"伪独立评审"。Stage 7 质量验收时调用 `/paper-review-team`。
- `paper-revise-loop` — 多 agent 修改验收。Worker 按评审路线图逐条改稿，独立的 Verifier 对抗核验"改到位没"，收敛（重试预算 + 死锁检测 + 升级人工）破解单 agent 自改自验的"护短"。Stage 8 严格验收时调用 `/paper-revise-loop`，与 `/paper-review-team` 形成 review→revise 闭环。
- `paper-evidence-audit` — 证据审计。把正文断言拆成 claim 表，逐条对照项目证据；有 `ledger.json` 时先展开研究账本并校验 sha256，逐 prereg 做 delta，哈希失效判 `INCOMPLETE`。输出 `PASS / FAIL / INCOMPLETE` 与结构化 findings；`refgap` 模式只看引用缺口、不检索。Stage 7 前置 / Stage 9 前门禁调用 `/paper-evidence-audit`。

## 可选增强

### 中文文献发现：秘塔 MCP

Stage 3 内置的三大库（OpenAlex / Semantic Scholar / Crossref）收录的以英文文献为主，中文期刊论文不一定查得到；知网没有开放 API，万方的接口要自己申请 key——这是本框架在中文文献检索上的已知短板。

如果你写中文论文且常引中文期刊，**强烈建议**接入秘塔 AI 搜索的官方 MCP 作为补充：

```jsonc
// 加到 ~/.claude.json 或项目 .mcp.json
{
  "mcpServers": {
    "metaso": {
      "url": "https://metaso.cn/api/mcp",
      "headers": { "Authorization": "Bearer ${METASO_API_KEY}" }
    }
  }
}
```

- API Key 申请：<https://metaso.cn/search-api/api-keys>（需注册）
- 远程 HTTP MCP，**不需要 pip/npm 装本地 server**
- 详细配置、调用示例、能力边界（什么能补、什么补不了）见 [academic-search-guide.md](.claude/skills/paper-workflow/references/academic-search-guide.md) §9

**用法定位**：秘塔只用作"中文文献发现"，**不替代**知网博硕/闭源 CSSCI 全文的人工核实，**也不参与** Stage 7 的 `verify_references.py` 真实性校验。

### 中文文献检索与全文：万方官方 skill

万方数据有官方开放平台，并发布了给智能体用的 skill [wfdata-open-skills](https://github.com/wanfangdata/wfdata-open-skills)：`wfdata_query` 按关键词检索，`wfdata_vector_search` 做全文语义检索，`wfdata_get_doc` 取文献详情。可检索的资源有中文与英文期刊、学位论文、会议论文、专利、标准、科技报告、法规等。

- APP_KEY 的申请：登录 [www.wfdata.com](https://www.wfdata.com)，在 skill 详情页订阅，到“我的订阅”里管理；配进环境变量 `WFDATA_APP_KEY`
- 仓库里没有开源许可证，接口的额度与收费以万方官方说明为准
- 它的接口文档里写的地址是 http；https 同样可用，带着 key 的请求请走 https
- 用法与接口细节以它的 README 和 `skills/wfdata-search/references/api-catalog.md` 为准

**用法定位**：只做“中文文献检索”，补 OpenAlex 与秘塔覆盖不到的期刊、学位论文与标准；不做参考文献校验（仍用 `verify_references.py`），检索结果写入参考文献前仍要人工核对题录。

### 论文全文下载：Aut_Sci_Download

Stage 3 查到文献元数据（DOI/题名）后，如何获取全文 PDF？本框架不内置下载能力。[Aut_Sci_Download](https://github.com/ShZhao27208/Aut_Sci_Download)（MIT 协议）根据 DOI / arXiv ID / PMID 自动路由到 8 个数据源下载 PDF，**包括知网**（需高校 FSSO/WebVPN 账号）。

```bash
# 安装
git clone https://github.com/ShZhao27208/Aut_Sci_Download.git
cd Aut_Sci_Download && pip install -r requirements.txt

# 配置 API Key（存入 ~/.aut-sci-download/.env）
# Elsevier / Springer / IEEE / Unpaywall 各需免费 Key
# 详见 https://github.com/ShZhao27208/Aut_Sci_Download
```

- 支持：Elsevier / Springer / IEEE / arXiv / Unpaywall / Semantic Scholar / PubMed / **知网**
- 知网中文检索 + 下载需高校账号（FSSO 统一认证或 WebVPN）
- 仓库自带 Claude Code skill（`.claude/skills/sci-download.md`），克隆后即可在对话中调用
- 详细配置、路由逻辑、能力边界见 [academic-search-guide.md](.claude/skills/paper-workflow/references/academic-search-guide.md) §10

**用法定位**：只做"下载全文"，不做文献发现（搜文献仍用 OpenAlex/秘塔），不做参考文献校验（仍用 `verify_references.py`）。

### 多库检索与开放全文：paper-search-mcp

Stage 3 内置的三个库要分别调接口。[paper-search-mcp](https://github.com/openags/paper-search-mcp)（openags，MIT 协议）把多个源打包在一起：`search_papers` 并发查多个源并去重，`download_with_fallback` 沿出版者的开放获取链接依次尝试下载全文。数据源有 Crossref、OpenAlex、Semantic Scholar、arXiv、PubMed、Europe PMC、CORE、DOAJ、Unpaywall 等；各源能不能搜、能不能下全文，它的 README 里有一张逐源实测的能力表。

- 三种用法：Claude Code skill（`uv tool install paper-search-mcp`，再把仓库里的 `claude-code/SKILL.md` 放进 `~/.claude/skills/paper-search/`）、MCP 服务、命令行 `paper-search`
- API key 都是可选的：不设也能用，设了 Semantic Scholar、CORE 等源的限制更宽
- 下载只在拿到的文件确实是 PDF 时才报告成功；全文取自开放获取与出版者允许的来源
- 安装与配置以它的 README 为准

**用法定位**：只做“检索与下载”，查到的题录和本工作流脚本查到的一样只是线索；不做参考文献校验（仍用 `verify_references.py`）。

### 概念图生成：AutoIllustrate

数据图由 `figures/generate_figures.py` 生成，但中文论文常见的**研究框架图 / 技术路线图 / 模型结构图**一直是空白。[AutoIllustrate](https://github.com/SakanaAI/AutoIllustrate)（SakanaAI，Apache-2.0）把方法节或系统说明转成可编辑的 `.drawio` + PNG，正好补这一块。

```bash
# 安装（需 Node ≥22、drawio desktop CLI、claude CLI、OPENAI_API_KEY）
npm install -g autoillustrate
drawio --version   # 确认 drawio desktop CLI 在 PATH

# 在论文项目中
/paper-workflow figures --concept
# 或直接调用
autoillustrate figures/concepts/brief.md \
  --prompt "请把本文的研究框架画成单面板概念图，用于论文正文" \
  --mode medium --output figures/concepts/fig_framework.png
```

- 输出：`full_figure.drawio`（可继续编辑）+ 确定性导出 PNG + AI 重绘 PNG
- **边界**：面向英文方法学段落优化，中文 brief 需人工校对图内文字；默认调用 OpenAI 图像模型，单图约 10–30 分钟；投稿以 `.drawio` 导出的确定性 PNG 为准，AI 重绘版仅作参考
- 未安装时 `figures --concept` 会给出安装引导，并降级为 mermaid / drawio 手工模板，不阻塞主流程

### 预注册支线（Stage 2.5）

如果论文是实证研究（教育实验、社科调查、计算实验），Stage 2 之后可走一条可选的预注册支线，在检索和动笔之前把研究问题、假设与判据写定。支线由本仓库自带，不需要另装 skill：

```bash
/paper-workflow empirical "研究问题"
```

产物是 `research/prereg.md`（按 `paper-workflow/references/prereg-template.md` 的九节写）和作者过目后的定稿留痕 `prereg.lock.json`。它是 Stage 3 的检索导向、Stage 5 的依据和 Stage 7 审计的对照源。

**边界**：不做实证的论文可完全跳过。研究会长于论文的项目改用 `/research-workflow`，每条假设各有一份预注册；预注册里写下的假设是待检验的提案，开跑并宣判之前不是结论。

## 支持的论文类型

| 类型 | 模板 | 说明 |
|------|------|------|
| `journal-paper` | 期刊论文 | 6000-10000字，GB/T 7714 引用格式 |
| `thesis` | 毕业论文 | 30000+字，完整论文结构 |
| `essay` | 征文 | 3000-8000字，较灵活的结构 |

研究先行的项目不是第四种论文类型：先用 `templates/research-project/` 建科研项目，论文再从 `papers/<slug>/` 派生。

## 致谢

感谢"来源与许可"一节所列项目的作者。工作流可以调用、需要另行安装的外部 skill 与工具不在本仓库内，各受各的许可约束，其中包括 [Aut_Sci_Download](https://github.com/ShZhao27208/Aut_Sci_Download)（ShZhao27208，MIT，按 DOI 下载全文）与 [AutoIllustrate](https://github.com/SakanaAI/AutoIllustrate)（SakanaAI，Apache-2.0，概念图生成），以及“可选增强”一节提到的 [paper-search-mcp](https://github.com/openags/paper-search-mcp)（openags，MIT，多库检索与开放全文）和 [wfdata-open-skills](https://github.com/wanfangdata/wfdata-open-skills)（万方数据官方，万方接口的 skill）。

## 联系方式

对本项目或论文工作流有任何想法、疑问，欢迎联系：**qrq-hit@foxmail.com**
