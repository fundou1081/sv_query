"""P218 B0 — bounded structural invariant sweep (metadata only, no Verilator)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
from sv_query.trace.core.query.consistency import _check_bit_mapping  # noqa: E402
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

CORPORA = [ROOT / "sim/tests/fixtures/golden_mini",
           ROOT / "sim/tests/fixtures/p218"]

# Exact bounded residual (O-1): fixture -> (node regex, count, parent_range).
O1 = {
    "golden_dataflow_39_cordic_pipeline": (re.compile(r"\.iteration\[\d\]$"),
                                           24, (0, 0)),
    "golden_dataflow_41_cla_nested_generate": (
        re.compile(r"^carry_lookahead_adder\.(c\[-1\]|c\[1:-1\]|g\[0:-1\]|p\[0:-1\])$"),
        4, (0, 15)),
}


def _fixtures():
    seen, out = set(), []
    for corpus in CORPORA:
        for p in sorted(corpus.iterdir()):
            if p.suffix not in (".sv", ".v") or p.stem in seen:
                continue
            seen.add(p.stem)
            out.append(p)
    return out


def _graph(path: Path):
    t = UnifiedTracer(sources={str(path): path.read_text(errors="replace")},
                      log_level="ERROR")
    t.build_graph(use_cache=False)
    return t.get_graph()


def _oob(graph):
    result = _check_bit_mapping(graph, None)
    return [v for v in result["violations"]
            if v["kind"] == "parent_range_out_of_bounds"]


def test_o1_bounded_residual_exact_multiset():
    assert _fixtures(), "no fixtures discovered"
    observed = {}
    for path in _fixtures():
        graph = _graph(path)
        assert graph is not None and list(graph.nodes()), path.name
        violations = _oob(graph)
        if violations:
            observed[path.stem] = violations
    assert set(observed) == set(O1), (
        sorted(observed), sorted(O1))
    for stem, violations in observed.items():
        pattern, count, parent_range = O1[stem]
        assert len(violations) == count, (stem, len(violations), count)
        for v in violations:
            assert pattern.search(v["node"]), (stem, v["node"])
            assert tuple(v["parent_range"]) == parent_range, (stem, v)
    total = sum(len(v) for v in observed.values())
    assert total == sum(spec[1] for spec in O1.values())
