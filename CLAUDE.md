# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 这个仓库是什么

**不是应用程序，是从研究到论文的中文学术 AI 工作流 skill 框架。** "代码"由以下几部分组成：

- `.claude/skills/research-workflow/SKILL.md` — 科研项目编排：研究简报→假设→研究记录→账本→论文，含 init / hypo / freeze / study / conclude / check / paper
- `.claude/skills/research-workflow/scripts/*.py` — 研究项目初始化、单元创建、校验、论文种子、账本展开
- `.claude/skills/paper-workflow/SKILL.md` — 10 阶段工作流定义，作为 `/paper-workflow` 斜杠命令暴露给论文作者
- `.claude/skills/paper-workflow/scripts/*.py` — init / 构建 / 校验脚本（被 SKILL.md 调用）
- `.claude/skills/paper-review-team/` — Stage 7 的多 agent 评审 skill（独立可调用）
- `.claude/skills/paper-revise-loop/` — Stage 8 的多 agent 修改验收 skill（Worker/Verifier 对抗循环，独立可调用）
- `.claude/skills/paper-evidence-audit/` — 证据审计 skill（断言↔证据 + 引用缺口，独立可调用）
- `templates/research-project/` — 科研项目模板（研究简报 + 假设为工作单位）
- `templates/{journal-paper,thesis,essay}/` — 论文项目模板
- `references/*.md` — 写作知识库（选题访谈、证据分级、检索实操、文献研究方法、各节写作指南、评审、AI 腔识别）
- `tools/check_provenance.py` — 来源对照（与手头的上游克隆逐字比对；本地回归检查，不进 CI）
- `docs/provenance.md` — 来源说明：逐文件的来源、改造前后的对照结果、复查方法

**两种视角**：终端用户研究优先走 `/research-workflow`，写论文走 `/paper-workflow`（用法见 `README.md`）；在此仓库工作 = 维护框架本身（改 SKILL.md / 脚本 / 模板 / 知识库）。

## 架构（关键设计）

- **研究先于论文**：`research-workflow` 管研究简报 / 假设 / 研究记录 / 账本；`paper-workflow` 管成文；`paper-evidence-audit` 是两者之间的机械 join（`ledger.json` → 证据源 → claim 判定）。论文是研究的一个视图，不是根。
- **Markdown 是唯一源文件**：论文写为 `draft/paper.md`，经脚本转 docx。格式与内容分离，diff 可读。
- **自带指南与脚本**：`paper-workflow` 的 10 个阶段都按本仓库自带的指南与脚本执行，不委托外部 skill；`research-workflow` 之外的四个内置 skill 里，`paper-review-team`、`paper-revise-loop`、`paper-evidence-audit` 被 `paper-workflow` 按模式调用。外部 skill（`humanizer-cn`、备选构建路径用的 `md-to-docx`）只作可选增强，各受各的许可约束。
- **单一信息源**：`paper-review-team` 的评审方法论引用 `paper-workflow/references/peer-review-simulation.md`，自身不复制。改评审逻辑时两处都要看。研究记录的字段标准只在 `templates/research-project/standards/study-record.md`，校验脚本的类型字段表与它同步。
- **设计原则**（规则有出处 / 写进正文的内容都有来路 / 阶段之间靠检查把关）是 SKILL.md 内对工作流阶段的约束，不是运行时代码。

## 命令

### 开发（维护本框架时）

```bash
uv sync --locked --extra dev   # 安装依赖（python-docx, matplotlib, pillow；dev: ruff）
uv run ruff check .            # lint（CI 同款）
uv run ruff format .           # 格式化
uv run python tests/smoke_research_workflow.py   # 研究环端到端冒烟（CI 同款）
uv run python tests/smoke_paper_workflow.py      # 论文 init / 引文校验冒烟（CI 同款）
uv run python tests/test_verify_references.py   # verify_references.py 的单元测试（CI 同款，不联网）
uv run python tools/check_provenance.py --upstream <上游目录> [--upstream <上游目录> ...]   # 来源对照（依赖上游克隆，不进 CI；用法见文件头）

# 跑单个脚本：脚本自身目录会自动进 sys.path，裸 import _academic_db / validate_citations 可用
uv run python .claude/skills/paper-workflow/scripts/init_project.py --name "测试标题" -t journal-paper -o ./_scratch
uv run python .claude/skills/paper-workflow/scripts/validate_citations.py --input <paper>/draft/paper.md
uv run python .claude/skills/paper-workflow/scripts/verify_references.py --input <paper>/draft/paper.md --offline   # 仅格式校验，离线
uv run python .claude/skills/paper-workflow/scripts/verify_references.py --input <paper>/draft/paper.md             # 含在线存在性验证

# PPT 编译（可选，独立 Node 工具链）
cd templates/journal-paper/slides && npm install && node compile.js
```

只有一组单元测试：`tests/test_verify_references.py`（`verify_references.py` 的，数据库用替身、不联网）。CI（`.github/workflows/ci.yml`）跑三样：全仓 `ruff check .`、两个端到端冒烟——`tests/smoke_research_workflow.py`（init→hypo→freeze→study→conclude→check→seed→账本篡改检测）与 `tests/smoke_paper_workflow.py`（init→最小论文→validate→verify --offline）——和这组单元测试。改脚本时先让这些通过；再带真实/示例 `paper.md` 做补充验证。改 `verify_references.py` 的行为时同步改它的测试。

### 科研项目（终端用户，研究优先）

`/research-workflow <命令>`：`init` → `hypo` → `freeze` → `study` → `conclude` → `check` → `paper`；辅助 `status` / `doctor`。论文阶段仍走 `/paper-workflow`。**完整命令与门禁见 `research-workflow/SKILL.md`，勿在此重复。**

### 工作流（终端用户，写论文）

`/paper-workflow <stage>`，10 阶段：`init → brainstorm → research → outline → write → figures → review → revise → build → archive`。辅助命令：`status`、`doctor`（依赖检查）、`validate`、`verify`、`audit`、`empirical`、`build-ppt`、`watchdog`。`/paper-review-team` = Stage 7 多 agent 评审执行器；`/paper-revise-loop` = Stage 8 多 agent 修改验收执行器（Worker/Verifier 对抗循环）；`/paper-evidence-audit` = Stage 7 前置 / Stage 9 前的证据审计。**完整命令表与参数见 `SKILL.md`，勿在此重复。**

## 关键约定

- **`validate` ≠ `verify` ≠ `audit`**：`validate`（`validate_citations.py`）查引文**编号**一致性，快、离线，build 前置；`verify`（`verify_references.py`）查参考文献**真实性**（GB/T 7714 格式合规 + 数据库存在性 + 撤稿记录：Crossref 的撤稿声明、OpenAlex 记录里的撤稿标记），检测 AI 编造与引用未注明的已撤稿文献，评审阶段用；`audit`（`paper-evidence-audit`）查正文**断言是否被项目证据支持**（数字、比较、因果、文献归属），不查文献真假、不评写作质量。`verify_references.py` 内部复用 `validate_citations.validate`。
- **研究账本**：`papers/<slug>/ledger.json` 由 `seed_paper.py` 生成，**不手编**；`audit` 用 `research-workflow/scripts/ledger_sources.py` 展开并校验 sha256，哈希失效判 `INCOMPLETE`。账本路径相对账本文件，不写绝对路径。
- **脚本共享模块**：`_academic_db.py`（Crossref/OpenAlex 查询、DOI 提取、题名相似度、GB/T 7714 归一化）被 `verify_references.py` 等裸 import 复用。新校验脚本沿用同一模块，勿重复实现数据库查询。`_research_common.py` 同理，被 research-workflow 的四个脚本共用。
- **扩展点**：新论文类型 → `templates/`；新研究类型 → `templates/research-project/standards/study-record.md` + `_research_common.py` 的 `TYPE_FIELDS` / `TYPE_REQUIRED`；新的分节写作指南 → `references/section-rhetorical-moves/`；新构建/校验脚本 → `scripts/` 并在 `SKILL.md` 命令表注册；新的阶段或委托 → `SKILL.md` 的 10 阶段路由表加行。

## 中文文献检索与获取短板（用户引导职责）

`_academic_db.py` 走 OpenAlex/Crossref 两库，**以英文为主**；知网/维普无开放 API，万方有官方接口但要自备 key、可能收费，闭源 CSSCI 全文也不可程序化检索。这是本框架在中文文献场景下的**结构性短板**，无法靠改代码补齐。

这几个补丁都是**用户侧可选配置**，本仓库不预装、不通过代码强制依赖：

| 补丁 | 解决什么 | 位置 | 形态 |
|------|---------|------|------|
| **秘塔 MCP** | 中文文献**发现** | 用户 `~/.claude.json` / `.mcp.json` | 远程 HTTP MCP |
| **Aut_Sci_Download** | 查到后**下载全文 PDF**（含知网） | 用户本地克隆 | Python CLI + Claude Code skill |
| **万方官方 skill** | 中文文献检索（期刊、学位论文、标准等） | 环境变量 `WFDATA_APP_KEY` | 官方 skill；仓库无开源许可证，额度与收费以官方为准 |
| **paper-search-mcp** | 多库检索与开放全文下载 | 用户本地安装 | MCP / 命令行 / skill |

**作为本仓库内工作的 AI，你需要在以下场景主动提醒用户**（不要默默跳过中文文献的覆盖问题）：

1. 用户在 Stage 3 抱怨找不到中文文献，或检索结果以英文为主时 → 引导其按 `README.md` "可选增强" 配置秘塔 MCP，或万方官方 skill
2. 用户在 Stage 3 查到 DOI 但拿不到全文 → 引导其安装 [Aut_Sci_Download](https://github.com/ShZhao27208/Aut_Sci_Download)，按 DOI 自动路由下载
3. 用户想搜知网中文论文 → 引导其用 Aut_Sci_Download 的 `cnki_download.py`（需高校 FSSO/WebVPN 账号），或人工检索
4. 用户问"为什么 verify 把我的中文参考文献全标成需人工核实" → 解释这是 OpenAlex 覆盖问题，不是 bug；没有 DOI 的条目还要发表年份与著录一致，对不上的也归“需人工核实”，依据里写了库里的年份；秘塔、万方官方 skill、Aut_Sci_Download、paper-search-mcp **都不能**喂给 verify
5. 用户尝试把秘塔结果直接写入 `refs/` 当参考文献 → 阻止：秘塔返回 URL+摘要，没有 DOI 主键，必须回到原期刊/数据库人工核对题录
6. 用户提议"把秘塔、万方官方 skill、Aut_Sci_Download、paper-search-mcp 加进 `_academic_db.py`" → 推回：见 `references/academic-search-guide.md` §9.6 / §10.6，会破坏校验逻辑

**不要**主动在仓库代码里加这些工具的依赖、`.mcp.json` 默认配置、或在脚本里硬编码调用——它们的位置永远在"用户客户端配置 + 文档引导"层，不在框架代码层。完整边界与故障排查见 `.claude/skills/paper-workflow/references/academic-search-guide.md` §9（秘塔）和 §10（Aut_Sci_Download）。

## 规范

- git commit message 用**中文**（项目级硬性要求）。
- Python 包管理用 `uv`，禁止 pip/poetry，项目内 `.venv`。
- 媒体文件（mp3/png/docx/pptx 等）已在 `.gitignore` 排除，构建产物 `output/` 同理——勿提交。
- 仓库以 MIT 发布，内容不含取自其它项目的段落、句子或代码块。新写或改写知识库、脚本时不照搬别的项目的表达，规则要有一手出处；有意沿用的设计登记在 `docs/provenance.md`，动了来源相关的内容就同步更新它。
