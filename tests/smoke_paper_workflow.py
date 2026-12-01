"""paper-workflow 冒烟：init → 最小论文 → validate → verify --offline。

用法: uv run python tests/smoke_paper_workflow.py
不联网、不构建 docx、不依赖外部 skill。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / ".claude" / "skills" / "paper-workflow" / "scripts"

PAPER = """# CI 冒烟论文

## 一、引言

已有研究^[1]表明该方法有效。

## 二、研究方法

本文采用文档中的最小示例。

## 参考文献

[1] 张三. 测试文献[M]. 北京: 测试出版社, 2020.
"""


def run(script: str, *args: str, expect: int = 0) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        cwd=REPO,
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


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="paper-smoke-") as tmp:
        paper = Path(tmp) / "paper"
        run(
            "init_project.py",
            "-n",
            "CI 冒烟论文",
            "-t",
            "journal-paper",
            "-o",
            str(paper),
        )
        config = json.loads((paper / "paper-config.json").read_text(encoding="utf-8"))
        input_rel = config.get("build", {}).get("input", "draft/paper.md")
        draft = paper / input_rel
        draft.write_text(PAPER, encoding="utf-8")

        validated = run("validate_citations.py", "--input", str(draft))
        assert "引文校验通过" in validated.stdout

        offline = run("verify_references.py", "--input", str(draft), "--offline")
        assert "格式通过" in offline.stdout

    print("✓ paper-workflow 冒烟通过")


if __name__ == "__main__":
    main()
