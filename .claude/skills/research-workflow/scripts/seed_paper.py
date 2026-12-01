"""从研究账本生成论文项目：建 paper-workflow 项目 + 种子 project_context + ledger.json。

用法: python seed_paper.py --title "论文标题" [--hypothesis h001 ...] [--slug ...]
门禁: 假设必须已结论（或在 --allow-open 下显式放行）、判据哈希一致、研究记录完整。
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from _research_common import (
    all_hypothesis_dirs,
    dump_json,
    find_project_root,
    find_repo_root,
    get_section,
    hypothesis_dir,
    load_json,
    parse_front_matter,
    relpath,
    safe_slug,
    sha256_file,
    slugify,
    strip_comments,
)
from check_research import check_hypothesis

NARRATIVE_TODO = "<!-- 待作者：这句话由你写；AI 只搬运派生字段，不代写叙事。 -->"


def card_title(card: str) -> str:
    for line in card.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            return title.split("—", 1)[1].strip() if "—" in title else title
    return "未命名假设"


def section_or_todo(text: str, heading: str, fallback: str = "（待补）") -> str:
    value = strip_comments(get_section(text, heading))
    return value or fallback


def find_init_script() -> Path:
    candidates = []
    repo = find_repo_root()
    if repo:
        candidates.append(repo / ".claude" / "skills" / "paper-workflow" / "scripts" / "init_project.py")
    candidates.append(Path.home() / ".claude" / "skills" / "paper-workflow" / "scripts" / "init_project.py")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    print("ERROR: 找不到 paper-workflow/scripts/init_project.py")
    raise SystemExit(1)


def build_context(root: Path, hdirs: list[Path]) -> str:
    parts = [
        "# 研究上下文",
        "",
        "> 由 `research-workflow seed` 从研究账本生成。派生字段带来源注释；",
        "> **数字不得改写**，叙事字段由作者补。",
        "",
    ]
    for hdir in hdirs:
        card = (hdir / "hypothesis.md").read_text(encoding="utf-8")
        card_meta, _ = parse_front_matter(card)
        hid = card_meta.get("id", hdir.name.split("-")[0])
        rel = hdir.relative_to(root)
        prereg_path = hdir / "prereg.md"
        prereg = prereg_path.read_text(encoding="utf-8") if prereg_path.is_file() else ""
        conclusion_path = hdir / "conclusion.md"
        conclusion = conclusion_path.read_text(encoding="utf-8") if conclusion_path.is_file() else ""
        studies = sorted((hdir / "studies").glob("s*/record.md"))

        parts += [
            f"## {hid} — {card_title(card)}",
            "",
            f"<!-- 来源: {rel}/hypothesis.md -->",
            "### 假设",
            "",
            section_or_todo(card, "假设"),
            "",
            "### 对立解释",
            "",
            section_or_todo(card, "对立解释"),
            "",
            "### 研究设计",
            "",
            section_or_todo(prereg, "3. 设计与变量"),
            "",
            "### 数据与材料",
            "",
        ]
        if studies:
            for record in studies:
                record_text = record.read_text(encoding="utf-8")
                parts += [
                    f"<!-- 来源: {record.relative_to(root)} -->",
                    section_or_todo(record_text, "2. 设计与材料"),
                    "",
                ]
        else:
            parts += ["（待补）", ""]

        parts += ["### 主要结果", ""]
        if studies:
            for record in studies:
                record_text = record.read_text(encoding="utf-8")
                parts += [
                    f"<!-- 来源: {record.relative_to(root)} -->",
                    section_or_todo(record_text, "5. 结果"),
                    "",
                ]
        else:
            parts += ["（待补）", ""]

        parts += [
            "### 结论",
            "",
            section_or_todo(conclusion, "结论", "（未完结论）"),
            "",
            "### 边界",
            "",
            section_or_todo(card, "边界"),
            "",
        ]

    parts += [
        "## 贡献与定位",
        "",
        NARRATIVE_TODO,
        "",
        "## 目标期刊 / 学校",
        "",
        NARRATIVE_TODO,
        "",
    ]
    return "\n".join(parts)


def build_ledger(root: Path, paper_dir: Path, hdirs: list[Path], paper_input: str) -> dict:
    hypotheses = []
    for hdir in hdirs:
        card = (hdir / "hypothesis.md").read_text(encoding="utf-8")
        meta, _ = parse_front_matter(card)
        hid = meta.get("id", hdir.name.split("-")[0])
        prereg = hdir / "prereg.md"
        conclusion = hdir / "conclusion.md"
        studies = []
        for record in sorted((hdir / "studies").glob("s*/record.md")):
            rmeta, _ = parse_front_matter(record.read_text(encoding="utf-8"))
            studies.append(
                {
                    "id": rmeta.get("id", record.parent.name.split("-")[0]),
                    "type": rmeta.get("type", ""),
                    "path": relpath(record, paper_dir),
                    "sha256": sha256_file(record),
                }
            )
        item = {
            "id": hid,
            "title": card_title(card),
            "status": meta.get("status", ""),
            "path": relpath(hdir / "hypothesis.md", paper_dir),
            "studies": studies,
        }
        if prereg.is_file():
            item["prereg"] = relpath(prereg, paper_dir)
            item["prereg_sha256"] = sha256_file(prereg)
        if conclusion.is_file():
            item["conclusion"] = relpath(conclusion, paper_dir)
        hypotheses.append(item)

    registry_entries = []
    registry_dir = root / "registry"
    if registry_dir.is_dir():
        for path in sorted(registry_dir.rglob("*.md")):
            registry_entries.append(
                {"path": relpath(path, paper_dir), "sha256": sha256_file(path)}
            )

    return {
        "version": 2,
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "research_root": relpath(root, paper_dir),
        "paper": paper_input,
        "hypotheses": hypotheses,
        "registry_entries": registry_entries,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="从研究账本生成论文项目")
    parser.add_argument("--project", default="", help="科研项目根；默认从当前目录向上找")
    parser.add_argument("-n", "--title", required=True, help="论文标题")
    parser.add_argument("--slug", default="", help="papers/ 下的目录名")
    parser.add_argument("-t", "--type", default="journal-paper", choices=["journal-paper", "thesis", "essay"])
    parser.add_argument("-a", "--author", default="")
    parser.add_argument("-j", "--journal", default="")
    parser.add_argument("-w", "--words", type=int, default=8000)
    parser.add_argument(
        "--hypothesis",
        action="append",
        default=[],
        help="只纳入指定假设（可重复）；默认纳入全部已结论假设",
    )
    parser.add_argument("--allow-open", action="store_true", help="允许纳入未结论假设（草稿）")
    args = parser.parse_args()

    root = find_project_root(Path(args.project).resolve()) if args.project else find_project_root()
    if root is None:
        print("ERROR: 找不到科研项目根（brief.md）")
        raise SystemExit(1)

    if args.hypothesis:
        hdirs = []
        for hid in args.hypothesis:
            hdir = hypothesis_dir(root, hid)
            if hdir is None:
                print(f"ERROR: 找不到假设 {hid}")
                raise SystemExit(1)
            hdirs.append(hdir)
    else:
        hdirs = all_hypothesis_dirs(root)
    if not hdirs:
        print("ERROR: 没有可纳入的假设；先 /research-workflow hypo")
        raise SystemExit(1)

    blocked = []
    for hdir in hdirs:
        errors, _ = check_hypothesis(root, hdir)
        if errors:
            blocked.extend(errors)
            continue
        card = (hdir / "hypothesis.md").read_text(encoding="utf-8")
        meta, _ = parse_front_matter(card)
        if meta.get("status") in ("open", "testing", "parked") and not args.allow_open:
            blocked.append(
                f"{hdir.relative_to(root)}: 状态 {meta.get('status')} 未结论；先 conclude，或加 --allow-open 出草稿"
            )
    if blocked:
        print("生成论文前先处理：")
        for item in blocked:
            print(f"  - {item}")
        raise SystemExit(1)

    slug = safe_slug(args.slug or slugify(args.title))
    paper_dir = root / "papers" / slug
    if paper_dir.exists():
        print(f"ERROR: 已存在 {paper_dir.relative_to(root)}")
        raise SystemExit(1)

    init_script = find_init_script()
    cmd = [
        sys.executable,
        str(init_script),
        "-n",
        args.title,
        "-t",
        args.type,
        "-o",
        str(paper_dir),
        "-a",
        args.author,
        "-j",
        args.journal,
        "-w",
        str(args.words),
    ]
    subprocess.run(cmd, check=True)

    config = load_json(paper_dir / "paper-config.json")
    paper_input = config.get("build", {}).get("input", "draft/paper.md")
    (paper_dir / "project_context.md").write_text(build_context(root, hdirs), encoding="utf-8")
    ledger = build_ledger(root, paper_dir, hdirs, paper_input)
    dump_json(paper_dir / "ledger.json", ledger)

    print(f"论文项目已创建: {paper_dir.relative_to(root)}")
    print(f"  账本: {paper_dir.relative_to(root)}/ledger.json")
    print(f"  上下文: {paper_dir.relative_to(root)}/project_context.md")
    print("下一步:")
    print(f"  cd {paper_dir.relative_to(root)} && /paper-workflow outline")
    print("  写完后 /paper-evidence-audit（会自动展开 ledger.json）")


if __name__ == "__main__":
    main()
