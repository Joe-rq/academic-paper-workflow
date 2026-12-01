"""校验科研项目：假设卡、预注册哈希、研究记录、结论、论文账本。

用法: python check_research.py [--project .] [--json]
退出码: 0 通过（可有警告），1 有错误。
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from _research_common import (
    CARD_SECTIONS,
    RECORD_SECTIONS,
    STATUSES,
    STUDY_STATUSES,
    STUDY_TYPES,
    TYPE_REQUIRED,
    all_hypothesis_dirs,
    check_criteria_table,
    find_project_root,
    get_section,
    load_json,
    parse_front_matter,
    sha256_file,
    strip_comments,
)

ARTIFACT_RE = re.compile(r"`([^`]+)`\s*[—\-–]\s*sha256:\s*([0-9a-fA-F]{64})")
CONCLUSION_STATUSES = ("supported", "refuted", "inconclusive")


def _value_after_colon(line: str) -> str:
    for sep in ("：", ":"):
        if sep in line:
            return line.split(sep, 1)[1].strip()
    return ""


def check_type_fields(section: str, study_type: str) -> list[str]:
    problems = []
    for label in TYPE_REQUIRED[study_type]:
        line = next((ln for ln in section.splitlines() if label in ln), None)
        if line is None:
            problems.append(f"类型附加缺「{label}」")
        elif not _value_after_colon(line):
            problems.append(f"类型附加「{label}」为空")
    return problems


def check_study(root: Path, record: Path, hid: str) -> list[str]:
    errors: list[str] = []
    text = record.read_text(encoding="utf-8")
    meta, _ = parse_front_matter(text)
    rel = record.relative_to(root)

    if meta.get("hypothesis") != hid:
        errors.append(f"{rel}: hypothesis={meta.get('hypothesis')}，应为 {hid}")
    study_type = meta.get("type", "")
    if study_type not in STUDY_TYPES:
        errors.append(f"{rel}: type={study_type} 不在 {STUDY_TYPES}")
    status = meta.get("status", "")
    if status not in STUDY_STATUSES:
        errors.append(f"{rel}: status={status} 不在 {STUDY_STATUSES}")
    if status != "completed":
        return errors

    for heading in RECORD_SECTIONS:
        if not strip_comments(get_section(text, heading)):
            errors.append(f"{rel}: 「{heading}」为空")
    if study_type in STUDY_TYPES:
        type_section = get_section(text, study_type, level=3)
        if not strip_comments(type_section):
            errors.append(f"{rel}: 类型附加「{study_type}」为空")
        errors.extend(check_type_fields(type_section, study_type))

    artifacts = ARTIFACT_RE.findall(get_section(text, "9. 产物与校验和"))
    if not artifacts:
        errors.append(f"{rel}: §9 没有 `路径` — sha256: <hex> 形式的产物")
    for raw_path, expected in artifacts:
        path = Path(raw_path).expanduser()
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            errors.append(f"{rel}: 产物不存在 {raw_path}")
        elif sha256_file(path) != expected.lower():
            errors.append(f"{rel}: 产物哈希不符 {raw_path}")

    if not strip_comments(get_section(text, "10. 复现路径")):
        errors.append(f"{rel}: §10 复现路径为空")
    return errors


def check_hypothesis(root: Path, hdir: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    rel_dir = hdir.relative_to(root)
    card_path = hdir / "hypothesis.md"
    if not card_path.is_file():
        return [f"{rel_dir}: 缺 hypothesis.md"], warnings

    card = card_path.read_text(encoding="utf-8")
    meta, _ = parse_front_matter(card)
    hid = meta.get("id", "")
    status = meta.get("status", "")
    if not hid:
        errors.append(f"{rel_dir}: 假设卡缺 id")
    elif not hdir.name.startswith(f"{hid}-"):
        errors.append(f"{rel_dir}: 目录名与假设 id {hid} 不一致")
    if meta.get("study_type") not in STUDY_TYPES:
        errors.append(f"{rel_dir}: study_type {meta.get('study_type')} 不在 {STUDY_TYPES}")
    if status not in STATUSES:
        errors.append(f"{rel_dir}: 假设状态 {status} 不在 {STATUSES}")
    for heading in CARD_SECTIONS:
        if not strip_comments(get_section(card, heading)):
            errors.append(f"{rel_dir}: 假设卡「{heading}」为空")
    errors.extend(f"{rel_dir}: {p}" for p in check_criteria_table(get_section(card, "判据（三档）")))

    prereg_path = hdir / "prereg.md"
    lock_path = hdir / "prereg.lock.json"
    studies = sorted((hdir / "studies").glob("s*/record.md"))
    if prereg_path.is_file():
        if lock_path.is_file():
            lock = load_json(lock_path)
            if sha256_file(prereg_path) != lock.get("sha256"):
                errors.append(f"{rel_dir}: prereg.md 与 prereg.lock.json 哈希不符")
            if lock.get("hypothesis_id") != hid:
                errors.append(f"{rel_dir}: lock 的 hypothesis_id 与假设卡不一致")
        elif studies:
            errors.append(f"{rel_dir}: 已有研究记录但判据未冻结（缺 prereg.lock.json）")
        else:
            warnings.append(f"{rel_dir}: 判据尚未冻结")
    elif studies:
        errors.append(f"{rel_dir}: 有研究记录但缺 prereg.md")

    for record in studies:
        errors.extend(check_study(root, record, hid))

    conclusion_path = hdir / "conclusion.md"
    if status in CONCLUSION_STATUSES:
        if not conclusion_path.is_file():
            errors.append(f"{rel_dir}: 状态 {status} 但缺 conclusion.md")
        else:
            conclusion = conclusion_path.read_text(encoding="utf-8")
            cmeta, _ = parse_front_matter(conclusion)
            if cmeta.get("status") != status:
                errors.append(f"{rel_dir}: conclusion.md 状态与假设卡不一致")
            for heading in ("结论", "证据", "边界", "下一步"):
                if not strip_comments(get_section(conclusion, heading)):
                    errors.append(f"{rel_dir}: conclusion.md「{heading}」为空")
    elif conclusion_path.is_file():
        warnings.append(f"{rel_dir}: 有 conclusion.md 但状态是 {status}")
    return errors, warnings


def check_ledger(root: Path, paper_dir: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    ledger_path = paper_dir / "ledger.json"
    rel = ledger_path.relative_to(root)
    try:
        ledger = load_json(ledger_path)
    except json.JSONDecodeError as exc:
        return [f"{rel}: JSON 解析失败: {exc}"], warnings

    paper = paper_dir / ledger.get("paper", "draft/paper.md")
    if not paper.is_file():
        errors.append(f"{rel}: paper={ledger.get('paper')} 不存在")

    research_root = (paper_dir / ledger.get("research_root", "../..")).resolve()
    if not research_root.is_dir():
        warnings.append(f"{rel}: research_root={ledger.get('research_root')} 不存在")

    for item in ledger.get("hypotheses", []):
        hid = item.get("id", "?")
        path = paper_dir / item.get("path", "")
        if not path.is_file():
            errors.append(f"{rel}: {hid} 的 hypothesis 路径不存在")
            continue
        meta, _ = parse_front_matter(path.read_text(encoding="utf-8"))
        if meta.get("id") != hid:
            errors.append(f"{rel}: {hid} 的账本 id 与假设卡不一致")
        if item.get("status") != meta.get("status"):
            errors.append(f"{rel}: {hid} 的账本状态与假设卡不一致")
        prereg = paper_dir / item.get("prereg", "") if item.get("prereg") else None
        if prereg is None:
            if item.get("studies"):
                errors.append(f"{rel}: {hid} 有研究记录但账本缺 prereg")
        elif not prereg.is_file():
            errors.append(f"{rel}: {hid} 的 prereg 路径不存在")
        elif sha256_file(prereg) != item.get("prereg_sha256"):
            errors.append(f"{rel}: {hid} 的 prereg 哈希不符")
        if meta.get("status") in CONCLUSION_STATUSES:
            conclusion = paper_dir / item.get("conclusion", "") if item.get("conclusion") else None
            if conclusion is None or not conclusion.is_file():
                errors.append(f"{rel}: {hid} 的 conclusion 路径不存在")
        for study in item.get("studies", []):
            spath = paper_dir / study.get("path", "")
            if not spath.is_file():
                errors.append(f"{rel}: {hid}/{study.get('id')} 的研究记录不存在")
            elif sha256_file(spath) != study.get("sha256"):
                errors.append(f"{rel}: {hid}/{study.get('id')} 的研究记录哈希不符")

    for item in ledger.get("registry_entries", []):
        path = paper_dir / item.get("path", "")
        if not path.is_file():
            errors.append(f"{rel}: registry_entry 不存在 {item.get('path')}")
        elif sha256_file(path) != item.get("sha256"):
            errors.append(f"{rel}: registry_entry 哈希不符 {item.get('path')}")
    return errors, warnings


def check_project(root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    brief = root / "brief.md"
    if not brief.is_file():
        errors.append("缺 brief.md")
    elif "待填" in brief.read_text(encoding="utf-8"):
        warnings.append("brief.md 还有未填的占位符（研究问题 / 判断依据 / 范围 / 完成标准）")

    for hdir in all_hypothesis_dirs(root):
        e, w = check_hypothesis(root, hdir)
        errors.extend(e)
        warnings.extend(w)

    papers = root / "papers"
    if papers.is_dir():
        for ledger in sorted(papers.glob("*/ledger.json")):
            e, w = check_ledger(root, ledger.parent)
            errors.extend(e)
            warnings.extend(w)
    return errors, warnings


def main() -> None:
    parser = argparse.ArgumentParser(description="校验科研项目")
    parser.add_argument("--project", default="", help="科研项目根；默认从当前目录向上找")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    root = find_project_root(Path(args.project).resolve()) if args.project else find_project_root()
    if root is None:
        print("ERROR: 找不到科研项目根（brief.md）")
        raise SystemExit(1)

    errors, warnings = check_project(root)
    if args.json:
        print(
            json.dumps(
                {"project": str(root), "ok": not errors, "errors": errors, "warnings": warnings},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"检查 {root}")
        for warning in warnings:
            print(f"  ! {warning}")
        for error in errors:
            print(f"  ✗ {error}")
        if not errors:
            print("  ✓ 通过")
        print(f"错误 {len(errors)}，警告 {len(warnings)}")
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
