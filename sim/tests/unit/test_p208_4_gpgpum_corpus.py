"""P208.4 — pinned GPGPU M corpus runner (no network in tests)."""
from __future__ import annotations

import re
from pathlib import Path

from tools.gpgpum_corpus import PINNED, URL, write_filelist


def test_pin_is_immutable_commit_and_public_url():
    assert URL == "https://github.com/ai4chipc/gpgpum.git"
    assert re.fullmatch(r"[0-9a-f]{40}", PINNED)


def test_filelist_uses_generic_technology_only(tmp_path):
    project = tmp_path / "gpgpu-p4"
    config = project / "build" / "minimal" / "rtl" / "gpu_config_pkg.sv"
    config.parent.mkdir(parents=True)
    config.write_text("package gpu_config_pkg; endpackage\n")
    for rel in (
        "rtl/common", "rtl/control", "rtl/core", "rtl/execution",
        "rtl/interconnect", "rtl/memory", "rtl/monitor", "rtl/top",
        "rtl/technology/generic",
    ):
        d = project / rel
        d.mkdir(parents=True)
        (d / f"{rel.rsplit('/', 1)[-1]}.sv").write_text("module m; endmodule\n")
    # asic/fpga variants must not be in the filelist
    (project / "rtl/technology/asic").mkdir(parents=True)
    (project / "rtl/technology/asic/dup.sv").write_text("module dup; endmodule\n")
    out = tmp_path / "corpus.f"
    write_filelist(project, out)
    lines = out.read_text().splitlines()
    assert str(config) in lines
    assert all(Path(x).is_absolute() for x in lines)
    assert not any("technology/asic" in x or "technology/fpga" in x for x in lines)
    assert len(lines) == 1 + 9


def test_tool_help_is_importable():
    import subprocess
    import sys
    proc = subprocess.run(
        [sys.executable, "tools/gpgpum_corpus.py", "--help"],
        cwd=Path(__file__).resolve().parents[3],
        capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0
    assert "prepare" in proc.stdout and "smoke" in proc.stdout
