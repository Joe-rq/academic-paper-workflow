"""research-workflow 端到端冒烟：不联网、不依赖外部 skill。

用法: uv run python tests/smoke_research_workflow.py

覆盖: init 幂等 → hypo → 未冻结拒绝 study → freeze → 篡改检测 → study
      → conclude → check → seed_paper → ledger 展开 → 账本/产物哈希失效。
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / ".claude" / "skills" / "research-workflow" / "scripts"
TODAY = date.today().isoformat()


def run(script: str, *args: str, cwd: Path, expect: int = 0) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != expect:
        raise AssertionError(
            f"{script} {' '.join(args)} 退出码 {proc.returncode}，期望 {expect}\n"
            f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )
    return proc


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replace(text: str, old: str, new: str) -> str:
    if old not in text:
        raise AssertionError(f"模板里找不到待替换内容: {old!r}")
    return text.replace(old, new)


def fill_section(text: str, heading: str, content: str) -> str:
    pattern = re.compile(rf"^## {re.escape(heading)}\s*$", re.MULTILINE)
    match = pattern.search(text)
    if match is None:
        raise AssertionError(f"找不到章节: {heading}")
    start = match.end()
    next_heading = re.compile(r"^## ", re.MULTILINE).search(text, start)
    end = next_heading.start() if next_heading else len(text)
    return text[:start] + "\n\n" + content.strip() + "\n\n" + text[end:]


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="research-smoke-") as tmp:
        project = Path(tmp) / "project"

        # 1. init 与幂等
        run(
            "init_research.py",
            "-n",
            "CI 冒烟",
            "--question",
            "验证研究到论文的证据链",
            "-o",
            str(project),
            cwd=REPO,
        )
        assert (project / "brief.md").is_file()
        second = run(
            "init_research.py",
            "-n",
            "CI 冒烟",
            "--question",
            "验证研究到论文的证据链",
            "-o",
            str(project),
            cwd=REPO,
        )
        assert "新建 0 个文件" in second.stdout

        # 2. hypo
        run(
            "new_unit.py",
            "hypo",
            "校准后的模型在分布偏移下准确率更高",
            "--slug",
            "ci-h",
            "--type",
            "experiment",
            cwd=project,
        )
        hdir = project / "research" / "h001-ci-h"
        assert (hdir / "hypothesis.md").is_file()
        assert (hdir / "prereg.md").is_file()

        # 3. G2：未冻结不得开跑
        rejected = run("new_unit.py", "study", "h001", cwd=project, expect=1)
        assert "判据未冻结" in rejected.stdout

        # 4. 填卡与预注册，然后冻结
        card = hdir / "hypothesis.md"
        text = card.read_text(encoding="utf-8")
        text = replace(
            text,
            "<!-- 至少一条：如果 H 不成立，还能怎么解释？ -->",
            "评测集与训练集重叠，增益来自泄漏。",
        )
        text = replace(
            text,
            "<!-- H 成立时看到什么；H 不成立时看到什么。两者必须能被同一个观测分开。 -->",
            "H1 成立时校准组高出 5 个百分点以上；否则不支持。",
        )
        text = replace(text, "| 支持 | | 支持 H |", "| 支持 | 校准组高出至少 5pp | 支持 H |")
        text = replace(text, "| 证伪 | | 不支持 H |", "| 证伪 | 校准组高出不足 5pp | 不支持 H |")
        text = replace(
            text,
            "<!-- 样本、时间、条件；不声称什么。 -->",
            "仅限本评测集与单一基座模型。",
        )
        card.write_text(text, encoding="utf-8")

        prereg = hdir / "prereg.md"
        text = prereg.read_text(encoding="utf-8")
        text = replace(
            text,
            "- **研究问题**：",
            "- **研究问题**：校准是否提升分布偏移下的准确率？",
        )
        text = replace(text, "  1.\n", "  1. 评测集与训练集重叠导致泄漏。\n")
        text = replace(
            text,
            "- **主要分析**（对应 H1；写明模型或检验）：",
            "- **主要分析**（对应 H1；写明模型或检验）：配对 bootstrap，5000 次重采样。",
        )
        text = replace(text, "| 支持 | | 支持 H1 |", "| 支持 | Δacc ≥5pp 且 95% CI 下限 >0 | 支持 H1 |")
        text = replace(text, "| 证伪 | | 不支持 H1 |", "| 证伪 | Δacc <5pp 或 95% CI 跨零 | 不支持 H1 |")
        text = replace(text, "- [ ] 没有看过本研究的数据", "- [x] 没有看过本研究的数据")
        prereg.write_text(text, encoding="utf-8")

        run("new_unit.py", "freeze", "h001", cwd=project)
        lock = json.loads((hdir / "prereg.lock.json").read_text(encoding="utf-8"))
        assert lock["sha256"] == sha256(prereg)

        # 5. 冻结后篡改 prereg → check 必须失败
        frozen_text = prereg.read_text(encoding="utf-8")
        prereg.write_text(frozen_text + "\n<!-- tampered -->\n", encoding="utf-8")
        tampered = run("check_research.py", cwd=project, expect=1)
        assert "哈希不符" in tampered.stdout
        prereg.write_text(frozen_text, encoding="utf-8")

        # 6. study 并补齐记录
        run(
            "new_unit.py",
            "study",
            "h001",
            "--type",
            "experiment",
            "--slug",
            "ci-s",
            cwd=project,
        )
        sdir = hdir / "studies" / "s001-ci-s"
        record = sdir / "record.md"
        artifact = sdir / "results.csv"
        artifact.write_text("group,acc\ncalibrated,0.80\nuncalibrated,0.72\n", encoding="utf-8")
        artifact_rel = artifact.relative_to(project).as_posix()

        text = record.read_text(encoding="utf-8")
        for heading, content in {
            "1. 问题与假设": "检验 h001 的准确率增益。",
            "2. 设计与材料": "同一基座模型，校准 / 未校准两组，2000 条偏移样本。",
            "3. 程序与环境": "Python 3.12；随机种子 42；运行命令见 §10。",
            "4. 分析计划": "配对 bootstrap，5000 次重采样。",
            "5. 结果": "Δacc = 8.0pp，95% CI [5.1, 10.9]。",
            "6. 结论": "命中支持档。",
            "7. 边界": "仅限本评测集。",
            "8. 偏离声明": "无。",
            "9. 产物与校验和": f"`{artifact_rel}` — sha256: {sha256(artifact)}",
            "10. 复现路径": "uv run python repro.py",
        }.items():
            text = fill_section(text, heading, content)
        text = replace(text, "status: planned", "status: completed")
        text = replace(text, "completed:\n", f"completed: {TODAY}\n")
        for label, value in {
            "代码版本（commit / tag）：": "ci-smoke",
            "数据与权重来源、许可、manifest、sha256：": "合成数据，MIT",
            "运行命令：": "uv run python repro.py",
        }.items():
            text = replace(text, label, f"{label}{value}")
        record.write_text(text, encoding="utf-8")

        # 7. conclude 并补齐结论
        run("new_unit.py", "conclude", "h001", "--status", "supported", cwd=project)
        conclusion = hdir / "conclusion.md"
        text = conclusion.read_text(encoding="utf-8")
        text = fill_section(text, "结论", "支持 h001：准确率增益超过 5pp。")
        text = fill_section(text, "证据", "见 s001 §5 与 results.csv。")
        text = fill_section(text, "边界", "仅限本评测集与单一模型。")
        text = fill_section(text, "下一步", "在更多数据集上复验。")
        conclusion.write_text(text, encoding="utf-8")

        checked = run("check_research.py", cwd=project)
        assert "✓ 通过" in checked.stdout

        # 8. seed_paper 与账本展开
        run("seed_paper.py", "-n", "CI 论文", "--slug", "ci-paper", cwd=project)
        paper = project / "papers" / "ci-paper"
        ledger = json.loads((paper / "ledger.json").read_text(encoding="utf-8"))
        assert ledger["hypotheses"][0]["status"] == "supported"
        assert ledger["hypotheses"][0]["prereg_sha256"] == sha256(prereg)
        assert len(ledger["hypotheses"][0]["studies"]) == 1
        assert (paper / "project_context.md").is_file()

        expanded = run("ledger_sources.py", "papers/ci-paper/ledger.json", cwd=project)
        sources = json.loads(expanded.stdout)["sources"]
        kinds = {source["kind"] for source in sources}
        assert {"ledger", "hypothesis", "prereg", "conclusion", "study_record", "registry_entry"} <= kinds

        # 9. 账本生成后篡改 prereg → ledger_sources 必须失败
        prereg.write_text(frozen_text + "\n<!-- drift -->\n", encoding="utf-8")
        drifted = run("ledger_sources.py", "papers/ci-paper/ledger.json", cwd=project, expect=1)
        assert "哈希不符" in drifted.stderr
        prereg.write_text(frozen_text, encoding="utf-8")

        # 10. 篡改产物 → check 必须失败
        artifact.write_text("group,acc\ncalibrated,0.99\n", encoding="utf-8")
        broken = run("check_research.py", cwd=project, expect=1)
        assert "产物哈希不符" in broken.stdout

    print("✓ research-workflow 冒烟通过")


if __name__ == "__main__":
    main()
