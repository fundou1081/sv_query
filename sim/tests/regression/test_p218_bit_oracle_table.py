"""P218 B0 — canonical differential bit-oracle table (no Verilator)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
from sv_query.trace.unified_tracer import UnifiedTracer  # noqa: E402

FIX = ROOT / "sim/tests/fixtures/p218"
TABLE = ROOT / "tools/oracle/p218_bit_oracle.json"
CONSTANTS = {"1'b0": 0, "1'b1": 1}


def _load():
    return json.loads(TABLE.read_text(encoding="utf-8"))


def _tracer(path: Path) -> UnifiedTracer:
    t = UnifiedTracer(sources={str(path): path.read_text()}, log_level="ERROR")
    t.build_graph(use_cache=False)
    return t


def _norm(drivers) -> tuple[set[str], dict[str, int]]:
    data, consts = set(), {}
    for d in drivers:
        nid = d.id
        if nid in CONSTANTS:
            consts[nid] = CONSTANTS[nid]
        else:
            data.add(nid)
    return data, consts


def _fixture_params():
    return [(f["id"], f) for f in _load()["fixtures"]]


@pytest.mark.parametrize("fid,fx", _fixture_params())
def test_source_digest(fid, fx):
    src = (FIX / f"{fid}.sv").read_text(encoding="utf-8")
    assert hashlib.sha256(src.encode()).hexdigest() == fx["source_sha256"]


@pytest.mark.parametrize("fid,fx", _fixture_params())
def test_drivers_match_oracle(fid, fx):
    t = _tracer(FIX / f"{fid}.sv")
    for dst, exp in fx["expected"].items():
        data, consts = _norm(t.trace_fanin(dst))
        assert set(exp["data_drivers"]).issubset(set(exp["support"]))
        assert set(exp["support"]) - set(exp["data_drivers"]) == set(
            exp["control_bits"])
        if exp["constant"] is not None:
            assert data == set(), (dst, sorted(data))
            outcome = t.trace_fanin_outcome(dst)
            assert outcome.unknown is None, (dst, outcome.unknown)
            if consts:
                assert set(consts.values()) == {exp["constant"]}
            else:
                assert exp["constant"] == 0, (dst, "non-zero constant lacks literal")
        else:
            assert data == set(exp["data_drivers"]), (dst, sorted(data))
            assert consts == {}, (dst, "unexpected constant driver")


@pytest.mark.parametrize("fid,fx", _fixture_params())
def test_fanout_membership_and_reversed_absence(fid, fx):
    t = _tracer(FIX / f"{fid}.sv")
    dst_range = _dst_index(fx)
    positives: dict[str, set[str]] = {}
    for dest, exp in fx["expected"].items():
        for src in exp["data_drivers"]:
            positives.setdefault(src, set()).add(dest)
    for src, dests in positives.items():
        fanout = {n.id for n in t.trace_fanout(src)}
        for dest in dests:
            assert dest in fanout, (src, dest, sorted(fanout))
        src_index = int(src.rsplit("[", 1)[1].rstrip("]"))
        for dest in dests:
            wrong = _mirror(dest, dests, src_index, dst_range)
            if wrong is not None and wrong not in dests:
                assert wrong not in fanout, (src, wrong)


def _dst_index(fx):
    bits = fx["expected"].keys()
    edges = [int(b.rsplit("[", 1)[1].rstrip("]")) for b in bits]
    return min(edges), max(edges)


def _mirror(dest, dests, src_index, dst_range):
    lo, hi = dst_range
    name = dest.rsplit("[", 1)[0]
    for cand in (src_index, hi + lo - src_index):
        if lo <= cand <= hi:
            cid = f"{name}[{cand}]"
            if cid not in dests:
                return cid
    return None


def test_table_fixture_count_pinned():
    assert len(_load()["fixtures"]) == 20


def test_table_has_b0_subset_only():
    ops = {fx["axes"]["op"] for fx in _load()["fixtures"]}
    assert ops <= {"copy", "part_select", "bitwise_and", "bitwise_or",
                   "bitwise_xor", "bitwise_not", "ternary", "shift"}
