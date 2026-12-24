"""P218 B0 — contract traceability matrix schema (lightweight)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MATRIX = ROOT / "docs/dev/p218_contract_matrix.json"
ORACLE = ROOT / "tools/oracle/p218_bit_oracle.json"


def test_matrix_schema_and_reasons():
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    oracle = json.loads(ORACLE.read_text(encoding="utf-8"))
    fixtures = {f["id"] for f in oracle["fixtures"]}
    assert matrix["rows"]
    for row in matrix["rows"]:
        assert row["clause"].strip()
        assert row["positive"].strip()
        assert row["negative"].strip()
        assert row["surface"]
        path, _, fid = row["oracle"].partition("#")
        assert (ROOT / path).is_file(), path
        assert fid in fixtures, fid
        for unsupported in row.get("unsupported", []):
            assert unsupported["surface"].strip()
            assert unsupported["reason"].strip()
            assert unsupported["coverage_owner"].strip()


def test_matrix_references_at_least_one_oracle_backed_case():
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    refs = {row["oracle"].split("#", 1)[1] for row in matrix["rows"]}
    assert "copy_equal" in refs
    assert "asc_zero_ext" in refs
