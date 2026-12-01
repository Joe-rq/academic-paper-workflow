"""把 papers/<slug>/ledger.json 展开成证据源清单（供 paper-evidence-audit 使用）。

用法: python ledger_sources.py papers/<slug>/ledger.json [--output evidence-sources.sources.json]
输出: {"paper": "...", "sources": [{"path": "...", "kind": "...", "note": "..."}]}
哈希不符或路径缺失时退出码 1，不输出可用清单。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _research_common import load_json, relpath, sha256_file


def main() -> None:
    parser = argparse.ArgumentParser(description="展开研究账本为证据源清单")
    parser.add_argument("ledger", help="papers/<slug>/ledger.json")
    parser.add_argument("--output", default="", help="写入文件；默认打印到 stdout")
    args = parser.parse_args()

    ledger_path = Path(args.ledger).resolve()
    paper_dir = ledger_path.parent
    if not ledger_path.is_file():
        print(f"ERROR: 账本不存在: {ledger_path}", file=sys.stderr)
        raise SystemExit(1)
    try:
        ledger = load_json(ledger_path)
    except json.JSONDecodeError as exc:
        print(f"ERROR: 账本 JSON 解析失败: {exc}", file=sys.stderr)
        raise SystemExit(1)

    errors: list[str] = []
    sources: list[dict] = [
        {
            "path": relpath(ledger_path, paper_dir),
            "kind": "ledger",
            "note": "研究账本；下列条目由它展开",
        }
    ]

    def add(raw: str, kind: str, note: str, expected: str | None = None) -> None:
        if not raw:
            errors.append(f"{kind}: 账本里路径为空")
            return
        path = (paper_dir / raw).resolve()
        if not path.is_file():
            errors.append(f"{kind}: 文件不存在 {raw}")
            return
        if expected and sha256_file(path) != expected:
            errors.append(f"{kind}: 哈希不符 {raw}")
            return
        sources.append({"path": relpath(path, paper_dir), "kind": kind, "note": note})

    for item in ledger.get("hypotheses", []):
        hid = item.get("id", "?")
        title = item.get("title", "")
        add(item.get("path", ""), "hypothesis", f"{hid} {title}".strip())
        if item.get("prereg"):
            add(item["prereg"], "prereg", f"{hid} 冻结判据", item.get("prereg_sha256"))
        if item.get("conclusion"):
            add(item["conclusion"], "conclusion", f"{hid} 结论")
        for study in item.get("studies", []):
            add(
                study.get("path", ""),
                "study_record",
                f"{hid}/{study.get('id', '?')} {study.get('type', '')}".strip(),
                study.get("sha256"),
            )

    for item in ledger.get("registry_entries", []):
        add(item.get("path", ""), "registry_entry", "登记材料", item.get("sha256"))

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)

    payload = {"paper": ledger.get("paper", "draft/paper.md"), "sources": sources}
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"已写入 {args.output}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
