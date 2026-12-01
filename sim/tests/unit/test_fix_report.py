"""
TDD: fix report CLI 命令 (Req-16 续)

[ADD 2026-06-12] 'fix report' 按修复方向分类所有 elaboration 错误
配合 strict=True 默认 (Req-15 后续), 给用户'从哪里开始修'的指引.

测试场景:
1. 多错误分类: MissingTimeScale / UndeclaredIdentifier / TooFewArguments 等
2. 输出: 总数 / 受影响文件数 / 每个 category 详情 / fix command
3. JSON 输出含 by_category / by_code / auto_fixable count
4. 无错时报 'Project is clean'
4b. [iter_226] 拿不到任何结构化诊断时**必须非零退出** (不得伪装成 clean)
5. help 文档化
"""
import json
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

REPO_ROOT = Path(__file__).resolve().parents[3]
RUN_CLI_PATH = str(REPO_ROOT / "run_cli.py")
SRC_DIR = str(REPO_ROOT / "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)


def _run(*args):
    return subprocess.run(
        ["python3", RUN_CLI_PATH, *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )


# ----------------------------------------------------------------------------
# 单元测试
# ----------------------------------------------------------------------------

def test_fix_recommendations_cover_common_codes():
    """FIX_RECOMMENDATIONS 应含常见错误码"""
    from sv_query.cli.core.diagnose.report import FIX_RECOMMENDATIONS
    expected = {"MissingTimeScale", "UndeclaredIdentifier", "TooFewArguments", "UnknownModule", "CaseTypeMismatch", "DuplicateDefinition", "EmptyMember"}
    for code in expected:
        assert code in FIX_RECOMMENDATIONS, f"缺 {code} 修复建议"
        assert "fix_command" in FIX_RECOMMENDATIONS[code]
        assert "auto_fixable" in FIX_RECOMMENDATIONS[code]
    print(f"✅ FIX_RECOMMENDATIONS 覆盖 {len(FIX_RECOMMENDATIONS)} 常见错误码")


# ----------------------------------------------------------------------------
# CLI 集成测试
# ----------------------------------------------------------------------------

def _setup_three_sv():
    """建 3 个 SV 模拟多种错误:
    - a.sv: 缺 timescale
    - b.sv: 引用未定义类型 (UndeclaredIdentifier)
    - c.sv: 引用 b 但 typedef 顺序错
    """
    tmpdir = tempfile.mkdtemp()
    a = Path(tmpdir) / "a.sv"
    a.write_text("module a (input wire clk, output wire q); other u_other (.clk(clk), .q(q)); endmodule\n")
    b = Path(tmpdir) / "b.sv"
    # b 引用 undeclared type "my_type"
    b.write_text("`timescale 1ns/1ps\nmodule b (input wire clk, output reg q);\n  always_ff @(posedge clk) q <= MY_UNDEFINED_TYPE;\nendmodule\n")
    c = Path(tmpdir) / "c.sv"
    c.write_text("`timescale 1ns/1ps\nmodule c (input wire clk, output reg q);\n  always_ff @(posedge clk) q <= ~q;\nendmodule\n")
    fl = Path(tmpdir) / "test.f"
    fl.write_text(f"{a.absolute()}\n{b.absolute()}\n{c.absolute()}\n")
    return tmpdir, str(fl)


def test_fix_report_lists_categories():
    """fix report 列出错误类别 + 受影响文件数 + 修复建议

    pyslang 11.0+ 不再报告 MissingTimeScale, 因此本测试只验证
    _setup_three_sv() 实际产生的错误 (UnknownModule / UndeclaredIdentifier) 能被正确分类.
    """
    tmpdir, fl = _setup_three_sv()
    r = _run("diagnose", "report", "--filelist", fl, "--log-level", "ERROR")
    assert r.returncode == 0
    # 关键 sections
    assert "Fix Report" in (r.stdout + r.stderr)
    assert "Total errors" in (r.stdout + r.stderr)
    assert "Affected files" in (r.stdout + r.stderr)
    assert "Error Categories" in (r.stdout + r.stderr)
    assert "Summary" in (r.stdout + r.stderr)
    # UnknownModule 和 UndeclaredIdentifier (pyslang 11.0+ 实际产生的错误)
    assert "UndeclaredIdentifier" in (r.stdout + r.stderr)
    assert "UnknownModule" in (r.stdout + r.stderr)
    # auto-fixable / manual 标记
    assert "auto-fixable" in (r.stdout + r.stderr) or "manual" in (r.stdout + r.stderr)
    print("✅ fix report: 列出 category + 受影响文件 + 修复建议")


def test_fix_report_json_structure():
    """fix report --json 应含 by_category / by_code / auto_fixable"""
    tmpdir, fl = _setup_three_sv()
    r = _run("diagnose", "report", "--filelist", fl, "--log-level", "ERROR", "--json")
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert "total_errors" in data
    assert "total_unique_files" in data
    assert "by_category" in data
    assert "by_code" in data
    assert "auto_fixable" in data
    # by_category 应含每个 category 的 count / unique_files / sample_errors
    for _cat, info in data["by_category"].items():
        assert "count" in info
        assert "unique_files" in info
        assert "sample_errors" in info
    print("✅ fix report --json: 结构完整 (by_category / by_code / auto_fixable)")


def test_fix_report_clean_project():
    """完整无错 SV 应报 'Project is clean'"""
    tmpdir = tempfile.mkdtemp()
    sv = Path(tmpdir) / "clean.sv"
    sv.write_text("`timescale 1ns/1ps\nmodule clean (input wire clk, output reg q);\n  always_ff @(posedge clk) q <= ~q;\nendmodule\n")
    fl = Path(tmpdir) / "test.f"
    fl.write_text(f"{sv.absolute()}\n")
    r = _run("diagnose", "report", "--filelist", fl, "--log-level", "ERROR")
    assert r.returncode == 0
    assert "Project is clean" in (r.stdout + r.stderr)
    print("✅ fix report: 完整无错 SV → 'Project is clean'")


def test_fix_report_unresolvable_filelist_fails_loudly():
    """[iter_226] 拿不到任何结构化诊断 → 非零退出 + 说清原因 (不得报 clean)。

    构造: filelist 里只有一个不存在的文件 → SVCompiler 抛 CompilationError,
    但 `_elaboration_errors` 仍为空 (这是"输入无效", 不是"RTL 有错")。
    collect_elaboration_diagnostics 的契约: 这种情况必须**重新抛出**, 让命令
    以 rc=1 结束 —— 绝不能因为"诊断列表为空"就报 'Project is clean' 把失败
    伪装成成功 (AGENTS 纪律 2: 无 silent fallback)。
    """
    tmpdir = tempfile.mkdtemp()
    fl = Path(tmpdir) / "empty.f"
    fl.write_text(f"{Path(tmpdir) / 'does_not_exist.sv'}\n")

    r = _run("diagnose", "report", "--filelist", fl, "--log-level", "ERROR")

    assert r.returncode != 0, f"应非零退出, 实际 rc=0\nstdout={r.stdout}"
    assert "Project is clean" not in (r.stdout + r.stderr), "不得把'输入无效'报成 clean"
    combined = r.stdout + r.stderr
    assert "缺失/不可解析" in combined or "没有解析到任何源文件" in combined, f"应说明根因, 实际: {combined[:400]}"
    print("✅ fix report: 无诊断可拿 → 非零退出 + 根因可见")


def test_fix_report_counts_auto_vs_manual():
    """fix report 应区分 auto-fixable (MissingTimeScale) vs manual (其他)"""
    tmpdir, fl = _setup_three_sv()
    r = _run("diagnose", "report", "--filelist", fl, "--log-level", "ERROR")
    assert r.returncode == 0
    # Summary section
    assert "Auto-fixable" in (r.stdout + r.stderr)
    assert "Manual fix needed" in (r.stdout + r.stderr)
    print("✅ fix report: 区分 auto-fixable vs manual")


def test_fix_report_suggests_next_step():
    """fix report 应给出修复指引 (针对实际产生的错误类别)

    pyslang 11.0+ 不再报告 MissingTimeScale, 因此看不到 'fix timescale' 建议.
    本测试改为验证: 对于 UnknownModule/UndeclaredIdentifier 这类 filelist 完整性错误,
    报告给出了 '检查 filelist' 方向的 fix_command 指引.
    """
    tmpdir, fl = _setup_three_sv()
    r = _run("diagnose", "report", "--filelist", fl, "--log-level", "ERROR")
    assert r.returncode == 0
    # filelist 完整性问题的 fix_command 应出现在报告中
    assert "filelist" in (r.stdout + r.stderr).lower()
    # 错误信息中有 Fix: 指引
    assert "Fix:" in (r.stdout + r.stderr)
    print("✅ fix report: 给出了针对实际错误的修复指引")


def test_fix_report_help_documented():
    """fix report --help 文档化"""
    r = _run("diagnose", "report", "--help")
    assert r.returncode == 0
    assert "--filelist" in (r.stdout + r.stderr)
    assert "--json" in (r.stdout + r.stderr)
    print("✅ fix report --help: 文档化")


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

if __name__ == "__main__":
    tests = [
        test_fix_recommendations_cover_common_codes,
        test_fix_report_lists_categories,
        test_fix_report_json_structure,
        test_fix_report_clean_project,
        test_fix_report_counts_auto_vs_manual,
        test_fix_report_suggests_next_step,
        test_fix_report_help_documented,
    ]
    for t in tests:
        try:
            t()
        except Exception as e:
            print(f"❌ {t.__name__}: {e}")
            sys.exit(1)
    print(f"\n🎉 All {len(tests)} fix report tests passed!")
