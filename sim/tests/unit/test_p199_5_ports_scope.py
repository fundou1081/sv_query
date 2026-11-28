"""P199.5 — `ports` accepts module names and elaborated instance paths."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _run(sv: Path, module: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "ports", module, "-f", str(sv), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-400:]
    return json.loads(proc.stdout)


def _unique(tmp_path: Path) -> Path:
    sv = tmp_path / "ports_unique.sv"
    sv.write_text(
        "module child(input logic a, output logic b);\n"
        "  assign b = a;\n"
        "endmodule\n"
        "module top(input logic x, output logic y);\n"
        "  child u_child(.a(x), .b(y));\n"
        "endmodule\n")
    return sv


def test_module_name_resolves_one_instance(tmp_path):
    data = _run(_unique(tmp_path), "child")
    assert data["ok"] is True
    assert data["count"] == 2
    assert data["resolved_scopes"] == ["top.u_child"]
    assert data["ambiguous"] is False
    assert {p["instance"] for p in data["ports"]} == {"top.u_child"}
    assert len({(p["port"], p["instance"]) for p in data["ports"]}) == data["count"]


def test_elaborated_path_is_exact(tmp_path):
    data = _run(_unique(tmp_path), "top.u_child")
    assert data["ok"] is True
    assert data["count"] == 2
    assert data["resolved_scopes"] == ["top.u_child"]


def test_ambiguous_module_name_is_explicit(tmp_path):
    sv = tmp_path / "ports_two.sv"
    sv.write_text(
        "module child(input logic a, output logic b);\n"
        "  assign b = a;\n"
        "endmodule\n"
        "module top(input logic x, output logic y);\n"
        "  child u0(.a(x), .b(y));\n"
        "  child u1(.a(x), .b(y));\n"
        "endmodule\n")
    data = _run(sv, "child")
    assert data["ok"] is True
    assert data["ambiguous"] is True
    assert data["count"] == 4
    assert data["resolved_scopes"] == ["top.u0", "top.u1"]
    assert {p["instance"] for p in data["ports"]} == {"top.u0", "top.u1"}


def test_unknown_module_fails_structured(tmp_path):
    proc = subprocess.run(
        [sys.executable, "run_cli.py", "ports", "definitely_no_such_module",
         "-f", str(_unique(tmp_path)), "--json"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 1
    data = json.loads(proc.stdout)
    assert data["ok"] is False
    assert "module has no ports" in data["error"]
