#!/usr/bin/env python3
"""check_plan.py — `PLAN.md` 计划树格式校验（唯一计划源）

[iter_279] 方豆要求："用一个全局唯一的计划树管理目前以及将来所有的代码修改计划"。
本工具是它的**机械守卫**，避免计划树漂移成"随便写的 markdown"。

校验项（任一失败 = 非 0 退出）:
  P1 恰好一条 `current item : ...` 行
  P2 current item 必须能在计划树里找到，且 content / status 完全一致
  P3 计划项格式: `[-- ]P<数字>[.<数字>...][a-z]? <内容> <状态>`
  P4 id 全局唯一
  P5 子项 (`-- `) 的父项必须存在（任意层级；深度 ≤ 3 层）
  P6 状态词只能是: 待做 / 进行中 / 已完成 / 阻塞 / 放弃
  P7 最多一项 `进行中`，且必须是 current item（current 可为 `待做` = 即将开始）
  P8 至少 1 个计划项
  P9 不允许 `--- ` 及更深的缩进前缀（会被静默跳过 = 计划项不可见）
  P10 当前项和活跃叶子（待做/进行中/阻塞）必须声明 `[前置: 无]` 或 `[前置: P...]`
  P11 前置 ID 必须存在；当前项前置必须全部已完成
  P12 父项/子项状态矛盾（已完成父项有活跃子项、待做父项有非放弃子项、
      进行中父项的子项全部已完成/放弃）
  P13 current item 必须是叶子，不能是父项组
  P14 计划依赖图不能有环
  P15 有未完成计划但没有任何可执行叶子时视为计划死锁（全部阻塞外部等待除外）
  P16 计划修订元数据必须存在（plan revision / last update / last changed item）
  P17 活跃叶子必须有当前计划修订号的 [复核: rN]；不得引用未来修订号

用法:
    python3 tools/check_plan.py            # 校验 PLAN.md
    python3 tools/check_plan.py --quiet    # 只报错误
退出码: 0 = 通过; 1 = 有问题
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import deque
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLAN = REPO / "PLAN.md"

STATUSES = ("待做", "进行中", "已完成", "阻塞", "放弃")
STATUS_ALT = "|".join(STATUSES)
# id 允许单个小写字母后缀（P158.11.2a / P158.11.2b 这类拆分项）；不含后缀的仍是主流写法
ITEM_RE = re.compile(
    rf"^(?P<dash>-- )?(?P<id>P\d+(?:\.\d+)*[a-z]?) (?P<content>\S.*?) <(?P<status>{STATUS_ALT})>$"
)
CURRENT_RE = re.compile(
    rf"^current item : (?P<id>P\d+(?:\.\d+)*[a-z]?) (?P<content>\S.*?) <(?P<status>{STATUS_ALT})>$"
)
PREREQ_RE = re.compile(r"\s*\[前置:\s*([^\]]*)\]\s*$")
PREREQ_PREFIX = "[前置:"
ITEM_ID_RE = re.compile(r"^P\d+(?:\.\d+)*[a-z]?$")
ACTIVE_STATUSES = ("待做", "进行中", "阻塞")
AUDIT_RE = re.compile(r"\s*\[复核:\s*r(\d+)\]\s*$")
PLAN_REVISION_RE = re.compile(r"^plan revision\s*:\s*(\d+)\s*$")
LAST_UPDATE_RE = re.compile(r"^last update\s*:\s*(\d{4}-\d{2}-\d{2})\s*$")
LAST_CHANGED_RE = re.compile(r"^last changed item\s*:\s*(P\d+(?:\.\d+)*[a-z]?)\s*$")


def _items(text: str) -> list[dict]:
    """收集计划项行（去掉首尾空白；跳过代码块/表格等不匹配行）。"""
    items = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("```") or line.startswith("|") or line.startswith(">"):
            continue
        m = ITEM_RE.match(line)
        if not m:
            continue
        item = {k: m.group(k) for k in ("dash", "id", "content", "status")}
        item["line"] = lineno
        items.append(item)
    return items


def _parent_of(item_id: str, ids: set[str] | None = None) -> str | None:
    """Return the semantic parent.

    Letter suffix items (P215.3.2e) belong to their base item when that base
    exists. Historical plans have suffix items without a base item; for those
    keep the older numeric-parent fallback so history remains readable.
    """
    if item_id[-1].islower():
        base = item_id[:-1]
        if ids is None or base in ids:
            return base
    return item_id.rsplit(".", 1)[0] if "." in item_id else None


def _split_prereq(content: str) -> tuple[str, list[str] | None]:
    """Split a trailing `[前置: ...]` declaration from content."""
    match = PREREQ_RE.search(content)
    if not match:
        return content, None
    raw = match.group(1).strip()
    refs = [] if raw == "无" else [part.strip() for part in raw.split(",") if part.strip()]
    return content[: match.start()].rstrip(), refs


def _split_audit(content: str) -> tuple[str, int | None]:
    """Split a trailing `[复核: rN]` declaration from content."""
    match = AUDIT_RE.search(content)
    if not match:
        return content, None
    return content[: match.start()].rstrip(), int(match.group(1))


def _plan_meta(text: str) -> dict:
    """Parse the plan revision metadata lines (plain text, not Markdown table)."""
    revisions: list[int] = []
    updates: list[str] = []
    changed: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        m = PLAN_REVISION_RE.match(line)
        if m:
            revisions.append(int(m.group(1)))
            continue
        m = LAST_UPDATE_RE.match(line)
        if m:
            updates.append(m.group(1))
            continue
        m = LAST_CHANGED_RE.match(line)
        if m:
            changed.append(m.group(1))
    return {"revisions": revisions, "updates": updates, "changed": changed}


def check(text: str) -> list[str]:
    errors: list[str] = []
    lines = [ln.strip() for ln in text.splitlines()]
    currents = [ln for ln in lines if ln.startswith("current item :")]

    # P1
    if len(currents) != 1:
        errors.append(f"P1: 需要恰好 1 条 `current item :` 行，实际 {len(currents)}")
        return errors

    cm = CURRENT_RE.match(currents[0])
    if not cm:
        errors.append(
            "P1: current item 行格式错误（应为 `current item : P0.1 内容 <状态>`）: "
            f"{currents[0]!r}"
        )
        return errors

    items = _items(text)

    # P8
    if not items:
        errors.append("P8: 计划树里没有任何计划项")
        return errors

    # P3 / P6：格式与状态词（非计划项的普通行不报错；这里只报"像计划但格式错"的行）
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("```", "|", ">", "#", "current item")):
            continue
        if re.match(r"^(-- )?P\d", line) and not ITEM_RE.match(line):
            errors.append(f"P3: 第 {lineno} 行计划项格式不合法: {line!r}")
        # P9: 3 个以上短横线 = 不匹配 ITEM_RE，会被静默跳过（P158.9.1 历史坑）
        if re.match(r"^-{3,}\s*P\d", line):
            errors.append(
                f"P9: 第 {lineno} 行用了 3 个以上短横线缩进，计划项不可见: {line!r}"
            )
        if "<" in line and ">" in line:
            m = re.search(r"<([^<>]*)>$", line)
            if m and re.match(r"^(-- )?P\d", line) and m.group(1) not in STATUSES:
                errors.append(f"P6: 第 {lineno} 行状态词非法 {m.group(1)!r}（只允许 {STATUSES}）")

    ids = [it["id"] for it in items]

    # P4
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        errors.append(f"P4: 计划 id 重复: {sorted(dup)}")

    bye = {it["id"]: it for it in items}
    current_id = cm.group("id")
    ids_set = set(ids)
    parent_ids = {_parent_of(it["id"], ids_set) for it in items if it["dash"]}
    leaves = [it for it in items if it["id"] not in parent_ids]
    item_prereqs: dict[str, list[str] | None] = {}
    item_audit: dict[str, int | None] = {}
    meta = _plan_meta(text)
    plan_revision: int | None = None
    for it in items:
        without_audit, audit_rev = _split_audit(it["content"])
        _base, refs = _split_prereq(without_audit)
        item_prereqs[it["id"]] = refs
        item_audit[it["id"]] = audit_rev
        if audit_rev is None and "[复核:" in it["content"]:
            errors.append(
                f"P17: {it['id']} 复核标记格式错误（应为末尾 [复核: rN]）"
            )
        if refs is None and PREREQ_PREFIX in without_audit:
            errors.append(
                f"P10: {it['id']} 前置条件格式错误（应位于内容末尾: [前置: 无] 或 [前置: P...]）"
            )
    if len(meta["revisions"]) != 1 or len(meta["updates"]) != 1 or len(meta["changed"]) != 1:
        errors.append(
            "P16: 需要恰好 1 条 plan revision / last update / last changed item 元数据"
        )
    else:
        plan_revision = meta["revisions"][0]
        if meta["changed"][0] not in bye:
            errors.append(f"P16: last changed item {meta['changed'][0]} 不在计划树中")

    # P2
    if current_id not in bye:
        errors.append(f"P2: current item {current_id} 不在计划树中")
    else:
        it = bye[current_id]
        if (it["content"], it["status"]) != (cm.group("content"), cm.group("status")):
            errors.append(
                "P2: current item 与计划树不一致: "
                f"current=({cm.group('content')!r}, {cm.group('status')}) "
                f"tree=({it['content']!r}, {it['status']})"
            )

    # P7: 父项可以整体标"进行中"(表示该组在做)，但**叶子项**最多一项 进行中，
    # 且当 current 标为 进行中 时，它必须是那个叶子项。
    leaf_doing = [it["id"] for it in leaves if it["status"] == "进行中"]
    if len(leaf_doing) > 1:
        errors.append(f"P7: 叶子项最多一项 进行中，实际: {leaf_doing}")
    if cm.group("status") == "进行中" and current_id not in leaf_doing:
        errors.append(f"P7: current 标 进行中，但叶子进行中项是 {leaf_doing or '（无）'}")
    if cm.group("status") not in ("待做", "进行中", "已完成"):
        errors.append(f"P7: current item 状态只能是 待做/进行中/已完成，实际 {cm.group('status')}")
    if cm.group("status") == "已完成":
        unfinished = [it["id"] for it in items
                      if it["status"] in ("待做", "进行中", "阻塞") and it["id"] != current_id]
        if unfinished:
            errors.append(f"P7: current 标已完成时仍有未完成项: {unfinished}")

    # P5: 父项必须存在（任意层级），层级深度上限 3 层（P1 / P1.1 / P1.1.1）
    for it in items:
        if it["dash"]:
            parent = _parent_of(it["id"], ids_set)
            if not parent or parent not in ids:
                errors.append(f"P5: 子项 {it['id']} 缺少父项 {parent}")
            elif it["id"].count(".") > 2:
                errors.append(f"P5: 子项 {it['id']} 层级过深（上限 3 层）")

    # P10: current item + active leaves must declare prerequisites.
    current_prereq = item_prereqs.get(current_id)
    if current_id in bye and current_prereq is None:
        errors.append(
            "P10: current item 必须在内容末尾声明 [前置: 无] 或 [前置: P...]"
        )
    for it in leaves:
        if it["id"] == current_id:
            continue
        if it["status"] in ACTIVE_STATUSES and item_prereqs[it["id"]] is None:
            errors.append(
                f"P10: 活跃叶子 {it['id']} 缺少 [前置: 无] 或 [前置: P...]"
            )

    # P11: prerequisite references must exist and be acyclic-ish/self-free.
    for it in items:
        refs = item_prereqs[it["id"]]
        if refs is None:
            continue
        for ref in refs:
            if not ITEM_ID_RE.match(ref):
                errors.append(f"P11: {it['id']} 前置 ID 格式非法: {ref!r}")
            elif ref == it["id"]:
                errors.append(f"P11: {it['id']} 不能以前置引用自己")
            elif ref not in bye:
                errors.append(f"P11: {it['id']} 的前置 {ref} 不在计划树中")
    if current_id in bye and current_prereq is not None:
        for ref in current_prereq:
            if ref in bye and bye[ref]["status"] != "已完成":
                errors.append(
                    f"P11: current item 的前置 {ref} 状态为 {bye[ref]['status']}，必须已完成"
                )

    # P12: parent/child status consistency.
    children: dict[str, list[dict]] = {}
    for it in items:
        if not it["dash"]:
            continue
        parent = _parent_of(it["id"], ids_set)
        if parent:
            children.setdefault(parent, []).append(it)
    for parent, child_items in children.items():
        if parent not in bye:
            continue
        pstatus = bye[parent]["status"]
        active_children = [c["id"] for c in child_items if c["status"] in ACTIVE_STATUSES]
        if pstatus == "已完成" and active_children:
            errors.append(
                f"P12: 父项 {parent} 已完成但有活跃子项 {active_children}"
            )
        if pstatus == "待做" and any(c["status"] != "放弃" for c in child_items):
            errors.append(
                f"P12: 父项 {parent} 待做但有非放弃子项；应更新父项状态或更正子项"
            )
        if pstatus == "进行中" and all(c["status"] in ("已完成", "放弃") for c in child_items):
            errors.append(
                f"P12: 父项 {parent} 进行中但所有子项均已完成/放弃"
            )

    # P13: current item must be a leaf task, not a parent group.
    if current_id in bye and current_id in parent_ids:
        errors.append(f"P13: current item {current_id} 是父项，必须选择叶子任务")

    # P14: dependency graph must be acyclic.
    graph: dict[str, set[str]] = {
        it["id"]: set(item_prereqs.get(it["id"]) or []) for it in items
    }
    indegree = {node: 0 for node in graph}
    reverse: dict[str, list[str]] = {node: [] for node in graph}
    for node, refs in graph.items():
        for ref in refs:
            if ref in graph:
                indegree[node] += 1
                reverse[ref].append(node)
    queue = deque(sorted(node for node, degree in indegree.items() if degree == 0))
    order: list[str] = []
    while queue:
        node = queue.popleft()
        order.append(node)
        for child in reverse[node]:
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if len(order) != len(graph):
        cyclic = sorted(set(graph) - set(order))
        errors.append(f"P14: 计划依赖图存在环/被环阻塞: {cyclic}")

    # P15: no executable leaf while unfinished work remains.
    unfinished = [it for it in leaves if it["status"] in ACTIVE_STATUSES]
    if unfinished:
        ready = [
            it["id"] for it in unfinished
            if it["status"] in ("待做", "进行中")
            and all(
                ref in bye and bye[ref]["status"] == "已完成"
                for ref in (item_prereqs.get(it["id"]) or [])
            )
        ]
        if not ready and any(it["status"] != "阻塞" for it in unfinished):
            errors.append(
                "P15: 有未完成计划但无可执行叶子（计划死锁）: "
                + ", ".join(f"{it['id']}({it['status']})" for it in unfinished)
            )

    # P17: active leaves must be audited at the current plan revision.
    if plan_revision is not None:
        for it in leaves:
            if it["status"] not in ACTIVE_STATUSES:
                continue
            rev = item_audit.get(it["id"])
            if rev is None:
                errors.append(
                    f"P17: 活跃叶子 {it['id']} 缺少 [复核: r{plan_revision}]"
                )
            elif rev != plan_revision:
                errors.append(
                    f"P17: 活跃叶子 {it['id']} 的复核版本 r{rev} != current r{plan_revision}"
                )
        for it in items:
            rev = item_audit.get(it["id"])
            if rev is not None and rev > plan_revision:
                errors.append(
                    f"P17: {it['id']} 的复核版本 r{rev} 超过 current r{plan_revision}"
                )

    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description="校验 PLAN.md 计划树格式")
    ap.add_argument("--quiet", action="store_true", help="只输出错误")
    args = ap.parse_args()

    if not PLAN.exists():
        print(f"❌ 缺少 {PLAN}", file=sys.stderr)
        return 1

    errors = check(PLAN.read_text(encoding="utf-8"))
    if errors:
        print("❌ PLAN.md 校验失败:", file=sys.stderr)
        for e in errors:
            print(f"   - {e}", file=sys.stderr)
        return 1

    if not args.quiet:
        items = _items(PLAN.read_text(encoding="utf-8"))
        print(f"✅ PLAN.md 通过 ({len(items)} 个计划项)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
