"""P218 B0 — oracle generator method self-tests (no sv_query, no Verilator)."""
from __future__ import annotations

import p218_oracle_gen as gen


def _rows(nbits, fn):
    return [{"x": x, "bits": fn(x)} for x in range(1 << nbits)]


def _bits(names, values):
    return {n: (values >> i) & 1 for i, n in enumerate(names)}


def _names(prefix, width):
    return [f"{prefix}[{i}]" for i in range(width)]


def test_bitwise_and_support():
    out = _names("out", 4)
    map_ = ([(i, f"a[{i}]") for i in range(4)]
            + [(4 + i, f"b[{i}]") for i in range(4)])
    rows = _rows(8, lambda x: _bits(
        out, (x & 0xF) & ((x >> 4) & 0xF)))
    exp = gen.support_from_truth_table(rows, 8, map_, out)
    for j in range(4):
        assert exp[out[j]]["support"] == sorted([f"a[{j}]", f"b[{j}]"])
        assert exp[out[j]]["constant"] is None


def test_bitwise_or_support():
    out = _names("out", 4)
    map_ = ([(i, f"a[{i}]") for i in range(4)]
            + [(4 + i, f"b[{i}]") for i in range(4)])
    rows = _rows(8, lambda x: _bits(
        out, (x & 0xF) | ((x >> 4) & 0xF)))
    exp = gen.support_from_truth_table(rows, 8, map_, out)
    for j in range(4):
        assert exp[out[j]]["support"] == sorted([f"a[{j}]", f"b[{j}]"])


def test_bitwise_xor_support_not_constant():
    out = _names("out", 4)
    map_ = ([(i, f"a[{i}]") for i in range(4)]
            + [(4 + i, f"b[{i}]") for i in range(4)])
    rows = _rows(8, lambda x: _bits(
        out, (x & 0xF) ^ ((x >> 4) & 0xF)))
    exp = gen.support_from_truth_table(rows, 8, map_, out)
    for j in range(4):
        assert exp[out[j]]["support"] == sorted([f"a[{j}]", f"b[{j}]"])
        assert exp[out[j]]["constant"] is None


def test_ternary_support_includes_selector():
    out = _names("out", 2)
    map_ = [(0, "sel"), (1, "a[0]"), (2, "a[1]"), (3, "b[0]"), (4, "b[1]")]

    def fn(x):
        sel = x & 1
        a = (x >> 1) & 3
        b = (x >> 3) & 3
        return _bits(out, a if sel else b)

    exp = gen.support_from_truth_table(_rows(5, fn), 5, map_, out)
    control = {"sel"}
    for j in range(2):
        assert control <= set(exp[out[j]]["support"])
        data = set(exp[out[j]]["support"]) - control
        assert data == {f"a[{j}]", f"b[{j}]"}


def test_fixed_shift_support():
    out = _names("out", 4)
    map_ = [(i, f"a[{i}]") for i in range(4)]
    rows = _rows(4, lambda x: _bits(out, (x << 1) & 0xF))
    exp = gen.support_from_truth_table(rows, 4, map_, out)
    assert exp[out[0]]["support"] == []
    assert exp[out[0]]["constant"] == 0
    for j in range(1, 4):
        assert exp[out[j]]["support"] == [f"a[{j - 1}]"]
        assert exp[out[j]]["constant"] is None


def _fx(dst, src, **axes):
    return {"dst": dst, "free_inputs": [src],
            "src_slice": axes.pop("src_slice", src), "axes": axes}


def test_rule_copy_equal_descending():
    exp = gen._rule_expected(_fx(
        {"name": "y", "msb": 3, "lsb": 0}, {"name": "a", "msb": 3, "lsb": 0}))
    for j in range(4):
        assert exp[f"top.y[{j}]"]["data_drivers"] == [f"top.a[{j}]"]


def test_rule_ascending_copy():
    exp = gen._rule_expected(_fx(
        {"name": "y", "msb": 0, "lsb": 3}, {"name": "a", "msb": 0, "lsb": 3}))
    for j in range(4):
        assert exp[f"top.y[{j}]"]["data_drivers"] == [f"top.a[{j}]"]


def test_rule_unsigned_extend_constant_high():
    exp = gen._rule_expected(_fx(
        {"name": "y", "msb": 7, "lsb": 0}, {"name": "a", "msb": 3, "lsb": 0}))
    for j in range(4):
        assert exp[f"top.y[{j}]"]["data_drivers"] == [f"top.a[{j}]"]
    for j in range(4, 8):
        assert exp[f"top.y[{j}]"]["data_drivers"] == []
        assert exp[f"top.y[{j}]"]["constant"] == 0


def test_rule_signed_extend():
    exp = gen._rule_expected(_fx(
        {"name": "y", "msb": 7, "lsb": 0}, {"name": "a", "msb": 3, "lsb": 0},
        signed=True))
    for j in range(4):
        assert exp[f"top.y[{j}]"]["data_drivers"] == [f"top.a[{j}]"]
    for j in range(4, 8):
        assert exp[f"top.y[{j}]"]["data_drivers"] == ["top.a[3]"]


def test_rule_truncate():
    exp = gen._rule_expected(_fx(
        {"name": "y", "msb": 3, "lsb": 0}, {"name": "a", "msb": 7, "lsb": 0}))
    for j in range(4):
        assert exp[f"top.y[{j}]"]["data_drivers"] == [f"top.a[{j}]"]


def test_rule_part_select_lsb_aligned():
    exp = gen._rule_expected(_fx(
        {"name": "y", "msb": 3, "lsb": 0}, {"name": "a", "msb": 7, "lsb": 0},
        src_slice={"name": "a", "msb": 5, "lsb": 2}))
    for j in range(4):
        assert exp[f"top.y[{j}]"]["data_drivers"] == [f"top.a[{j + 2}]"]


def test_rule_ascending_part_select_nonzero_lsb():
    exp = gen._rule_expected(_fx(
        {"name": "y", "msb": 0, "lsb": 1}, {"name": "a", "msb": 0, "lsb": 7},
        src_slice={"name": "a", "msb": 4, "lsb": 7}))
    assert exp["top.y[1]"]["data_drivers"] == ["top.a[7]"]
    assert exp["top.y[0]"]["data_drivers"] == ["top.a[6]"]
