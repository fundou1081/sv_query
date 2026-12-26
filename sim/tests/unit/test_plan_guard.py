"""Plan revision/audit-stamp tool tests."""
from __future__ import annotations

import pytest
from check_plan import check
from plan_guard import (
    PlanGuardError,
    audit_data,
    begin_update_text,
    init_plan_text,
    stamp_plan_text,
)

RAW_PLAN = """# PLAN

## 当前项

current item : P0.1 工具 <待做>

## 计划树

P0 父项 <进行中>
-- P0.1 工具 [前置: 无] <待做>
-- P0.2 另一项 [前置: 无] <待做>
"""


def initialized() -> str:
    return init_plan_text(RAW_PLAN, "P0.1", "2026-12-15")


def test_init_adds_metadata_and_stamps_active_leaves():
    text = initialized()
    assert check(text) == []
    assert "plan revision : 1" in text
    assert "current item : P0.1 工具 [前置: 无] [复核: r1] <待做>" in text
    assert "-- P0.2 另一项 [前置: 无] [复核: r1] <待做>" in text


def test_begin_update_rotates_revision_and_makes_leaves_stale():
    text = begin_update_text(initialized(), "P0.2", "2026-12-16")
    data = audit_data(text)
    assert data["revision"] == 2
    assert data["last_changed_item"] == "P0.2"
    assert sorted(data["stale"]) == ["P0.1", "P0.2"]
    assert any(e.startswith("P17") for e in data["errors"])


def test_stamp_all_closes_update_and_rewrites_current_line():
    text = begin_update_text(initialized(), "P0.2", "2026-12-16")
    text, updated = stamp_plan_text(text, None, True)
    assert updated == ["P0.1", "P0.2"]
    assert check(text) == []
    assert "current item : P0.1 工具 [前置: 无] [复核: r2] <待做>" in text


def test_begin_update_refuses_when_previous_update_is_open():
    text = begin_update_text(initialized(), "P0.2", "2026-12-16")
    with pytest.raises(PlanGuardError, match="未通过检查"):
        begin_update_text(text, "P0.1", "2026-12-17")


def test_stamp_rejects_non_active_target():
    text = initialized()
    with pytest.raises(PlanGuardError, match="活跃叶子"):
        stamp_plan_text(text, ["P0"], False)


def test_audit_data_lists_ready_and_current():
    data = audit_data(initialized())
    assert data["revision"] == 1
    assert data["stale"] == []
    rows = {row["id"]: row for row in data["active_leaves"]}
    assert rows["P0.1"]["ready"] is True
    assert rows["P0.1"]["current"] is True
    assert rows["P0.2"]["ready"] is True
