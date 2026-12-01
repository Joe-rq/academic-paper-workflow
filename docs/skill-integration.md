# Skill 集成指南

本工作流自带五个 skill，10 个阶段不需要外部 skill。本文档说明内置 skill 的调用方式，以及可选增强怎么安装和配置。

## 内置 Skill（无需安装）

以下 skill 随项目自带，开箱即用：

### research-workflow（科研项目编排）

**用途**：研究先行的项目的入口——研究简报、假设、研究记录、账本、论文种子

**说明**：用 `hNNN` 假设卡 + 冻结判据 + `sNNN` 研究记录 + `ledger.json` 账本，把论文断言接到研究证据。论文阶段交给 `paper-workflow`，证据审计交给 `paper-evidence-audit`。

**调用方式**：

```bash
/research-workflow init -n "项目名"
/research-workflow hypo "可证伪的假设"
/research-workflow freeze h001
/research-workflow study h001 --type experiment
/research-workflow conclude h001 --status supported
/research-workflow check
/research-workflow paper "论文标题"
```

---

### paper-review-team（多 agent 评审）

**用途**：Stage 7 同行评审的多 agent 增强执行器

**说明**：组建 4 个真正独立的评审 agent 并行评审（主编/方法论专家/领域专家/魔鬼代言人），突破单 agent 串行扮演的"伪独立"。评审维度引用 `paper-workflow/references/peer-review-simulation.md`，不重复定义。

**调用方式**：

```bash
/paper-review-team draft/paper.md
```

---

### paper-revise-loop（多 agent 修改验收）

**用途**：Stage 8 严格修改验收的增强执行器

**说明**：Worker 按 `review-report.md` 的修改路线图逐条改，独立 Verifier 对照完成标准逐条核验"改到位没"，N=2 未收敛则升级人工。与 `paper-review-team` 形成 review→revise 闭环。

**调用方式**：

```bash
/paper-revise-loop draft/paper.md
```

---

### paper-evidence-audit（证据审计）

**用途**：Stage 7 前置审计 / Stage 8 回归审计 / Stage 9 构建前门禁

**说明**：把正文断言拆成 claim 表，逐条对照项目证据（project_context、refs/ 笔记、figures 数据源、research/prereg.md、`ledger.json` 研究账本），输出 `PASS / FAIL / INCOMPLETE` 与结构化 findings；`refgap` 模式只查引用缺口、不检索。与 `verify`（查文献真假）、`paper-review-team`（评质量）职责分离。

**调用方式**：

```bash
/paper-evidence-audit              # 默认 evidence 模式
/paper-evidence-audit refgap       # 引用缺口
```

---

## 外部 Skill

10 个阶段不需要外部 skill。Stage 3（文献研究）按 `paper-workflow/references/` 下的 `deep-research-guide.md` 与 `academic-search-guide.md` 执行，Stage 5（写作）按 `section-rhetorical-moves/` 的分节指南执行，Stage 9（构建）用自带的 `build_academic_docx.py`。

下面两项只作可选增强，不装也能走完主流程：

### 1. humanizer-cn（降 AI 检测）

**用途**：Stage 7-8 降低 AI 生成检测率

**安装**：
```bash
/42plugin install humanizer-cn
```

### 2. md-to-docx（备选的文档构建）

**用途**：`scripts/build_docx.py` 这条备选的 md→docx 路径；主构建路径用自带的 `build_academic_docx.py`，不需要它

**安装**：外部 skill，需自行安装；本仓库不包含。`doctor` 把它列为可选，检查 `.claude/skills/md-to-docx/` 或 `~/.claude/skills/md-to-docx/` 是否存在

**调用方式**：通过 `scripts/build_docx.py` 委托调用

## 可选支线

### 3. 预注册支线（Stage 2.5，内置，无需安装）

**用途**：在检索和动笔之前把研究问题、假设与判据写定；产物是 Stage 3 的检索导向、Stage 5 的依据和 Stage 7 审计的对照源

**调用方式**：

```bash
/paper-workflow empirical "研究问题"
```

按 `paper-workflow/references/prereg-template.md` 写 `research/prereg.md`，作者过目后定稿留痕（`prereg.lock.json`）。研究先行的项目改用 `/research-workflow`，每条假设各有一份预注册。

## 可选工具

### 4. AutoIllustrate（概念图 CLI，非 skill）

**用途**：Stage 6 概念图 / 技术路线图生成

**安装**：

```bash
npm install -g autoillustrate
# 另需 drawio desktop CLI、Node ≥22、claude CLI、OPENAI_API_KEY
```

**调用方式**：

```bash
/paper-workflow figures --concept
```

**降级**：未安装时使用 mermaid / drawio 手工模板，不阻塞主流程。

## 依赖检查

运行以下命令检查所有依赖是否就绪：

```bash
/paper-workflow doctor
```

输出示例：
```
✓ paper-review-team — 内置
✓ paper-revise-loop — 内置
✓ paper-evidence-audit — 内置
✓ research-workflow — 内置
✗ humanizer-cn      — 未安装 (可选)
✗ md-to-docx        — 未安装 (可选，备选的文档构建路径)
✗ OPENALEX_API_KEY  — 未设置 (可选，verify 在线核验)
✗ CROSSREF_MAILTO   — 未设置 (可选，verify 在线核验)
✗ autoillustrate    — 未安装 (可选，概念图)
✓ OPENAI_API_KEY    — 已设置 (可选，AutoIllustrate)
```

## Python 依赖

构建脚本需要以下 Python 包：

```bash
uv sync  # 安装 pyproject.toml 中的依赖
```

依赖清单：
- `python-docx` — Word 文档操作
- `matplotlib` — 图表生成
- `pillow` — 图片处理

## Node.js 依赖（可选）

如果使用 PPT 生成功能：

```bash
cd slides && npm install  # 安装 pptxgenjs
```
