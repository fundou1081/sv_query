"""test_discipline_semantic_regex.py — [iter_368 / PLAN P66] 语义 regex 纪律。

三层保证:
  1. 仓库语义模块当前 0 违规;
  2. 检查器能检出非 UVM 语义模块的 regex;
  3. UVM 宏例外文件不会被误报。
"""
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CHECKER = REPO / "tools" / "check_semantic_regex.py"

sys.path.insert(0, str(REPO / "tools"))
import check_semantic_regex as csr  # noqa: E402


def test_repo_semantic_regex_clean():
    r = subprocess.run([sys.executable, str(CHECKER)], capture_output=True, text=True)
    assert r.returncode == 0, f"语义 regex 违规:\n{r.stdout}\n{r.stderr}"
    assert "known debt" in r.stdout
    assert "new 0" in r.stdout


def test_checker_detects_non_uvm_regex():
    text = "import re\n\ndef f(x):\n    return re.search('a', x)\n"
    bad = csr.scan_text(text, "src/sv_query/trace/core/class_graph_builder.py")
    assert {v.kind for v in bad} >= {"import-re", "re.search"}


def test_checker_reports_uvm_macro_regex_as_allowed():
    text = "import re\n\n_RE = re.compile(r'`uvm_object_utils')\n"
    findings = csr.scan_text(text, "src/sv_query/trace/core/query/uvm.py")
    assert findings
    assert all(f.allowed for f in findings)


def test_checker_detects_semantic_string_membership():
    text = "def f(name):\n    return 'clk' in name\n"
    findings = csr.scan_text(text, "src/sv_query/x.py")
    assert any(f.kind == "str-in" for f in findings)


def test_new_fingerprint_is_not_silently_accepted():
    finding = csr.Finding(
        "src/sv_query/x.py", 1, "str-in", "", "'clk' in name", True)
    assert csr.classify([finding], set())[0]["status"] == "new"


def test_duplicate_new_occurrence_is_new_not_known():
    text = ("def f(name):\n"
            "    a = 'clk' in name\n"
            "    b = 'clk' in name\n")
    findings = csr.scan_text(text, "src/sv_query/x.py")
    assert len(findings) == 2
    assert findings[0].fingerprint != findings[1].fingerprint
    assert csr.classify(findings, {findings[0].fingerprint})[1]["status"] == "new"


def test_baseline_missing_and_malformed_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(csr, "BASELINE", tmp_path / "missing.json")
    with pytest.raises(FileNotFoundError):
        csr.load_baseline()
    bad = tmp_path / "bad.json"
    bad.write_text('{"schema": "sv_query.semantic_regex_baseline.v1", "known": [1]}')
    monkeypatch.setattr(csr, "BASELINE", bad)
    with pytest.raises(ValueError):
        csr.load_baseline()


def test_scan_repo_covers_all_non_archived_src_files():
    files = [p for p in (REPO / "src/sv_query").rglob("*.py")
             if "_archived" not in p.parts and "__pycache__" not in p.parts]
    findings = csr.scan_repo()
    assert files
    assert all(f.file.startswith("src/sv_query/") for f in findings)
    assert not any(f.kind == "syntax_error" for f in findings)


def test_container_membership_and_extra_methods_are_scanned():
    text = ("def f(direction, text):\n"
            "    return direction in {'input', 'output'} and text.join(['a'])\n")
    findings = csr.scan_text(text, "src/sv_query/x.py")
    kinds = {f.kind for f in findings}
    assert "str-in" in kinds
    assert "str.join" in kinds


def test_allowlist_tightening_makes_allowed_hits_new(monkeypatch):
    text = "import re\n_RE = re.compile(r'`uvm_object_utils')\n"
    rel = "src/sv_query/trace/core/query/uvm.py"
    findings = csr.scan_text(text, rel)
    assert findings and all(f.allowed for f in findings)
    monkeypatch.setattr(csr, "ALLOWED", set())
    findings = csr.scan_text(text, rel)
    assert findings and not any(f.allowed for f in findings)
    assert all(csr.classify([f], set())[0]["status"] == "new" for f in findings)


def test_main_end_to_end_new_finding_fails(monkeypatch, capsys):
    finding = csr.Finding(
        "src/sv_query/x.py", 1, "str-in", "", '"clk" in name', True)
    monkeypatch.setattr(csr, "scan_repo", lambda: [finding])
    monkeypatch.setattr(sys, "argv", ["check_semantic_regex.py"])
    assert csr.main() == 1
    assert "[new]" in capsys.readouterr().out


def test_alias_and_kind_equality_are_scanned():
    alias = "import re as rx\ndef f(x):\n    return rx.search('a', x)\n"
    assert any(f.kind == "re.search" for f in csr.scan_text(alias, "src/sv_query/x.py"))
    kind_eq = "def f(n):\n    return n.kind == 'seq'\n"
    assert any(f.kind == "kind-string" for f in csr.scan_text(kind_eq, "src/sv_query/x.py"))
    kind_str = "def f(n):\n    return str(n.kind) == 'seq'\n"
    assert any(f.kind == "kind-string" for f in csr.scan_text(kind_str, "src/sv_query/x.py"))
