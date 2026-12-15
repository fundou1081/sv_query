#!/usr/bin/env python3
"""Plan maintenance guard: revision, audit stamps, and plan-tree checks.

The tool is the mechanical companion to PLANNING_DISCIPLINE.md:

* ``plan revision`` is a monotonic plan-tree revision;
* ``last changed item`` is a human trace field (the revision number is the
  comparison key; plan IDs are not chronological);
* every active leaf records ``[复核: rN]`` and must be re-audited at the
  current revision after a plan update;
* revisions and audit stamps are written atomically; no hand-edit workflow.

Commands:
    init          add the initial revision metadata and stamp active leaves
    begin-update  rotate plan revision; active leaves become stale until stamped
    stamp         set [复核: rN] on active leaves (after audit)
    audit         list active leaves, prerequisites, stamps and readiness
    status        concise current state
    check         run the canonical PLAN.md checker
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from check_plan import (
    ACTIVE_STATUSES,
    CURRENT_RE,
    STATUS_ALT,
    _items,
    _parent_of,
    _plan_meta,
    _split_audit,
    _split_prereq,
)
from check_plan import (
    check as check_plan,
)

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "PLAN.md"
REVISION_SECTION = "## 计划修订"
TREE_ITEM_LINE_RE = re.compile(
    rf"^(?P<lead>[ \t]*(?:-- )?)(?P<id>P\d+(?:\.\d+)*[a-z]?)"
    rf"(?P<space>[ \t]+)(?P<content>.*?) <(?P<status>{STATUS_ALT})>$"
)
CURRENT_LINE_RE = re.compile(
    rf"^current item : (?P<id>P\d+(?:\.\d+)*[a-z]?)"
    rf"(?P<space>[ \t]+)(?P<content>.*?) <(?P<status>{STATUS_ALT})>$"
)


class PlanGuardError(Exception):
    pass


def _parse_date(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise PlanGuardError(f"日期必须是 YYYY-MM-DD: {value!r}") from exc


@contextmanager
def _plan_lock(plan: Path):
    """Serialize plan mutations when fcntl is available."""
    try:
        import fcntl
    except ImportError:  # pragma: no cover - non-POSIX fallback
        yield
        return

    git_dir = ROOT / ".git"
    lock_path = (git_dir if git_dir.is_dir() else plan.parent) / "svq-plan.lock"
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def _write_atomic(path: Path, text: str) -> None:
    mode = path.stat().st_mode if path.exists() else 0o644
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise


def _active_leaves(text: str) -> list[dict]:
    items = _items(text)
    ids = {it["id"] for it in items}
    parent_ids = {_parent_of(it["id"], ids) for it in items if it["dash"]}
    return [it for it in items if it["id"] not in parent_ids and it["status"] in ACTIVE_STATUSES]


def _meta(text: str) -> tuple[int, str, str]:
    parsed = _plan_meta(text)
    if (len(parsed["revisions"]) != 1 or len(parsed["updates"]) != 1
            or len(parsed["changed"]) != 1):
        raise PlanGuardError(
            "PLAN 缺少或重复 plan revision / last update / last changed item 元数据；"
            "先运行 `./svq-plan init`"
        )
    revision, updated, changed = (
        parsed["revisions"][0], parsed["updates"][0], parsed["changed"][0]
    )
    if changed not in {it["id"] for it in _items(text)}:
        raise PlanGuardError(f"last changed item 不存在: {changed}")
    return revision, updated, changed


def _current_id(text: str) -> str:
    for line in text.splitlines():
        match = CURRENT_RE.match(line.strip())
        if match:
            return match.group("id")
    raise PlanGuardError("找不到 current item")


def _insert_metadata(text: str, revision: int, updated: str, changed: str) -> str:
    if REVISION_SECTION in text or _plan_meta(text)["revisions"]:
        raise PlanGuardError("PLAN 已存在计划修订元数据；不要重复 init")
    block = (
        f"{REVISION_SECTION}\n\n"
        f"plan revision : {revision}\n"
        f"last update : {updated}\n"
        f"last changed item : {changed}\n\n"
    )
    marker = "## 当前项"
    pos = text.find(marker)
    if pos < 0:
        raise PlanGuardError("PLAN 缺少 `## 当前项`，无法插入计划修订元数据")
    return text[:pos] + block + text[pos:]


def _replace_meta(text: str, revision: int, updated: str, changed: str) -> str:
    patterns = (
        (r"^([ \t]*)plan revision\s*:.*$", rf"\1plan revision : {revision}"),
        (r"^([ \t]*)last update\s*:.*$", rf"\1last update : {updated}"),
        (r"^([ \t]*)last changed item\s*:.*$", rf"\1last changed item : {changed}"),
    )
    for pattern, replacement in patterns:
        text, count = re.subn(pattern, replacement, text, count=1, flags=re.MULTILINE)
        if count != 1:
            raise PlanGuardError(f"无法替换计划修订元数据字段: {pattern}")
    return text


def _stamped_content(content: str, revision: int) -> str:
    base, _old = _split_audit(content)
    if "[复核:" in base:
        raise PlanGuardError("同一计划项存在多个/非法 [复核:] 标记")
    return f"{base} [复核: r{revision}]"


def _stamp_plan_text(text: str, target_ids: set[str], revision: int) -> tuple[str, set[str]]:
    active_ids = {it["id"] for it in _active_leaves(text)}
    unknown = target_ids - active_ids
    if unknown:
        raise PlanGuardError(f"只能为活跃叶子写复核标记，非法目标: {sorted(unknown)}")

    lines = text.splitlines()
    new_content: dict[str, str] = {}
    for idx, raw in enumerate(lines):
        match = TREE_ITEM_LINE_RE.match(raw)
        if not match:
            continue
        item_id = match.group("id")
        if item_id in target_ids:
            content = _stamped_content(match.group("content"), revision)
            new_content[item_id] = content
            lines[idx] = (
                f"{match.group('lead')}{item_id}{match.group('space')}"
                f"{content} <{match.group('status')}>"
            )

    current_id = _current_id(text)
    if current_id in target_ids and current_id not in new_content:
        raise PlanGuardError(f"current item 没有可更新的树项: {current_id}")
    for idx, raw in enumerate(lines):
        match = CURRENT_LINE_RE.match(raw)
        if match and match.group("id") in new_content:
            lines[idx] = (
                f"current item : {match.group('id')}{match.group('space')}"
                f"{new_content[match.group('id')]} <{match.group('status')}>"
            )
    return "\n".join(lines) + ("\n" if text.endswith("\n") else ""), new_content.keys() & target_ids


def init_plan_text(text: str, changed: str, updated: str) -> str:
    updated = _parse_date(updated)
    items = _items(text)
    if changed not in {it["id"] for it in items}:
        raise PlanGuardError(f"last changed item 不存在: {changed}")
    new_text = _insert_metadata(text, 1, updated, changed)
    active_ids = {it["id"] for it in _active_leaves(new_text)}
    new_text, _ = _stamp_plan_text(new_text, active_ids, 1)
    errors = check_plan(new_text)
    if errors:
        raise PlanGuardError("初始化后计划树仍不合法:\n" + "\n".join(errors))
    return new_text


def begin_update_text(text: str, changed: str, updated: str) -> str:
    updated = _parse_date(updated)
    revision, _old_date, _old_changed = _meta(text)
    errors = check_plan(text)
    if errors:
        raise PlanGuardError("当前计划树未通过检查；先修复再 begin-update:\n" + "\n".join(errors))
    if changed not in {it["id"] for it in _items(text)}:
        raise PlanGuardError(f"last changed item 不存在: {changed}")
    return _replace_meta(text, revision + 1, updated, changed)


def stamp_plan_text(text: str, ids: list[str] | None, all_items: bool) -> tuple[str, list[str]]:
    revision, _updated, _changed = _meta(text)
    active_ids = {it["id"] for it in _active_leaves(text)}
    if all_items:
        targets = active_ids
    else:
        targets = set(ids or [])
        if not targets:
            raise PlanGuardError("stamp 需要 --item 或 --all")
    new_text, updated = _stamp_plan_text(text, targets, revision)
    if all_items:
        errors = check_plan(new_text)
        if errors:
            raise PlanGuardError("全部复核后计划树仍不合法:\n" + "\n".join(errors))
    return new_text, sorted(updated)


def audit_data(text: str) -> dict:
    revision, updated, changed = _meta(text)
    items = _items(text)
    by_id = {it["id"]: it for it in items}
    active = _active_leaves(text)
    current_id = _current_id(text)
    rows = []
    stale = []
    for it in active:
        without_audit, audit_rev = _split_audit(it["content"])
        _base, refs = _split_prereq(without_audit)
        refs = refs or []
        ready = (
            it["status"] == "待做"
            and all(ref in by_id and by_id[ref]["status"] == "已完成" for ref in refs)
        )
        row = {
            "id": it["id"],
            "status": it["status"],
            "prerequisites": refs,
            "audit_revision": audit_rev,
            "stale": audit_rev != revision,
            "ready": ready,
            "current": it["id"] == current_id,
        }
        rows.append(row)
        if row["stale"]:
            stale.append(it["id"])
    return {
        "revision": revision,
        "last_update": updated,
        "last_changed_item": changed,
        "current": current_id,
        "active_leaves": rows,
        "stale": stale,
        "errors": check_plan(text),
    }


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _read_plan() -> str:
    if not PLAN.exists():
        raise PlanGuardError(f"缺少 {PLAN}")
    return PLAN.read_text(encoding="utf-8")


def cmd_init(args: argparse.Namespace) -> int:
    with _plan_lock(PLAN):
        text = _read_plan()
        new_text = init_plan_text(text, args.changed, args.date)
        _write_atomic(PLAN, new_text)
    print(f"initialized plan revision 1; active leaves stamped r1; last changed {args.changed}")
    return 0


def cmd_begin_update(args: argparse.Namespace) -> int:
    with _plan_lock(PLAN):
        text = _read_plan()
        new_text = begin_update_text(text, args.changed, args.date)
        _write_atomic(PLAN, new_text)
    new_revision, _updated, _changed = _meta(new_text)
    active = _active_leaves(new_text)
    if args.json:
        _print_json({
            "ok": True,
            "revision": new_revision,
            "stale": [it["id"] for it in active],
            "next": "audit all active leaves, then stamp them at the new revision",
        })
    else:
        print(f"plan revision -> {new_revision}; {len(active)} active leaves now stale")
        print("next: audit all unfinished leaves, update [前置:] if needed, then stamp")
    return 0


def cmd_stamp(args: argparse.Namespace) -> int:
    if args.all_items == bool(args.item):
        raise PlanGuardError("stamp 需要且只能使用 --all 或一个或多个 --item")
    with _plan_lock(PLAN):
        text = _read_plan()
        new_text, updated = stamp_plan_text(text, args.item, args.all_items)
        _write_atomic(PLAN, new_text)
    if args.json:
        _print_json({"ok": True, "stamped": updated})
    else:
        print("stamped: " + ", ".join(updated))
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    text = _read_plan()
    data = audit_data(text)
    if args.json:
        _print_json(data)
        return 0 if not data["errors"] else 1
    print(f"plan revision: {data['revision']} ({data['last_update']}, last changed {data['last_changed_item']})")
    print(f"current: {data['current']}")
    print("active leaves:")
    for row in data["active_leaves"]:
        prereq = ",".join(row["prerequisites"]) if row["prerequisites"] else "无"
        marker = "STALE" if row["stale"] else "audited"
        ready = " ready" if row["ready"] else ""
        print(f"  {row['id']} <{row['status']}> 前置={prereq} 复核={row['audit_revision']} {marker}{ready}")
    if data["errors"]:
        print("check errors:")
        for error in data["errors"]:
            print(f"  {error}")
        return 1
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    text = _read_plan()
    data = audit_data(text)
    if args.json:
        _print_json({
            "revision": data["revision"],
            "last_update": data["last_update"],
            "last_changed_item": data["last_changed_item"],
            "current": data["current"],
            "active": len(data["active_leaves"]),
            "stale": data["stale"],
            "ok": not data["errors"],
            "errors": data["errors"],
        })
        return 0 if not data["errors"] else 1
    print(f"plan revision: {data['revision']} ({data['last_update']}, last changed {data['last_changed_item']})")
    print(f"current: {data['current']}")
    print(f"active leaves: {len(data['active_leaves'])}; stale: {len(data['stale'])}")
    print("check: " + ("PASS" if not data["errors"] else "FAIL"))
    for error in data["errors"]:
        print(f"  {error}")
    return 0 if not data["errors"] else 1


def cmd_check(args: argparse.Namespace) -> int:
    errors = check_plan(_read_plan())
    if args.json:
        _print_json({"ok": not errors, "errors": errors})
    elif errors:
        print("PLAN.md 校验失败:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
    else:
        print("PLAN.md check: PASS")
    return 0 if not errors else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="svq plan maintenance guard")
    parser.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="initialize plan revision metadata")
    p.add_argument("--changed", required=True, help="plan item used as the human trace for last change")
    p.add_argument("--date", default=date.today().isoformat())
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("begin-update", aliases=["bump"], help="rotate plan revision; active leaves become stale")
    p.add_argument("--changed", required=True)
    p.add_argument("--date", default=date.today().isoformat())
    p.set_defaults(func=cmd_begin_update)

    p = sub.add_parser("stamp", help="stamp audited active leaves at the current revision")
    p.add_argument("--all", dest="all_items", action="store_true")
    p.add_argument("--item", action="append")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_stamp)

    p = sub.add_parser("audit", help="list active leaves, prerequisites and audit state")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("status", help="show current plan revision and audit status")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("check", help="run the canonical PLAN.md checker")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except PlanGuardError as exc:
        if getattr(args, "json", False):
            _print_json({"ok": False, "error": str(exc)})
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
