"""创建或推进研究单元：hypo / freeze / study / conclude。

用法:
  python new_unit.py hypo "可证伪的假设" [--slug calibration] [--type experiment]
  python new_unit.py freeze h001
  python new_unit.py study h001 --type experiment [--slug pilot]
  python new_unit.py conclude h001 --status supported
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, date, datetime
from pathlib import Path

from _research_common import (
    STUDY_TYPES,
    TYPE_FIELDS,
    check_criteria_table,
    dump_json,
    find_project_root,
    get_section,
    hypothesis_dir,
    next_id,
    parse_front_matter,
    safe_slug,
    set_front_matter,
    sha256_file,
    slugify,
    strip_comments,
)

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
CONCLUSION_STATUSES = ("supported", "refuted", "inconclusive", "parked")


def render(name: str, values: dict[str, str]) -> str:
    text = (TEMPLATE_DIR / name).read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def project_root(value: str | None) -> Path:
    root = find_project_root(Path(value).resolve()) if value else find_project_root()
    if root is None:
        print("ERROR: 当前目录不在科研项目内（找不到 brief.md）；用 --project 指定")
        raise SystemExit(1)
    return root


def append_to_section(text: str, heading: str, line: str) -> str:
    m = re.search(rf"^##\s+{re.escape(heading)}\s*$", text, re.MULTILINE)
    if not m:
        return text.rstrip() + f"\n\n## {heading}\n\n{line}\n"
    start = m.end()
    nxt = re.search(r"^##\s+", text[start:], re.MULTILINE)
    end = start + nxt.start() if nxt else len(text)
    block = text[start:end].rstrip()
    return text[:start] + block + "\n" + line + "\n" + text[end:]


def card_problems(text: str) -> list[str]:
    problems = []
    for heading in ("假设", "对立解释", "判别预测", "边界"):
        if not strip_comments(get_section(text, heading)):
            problems.append(f"假设卡「{heading}」为空")
    problems.extend(check_criteria_table(get_section(text, "判据（三档）")))
    return problems


def prereg_problems(text: str) -> list[str]:
    problems = []
    section1 = get_section(text, "1. 研究问题")
    h1 = re.search(r"\*\*H1（可证伪的陈述）\*\*[：:]\s*(.*)", section1)
    if not h1 or not h1.group(1).strip():
        problems.append("prereg §1 的 H1 为空")
    if not re.search(r"^\s*1\.\s*\S", section1, re.MULTILINE):
        problems.append("prereg §1 没有写对立解释")
    if not strip_comments(get_section(text, "5. 分析计划")):
        problems.append("prereg §5 分析计划为空")
    problems.extend(check_criteria_table(get_section(text, "6. 判据（三档）")))
    prior_exposure = get_section(text, "7. 先验接触声明")
    if not re.search(r"\[[xX]\]", prior_exposure):
        problems.append("prereg §7 没有勾选任何先验接触声明")
    return problems


def cmd_hypo(args: argparse.Namespace) -> None:
    root = project_root(args.project)
    base = root / "research"
    base.mkdir(exist_ok=True)
    hid = next_id(base, "h")
    slug = safe_slug(args.slug or slugify(args.statement))
    hdir = base / f"{hid}-{slug}"
    if hdir.exists():
        print(f"ERROR: 已存在 {hdir}")
        raise SystemExit(1)
    (hdir / "studies").mkdir(parents=True)

    title = args.statement.strip().splitlines()[0][:60]
    (hdir / "hypothesis.md").write_text(
        render(
            "hypothesis.md.tpl",
            {
                "ID": hid,
                "SLUG": slug,
                "STUDY_TYPE": args.type,
                "DATE": date.today().isoformat(),
                "TITLE": title,
                "STATEMENT": args.statement.strip(),
            },
        ),
        encoding="utf-8",
    )
    (hdir / "prereg.md").write_text(
        render(
            "prereg.md.tpl",
            {
                "ID": hid,
                "TITLE": title,
                "DATE": date.today().isoformat(),
                "STUDY_TYPE": args.type,
                "STATEMENT": args.statement.strip(),
            },
        ),
        encoding="utf-8",
    )
    print(f"已创建 {hdir.relative_to(root)}")
    print("下一步: 填 hypothesis.md 的对立解释/判别预测/判据/边界，填 prereg.md，然后")
    print(f"  /research-workflow freeze {hid}")


def cmd_freeze(args: argparse.Namespace) -> None:
    root = project_root(args.project)
    hdir = hypothesis_dir(root, args.hypothesis)
    if hdir is None:
        print(f"ERROR: 找不到假设 {args.hypothesis}")
        raise SystemExit(1)

    card = (hdir / "hypothesis.md").read_text(encoding="utf-8")
    prereg_path = hdir / "prereg.md"
    if not prereg_path.is_file():
        print(f"ERROR: 缺少 {prereg_path.relative_to(root)}")
        raise SystemExit(1)
    prereg = prereg_path.read_text(encoding="utf-8")
    lock_path = hdir / "prereg.lock.json"
    if lock_path.exists() and not args.force:
        print(f"ERROR: {lock_path.relative_to(root)} 已存在；确需重冻加 --force，并在 prereg §9 登记")
        raise SystemExit(1)

    problems = card_problems(card) + prereg_problems(prereg)
    if problems:
        print("冻结失败，先补齐：")
        for p in problems:
            print(f"  - {p}")
        raise SystemExit(1)

    prereg = set_front_matter(prereg, "status", "frozen")
    prereg_path.write_text(prereg, encoding="utf-8")
    lock = {
        "prereg": "prereg.md",
        "hypothesis_id": args.hypothesis,
        "frozen_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sha256": sha256_file(prereg_path),
    }
    dump_json(lock_path, lock)
    print(f"已冻结 {hdir.relative_to(root)}/prereg.md")
    print(f"  sha256: {lock['sha256']}")
    print(f"下一步: /research-workflow study {args.hypothesis} --type <类型>")


def cmd_study(args: argparse.Namespace) -> None:
    root = project_root(args.project)
    hdir = hypothesis_dir(root, args.hypothesis)
    if hdir is None:
        print(f"ERROR: 找不到假设 {args.hypothesis}")
        raise SystemExit(1)
    lock_path = hdir / "prereg.lock.json"
    if not lock_path.is_file():
        print(f"ERROR: 判据未冻结；先 /research-workflow freeze {args.hypothesis}")
        raise SystemExit(1)
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    if sha256_file(hdir / "prereg.md") != lock.get("sha256"):
        print("ERROR: prereg.md 与 prereg.lock.json 哈希不符；先登记 §9 并重冻")
        raise SystemExit(1)

    card = (hdir / "hypothesis.md").read_text(encoding="utf-8")
    meta, _ = parse_front_matter(card)
    if meta.get("status") in ("supported", "refuted", "inconclusive") and not args.force:
        print(f"ERROR: {args.hypothesis} 已结论（{meta.get('status')}）；确需追加研究加 --force")
        raise SystemExit(1)

    studies = hdir / "studies"
    studies.mkdir(exist_ok=True)
    nums = []
    for parent in root.glob("research/h*/studies"):
        for child in parent.iterdir():
            m = re.match(r"^s(\d{3})-", child.name)
            if m:
                nums.append(int(m.group(1)))
    sid = f"s{max(nums, default=0) + 1:03d}"
    slug = safe_slug(args.slug or "study")
    sdir = studies / f"{sid}-{slug}"
    if sdir.exists():
        print(f"ERROR: 已存在 {sdir}")
        raise SystemExit(1)
    sdir.mkdir(parents=True)

    title = f"{args.type} — {args.hypothesis}"
    (sdir / "record.md").write_text(
        render(
            "study-record.md.tpl",
            {
                "ID": sid,
                "HYPOTHESIS": args.hypothesis,
                "STUDY_TYPE": args.type,
                "TITLE": title,
                "DATE": date.today().isoformat(),
                "TYPE_FIELDS": TYPE_FIELDS[args.type],
            },
        ),
        encoding="utf-8",
    )
    line = f"- [{sid}](studies/{sdir.name}/record.md) — {args.type}（{date.today().isoformat()}）"
    (hdir / "hypothesis.md").write_text(
        append_to_section(card, "研究记录", line), encoding="utf-8"
    )
    print(f"已创建 {sdir.relative_to(root)}/record.md")
    print("下一步: 填记录（状态改 completed 前必须补齐 1–10 节与类型字段），然后")
    print("  /research-workflow check")


def cmd_conclude(args: argparse.Namespace) -> None:
    root = project_root(args.project)
    hdir = hypothesis_dir(root, args.hypothesis)
    if hdir is None:
        print(f"ERROR: 找不到假设 {args.hypothesis}")
        raise SystemExit(1)
    if args.status != "parked":
        studies = list((hdir / "studies").glob("s*/record.md"))
        if not studies:
            print("ERROR: 没有研究记录，不能下结论；先用 study 建记录")
            raise SystemExit(1)

    conclusion_path = hdir / "conclusion.md"
    if conclusion_path.exists() and not args.force:
        print(f"ERROR: {conclusion_path.relative_to(root)} 已存在；确需改写加 --force")
        raise SystemExit(1)

    card_path = hdir / "hypothesis.md"
    card = card_path.read_text(encoding="utf-8")
    card_path.write_text(set_front_matter(card, "status", args.status), encoding="utf-8")
    conclusion_path.write_text(
        render(
            "conclusion.md.tpl",
            {
                "ID": args.hypothesis,
                "STATUS": args.status,
                "DATE": date.today().isoformat(),
            },
        ),
        encoding="utf-8",
    )
    print(f"已写 {conclusion_path.relative_to(root)}（状态：{args.status}）")
    print("下一步: 填「结论 / 证据 / 边界 / 下一步」，然后 /research-workflow check")


def main() -> None:
    parser = argparse.ArgumentParser(description="创建或推进研究单元")
    parser.add_argument("--project", default="", help="科研项目根；默认从当前目录向上找")
    sub = parser.add_subparsers(dest="command", required=True)

    p_hypo = sub.add_parser("hypo", help="新建假设")
    p_hypo.add_argument("statement", help="可证伪的假设陈述")
    p_hypo.add_argument("--slug", default="", help="目录短名，默认从陈述生成")
    p_hypo.add_argument("--type", default="experiment", choices=STUDY_TYPES)
    p_hypo.set_defaults(func=cmd_hypo)

    p_freeze = sub.add_parser("freeze", help="冻结判据")
    p_freeze.add_argument("hypothesis")
    p_freeze.add_argument("--force", action="store_true", help="重冻（必须已登记 §9）")
    p_freeze.set_defaults(func=cmd_freeze)

    p_study = sub.add_parser("study", help="新建研究记录")
    p_study.add_argument("hypothesis")
    p_study.add_argument("--type", default="experiment", choices=STUDY_TYPES)
    p_study.add_argument("--slug", default="")
    p_study.add_argument("--force", action="store_true")
    p_study.set_defaults(func=cmd_study)

    p_conclude = sub.add_parser("conclude", help="写结论")
    p_conclude.add_argument("hypothesis")
    p_conclude.add_argument("--status", required=True, choices=CONCLUSION_STATUSES)
    p_conclude.add_argument("--force", action="store_true")
    p_conclude.set_defaults(func=cmd_conclude)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
