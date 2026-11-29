"""P199.19 — line_is_lhs handles else-only, compound and deep one-line forms."""
from __future__ import annotations

from sv_query.trace.core.source_assignment import line_is_lhs


def test_else_only_assignment_after_other_statement():
    text = "always_comb begin if (s) q <= d; else r <= 1'b0; end"
    assert line_is_lhs(text, "q") is True
    assert line_is_lhs(text, "r") is True
    assert line_is_lhs("logic q = d;", "q") is False
    assert line_is_lhs("parameter q = 8;", "q") is False
    assert line_is_lhs("constraint c { q <= d; }", "q") is False


def test_compound_condition_does_not_become_lhs():
    text = "if (s && (t <= d)) z <= d;"
    assert line_is_lhs(text, "z") is True
    assert line_is_lhs(text, "t") is False
    assert line_is_lhs("if (a <= b) q <= d;", "a") is False
    assert line_is_lhs("if (a <= b) q <= d;", "q") is True


def test_deep_prefixes_and_non_statement_assignments():
    deep = "begin " * 8 + "q <= d;" + " end" * 8
    assert line_is_lhs(deep, "q") is True
    assert line_is_lhs("foo(q <= d);", "q") is False
    assert line_is_lhs('$display("q <= d");', "q") is False
    assert line_is_lhs("// q <= d", "q") is False
    assert line_is_lhs("q == d;", "q") is False
    assert line_is_lhs("mem[0] <= d;", "top.mem[0]") is True
    assert line_is_lhs('msg = "q <= d";', "q") is False
    assert line_is_lhs('$display("http://x"); q <= d;', "q") is True
