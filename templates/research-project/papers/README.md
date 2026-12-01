# papers — 论文项目

每个论文一个目录：`papers/<slug>/`。由 `research-workflow paper` 创建，内部是标准 `paper-workflow` 项目。

- `ledger.json`：研究账本，由脚本生成，**不手编**。它把论文断言接到 hNNN / sNNN / registry。
- `project_context.md`：派生字段 + 作者补叙事；派生字段不改写数字。
- 论文是视图，不拥有证据。证据在 `research/` 与 `registry/`。

论文阶段用 `/paper-workflow`；证据审计用 `/paper-evidence-audit`。
