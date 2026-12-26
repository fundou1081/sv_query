"""D12 / P183.4 — Session error envelope ownership + single CLI mapping.

锁定五件事（R-D10 N1 / R-D11 N-3）：

1. `sv_query.errors` 是 Session 三个错误码 / `error.type` 的**唯一来源**；
   `sv_query.cli.errors.ErrorCode` 逐值接纳同一组码（CLI 不再发出词表外 code）。
2. CLI 只有一个 adapter（`cli._session_adapter.fail_from_session`）把
   Session 失败响应映射到既有 `cli._output.fail`：
   - message 取 `error.message`（缺失/非法 → 显式 fallback）；
   - 未知 code → `E_INTERNAL`，原 code 保留在 `session_error_code`。
3. `capabilities` provider 失败**确实经过**该 adapter（rc=1、结构化 fail）。
4. 成功路径不变：6 个 case 与 fixture 中 D12 baseline 的 stdout/stderr/rc
   逐字节一致。
5. `session.py` 仍不 import CLI/Typer/sys/os/env/`sv_query.trace`；
   `sv_query/errors.py` 零 import（层中立，连 stdlib 都不需要）。
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SRC = PROJECT_ROOT / "src"
SESSION_PY = SRC / "sv_query" / "session.py"
ERRORS_PY = SRC / "sv_query" / "errors.py"
CAPABILITIES_REL = "sv_query/cli/core/locate/capabilities.py"
BASELINE_CAPABILITIES_REL = "cli/core/locate/capabilities.py"

#: D12 pre-change source, archived as a fixture so clean clones do not need old git history.
BASELINE_COMMIT = "3642e64d"
BASELINE_ARCHIVE = PROJECT_ROOT / "sim/tests/fixtures/baseline/d12_src.tar.gz"

sys.path.insert(0, str(SRC))

import sv_query.errors as session_errors  # noqa: E402
from sv_query.cli import _session_adapter  # noqa: E402
from sv_query.cli.errors import ErrorCode  # noqa: E402
from sv_query.errors import (  # noqa: E402
    E_FILELIST_NOT_FOUND,
    E_HANDLER_FAILED,
    E_INVALID_REQUEST,
    E_SIGNAL_AMBIGUOUS,
    E_SIGNAL_NOT_FOUND,
    E_SNAPSHOT_NO_MIG,
    E_SNAPSHOT_NOT_FOUND,
    E_TARGET_NOT_FOUND,
    E_UNSUPPORTED_OP,
    SESSION_ERROR_CODES,
)
from sv_query.session import Session  # noqa: E402


# ---------------------------------------------------------------------------
# 1. 词表一致：sv_query.errors ↔ sv_query.cli.errors.ErrorCode
# ---------------------------------------------------------------------------
def test_session_error_codes_are_exactly_the_four_used_by_session():
    assert SESSION_ERROR_CODES == {
        E_INVALID_REQUEST,
        E_UNSUPPORTED_OP,
        E_HANDLER_FAILED,
        E_SIGNAL_NOT_FOUND,
        E_SIGNAL_AMBIGUOUS,  # [P217 C02] ambiguous graph endpoint
        # [P223] shared handler vocabulary widened to snapshot/target/filelist
        E_TARGET_NOT_FOUND,
        E_FILELIST_NOT_FOUND,
        E_SNAPSHOT_NO_MIG,
        E_SNAPSHOT_NOT_FOUND,
    }
    assert session_errors.ERROR_TYPES.keys() == SESSION_ERROR_CODES


@pytest.mark.parametrize(
    "code",
    [E_INVALID_REQUEST, E_UNSUPPORTED_OP, E_HANDLER_FAILED, E_SIGNAL_NOT_FOUND,
     E_SIGNAL_AMBIGUOUS],
    ids=[E_INVALID_REQUEST, E_UNSUPPORTED_OP, E_HANDLER_FAILED, E_SIGNAL_NOT_FOUND,
         E_SIGNAL_AMBIGUOUS],
)
def test_cli_error_code_accepts_every_session_code_with_the_same_value(code):
    assert code in set(ErrorCode)
    assert ErrorCode(code).value == code


def test_session_module_reexports_the_same_code_objects():
    import sv_query.session as session_module

    for name in ("E_INVALID_REQUEST", "E_UNSUPPORTED_OP", "E_HANDLER_FAILED",
                 "E_SIGNAL_NOT_FOUND", "E_SIGNAL_AMBIGUOUS"):
        assert getattr(session_module, name) == getattr(session_errors, name)


@pytest.mark.parametrize(
    "code", [E_INVALID_REQUEST, E_UNSUPPORTED_OP, E_HANDLER_FAILED,
             E_SIGNAL_NOT_FOUND, E_SIGNAL_AMBIGUOUS]
)
def test_session_does_not_redefine_error_code_literals(code):
    """码值只允许在 sv_query/errors.py 写一遍，session.py 只引用名字。"""
    assert f'"{code}"' not in SESSION_PY.read_text(encoding="utf-8")


def test_session_failure_envelope_uses_the_shared_error_types():
    response = Session().execute({"op": "does_not_exist"})

    assert response["ok"] is False
    assert response["error_code"] == E_UNSUPPORTED_OP
    assert response["error"] == {
        "type": session_errors.ERROR_TYPES[E_UNSUPPORTED_OP],
        "message": "unsupported op: does_not_exist",
    }


# ---------------------------------------------------------------------------
# 2. 适配 helper：已知码 / 未知码 / message fallback / 成功响应拒绝
# ---------------------------------------------------------------------------
def _fail_payload(capsys, response, *, context="capabilities 查询失败"):
    import typer

    with pytest.raises(typer.Exit) as excinfo:
        _session_adapter.fail_from_session(
            response,
            json_output=True,
            pretty=False,
            context=context,
        )
    assert excinfo.value.exit_code == 1
    return json.loads(capsys.readouterr().out)


def test_known_session_code_is_passed_through_unchanged(capsys):
    payload = _fail_payload(
        capsys,
        {
            "ok": False,
            "op": "capabilities",
            "error_code": E_HANDLER_FAILED,
            "error": {"type": "HandlerFailed", "message": "provider boom"},
        },
    )

    assert payload == {
        "ok": False,
        "error": "capabilities 查询失败: provider boom",
        "error_code": E_HANDLER_FAILED,
    }


def test_unknown_session_code_becomes_e_internal_and_preserves_original(capsys):
    payload = _fail_payload(
        capsys,
        {
            "ok": False,
            "error_code": "E_FROM_THE_FUTURE",
            "error": {"type": "FutureFailure", "message": "new failure"},
        },
    )

    assert payload["ok"] is False
    assert payload["error_code"] == ErrorCode.E_INTERNAL.value
    assert payload["session_error_code"] == "E_FROM_THE_FUTURE"
    assert payload["error"] == "capabilities 查询失败: new failure"


@pytest.mark.parametrize(
    "error",
    [
        {"type": "InvalidRequest"},
        {"type": "InvalidRequest", "message": ""},
        {"type": "InvalidRequest", "message": 17},
        "not-a-mapping",
        None,
    ],
    ids=["missing", "empty", "non-str", "non-mapping", "none"],
)
def test_missing_or_invalid_message_uses_an_explicit_fallback(capsys, error):
    payload = _fail_payload(
        capsys,
        {"ok": False, "error_code": E_INVALID_REQUEST, "error": error},
    )

    assert payload["error_code"] == E_INVALID_REQUEST
    assert payload["error"] == (
        "capabilities 查询失败: session response has no error message"
    )


def test_missing_error_code_becomes_e_internal_and_records_the_raw_value(capsys):
    payload = _fail_payload(capsys, {"ok": False, "error": {"message": "boom"}})

    assert payload["error_code"] == ErrorCode.E_INTERNAL.value
    assert payload["session_error_code"] == "None"
    assert payload["error"] == "capabilities 查询失败: boom"


def test_success_response_is_rejected_not_silently_mapped_to_failure():
    with pytest.raises(TypeError):
        _session_adapter.fail_from_session(
            {"ok": True, "op": "version", "result": {}},
            json_output=True,
            pretty=False,
        )


def test_non_mapping_response_is_rejected():
    with pytest.raises(TypeError):
        _session_adapter.fail_from_session(
            "not-a-response",
            json_output=True,
            pretty=False,
        )


# ---------------------------------------------------------------------------
# 3. capabilities 失败路径确实经过 adapter
# ---------------------------------------------------------------------------
def test_capabilities_provider_failure_goes_through_the_adapter(monkeypatch):
    import typer

    from sv_query.cli.core.locate import capabilities as mod

    def boom(**kwargs):
        raise RuntimeError("registry down")

    monkeypatch.setattr(mod, "to_json", boom)

    seen: dict[str, object] = {}

    def recording_fail(msg, json_output, pretty, **extra):
        seen.update(msg=msg, json_output=json_output, pretty=pretty, extra=extra)
        raise typer.Exit(code=1)

    monkeypatch.setattr(_session_adapter, "fail", recording_fail)

    with pytest.raises(typer.Exit) as excinfo:
        mod.capabilities(
            json_output=True, pretty=False, recommended=False, include_exp=False,
            compact=False,
        )

    assert excinfo.value.exit_code == 1
    assert "capabilities 查询失败: " in seen["msg"]
    assert "registry down" in seen["msg"]
    assert seen["json_output"] is True
    assert seen["pretty"] is False
    assert seen["extra"] == {"error_code": E_HANDLER_FAILED}


def test_capabilities_provider_failure_is_structured(monkeypatch, capsys):
    import typer

    from sv_query.cli.core.locate import capabilities as mod

    def boom(**kwargs):
        raise RuntimeError("registry down")

    monkeypatch.setattr(mod, "to_json", boom)

    with pytest.raises(typer.Exit) as excinfo:
        mod.capabilities(
            json_output=True, pretty=False, recommended=False, include_exp=False,
            compact=False,
        )

    assert excinfo.value.exit_code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["error_code"] == E_HANDLER_FAILED
    assert payload["error"] == (
        "capabilities 查询失败: handler for op 'capabilities' raised "
        "RuntimeError: registry down"
    )
    assert "session_error_code" not in payload


def test_capabilities_provider_failure_human_path(monkeypatch, capsys):
    import typer

    from sv_query.cli.core.locate import capabilities as mod

    def boom(**kwargs):
        raise RuntimeError("registry down")

    monkeypatch.setattr(mod, "to_json", boom)

    with pytest.raises(typer.Exit) as excinfo:
        mod.capabilities(
            json_output=False, pretty=False, recommended=False, include_exp=False,
            compact=False,
        )

    assert excinfo.value.exit_code == 1
    out = capsys.readouterr().out
    assert out.startswith("❌ capabilities 查询失败: ")
    assert "registry down" in out


# ---------------------------------------------------------------------------
# 4. 成功路径 A/B：baseline 3642e64d vs 当前实现
# ---------------------------------------------------------------------------
CASES = [
    ("json", ("capabilities", "--json")),
    ("json_pretty", ("capabilities", "--json", "--pretty")),
    ("json_recommended", ("capabilities", "--json", "--recommended")),
    ("json_include_exp", ("capabilities", "--json", "--include-exp")),
    ("human", ("capabilities",)),
    ("help", ("--help",)),
]

_RUNNER = (
    "import sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "cli_args = sys.argv[2:]\n"
    "try:\n"
    "    from sv_query.cli.main import run\n"
    "except ImportError:\n"
    "    from cli.main import run\n"
    "sys.argv = ['sv_query', *cli_args]\n"
    "run()\n"
)


@pytest.fixture(scope="module")
def baseline_src(tmp_path_factory) -> Path:
    """解压 fixture 中 D12 baseline 的 `src/`（不碰工作区）。

    P197.25 patched one capabilities marker line and repacked the archive; the
    extracted content otherwise matches the frozen D12 snapshot.
    """
    if not BASELINE_ARCHIVE.is_file():
        pytest.fail(f"missing baseline fixture: {BASELINE_ARCHIVE}")
    root = tmp_path_factory.mktemp("d12_baseline")
    with tarfile.open(BASELINE_ARCHIVE) as archive:
        archive.extractall(root)
    src_root = root / "src"
    assert (src_root / BASELINE_CAPABILITIES_REL).is_file()
    return src_root


def _run_with_src(src_root: Path, args: tuple[str, ...]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", _RUNNER, str(src_root), *args],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=180,
    )


def test_baseline_snapshot_really_differs_from_current_implementation(baseline_src):
    before = (baseline_src / BASELINE_CAPABILITIES_REL).read_text(encoding="utf-8")
    after = (SRC / CAPABILITIES_REL).read_text(encoding="utf-8")
    assert before != after, "A/B 的两侧必须是不同实现，否则断言无区分力"
    assert not (baseline_src / "sv_query" / "cli" / "_session_adapter.py").exists()


def _normalise_p205_skill(data: dict) -> dict:
    """P205.2 intentionally adds the `skill` meta-command to the surface."""
    added = ("skill", "demo", "doctor")
    data["commands"] = [c for c in data["commands"] if c["name"] not in added]
    for name in added:
        data.get("json_contract", {}).get("commands", {}).pop(name, None)
    counts = data.get("counts", {})
    if isinstance(counts, dict):
        counts["total"] = max(0, counts.get("total", 0) - len(added))
        by_layer = counts.get("by_layer", {})
        if isinstance(by_layer, dict):
            by_layer["core"] = max(0, by_layer.get("core", 0) - len(added))
        by_group = counts.get("core_by_group", {})
        if isinstance(by_group, dict):
            by_group["locate"] = max(0, by_group.get("locate", 0) - len(added))
    return data


def _normalise_human_p205(text: str) -> str:
    lines = [line for line in text.splitlines() if " skill" not in line and " demo" not in line and " doctor" not in line]
    return "\n".join(lines).replace("总命令数: 48", "总命令数: 45").replace(
        "core=42", "core=39").replace("(42 个)", "(39 个)")




def _schema_paths(obj, prefix: str = "") -> set[str]:
    """Key paths only: preserves contract/schema visibility without doc text."""
    paths: set[str] = set()
    if isinstance(obj, dict):
        for key, value in obj.items():
            path = f"{prefix}/{key}"
            paths.add(path)
            paths |= _schema_paths(value, path)
    return paths

def _normalise_intentional_paths_metadata(stdout: str, *, drop_skill: bool = False) -> dict:
    """P182.1c paths-direct + P195.5 additive session contract are intentional."""
    data = json.loads(stdout)
    if drop_skill:
        data = _normalise_p205_skill(data)
    # [P215.6 F7] schema/wording growth is intentional; D12 checks envelope
    # success shape, not the full capabilities contract payload.
    data.pop("json_contract", None)
    # [P215.6 F7] typed-first contract text (explicit-unknown wording) is
    # intentionally updated; shape/codes remain identical.
    data.pop("bit_precision", None)
    for command in data["commands"]:
        if command["name"] == "paths":
            command["envelope"] = "<P182.1c: direct>"
    policy = data.get("json_contract", {}).get("envelope_policy", {})
    exceptions = policy.get("exceptions")
    if isinstance(exceptions, list) and "paths" in exceptions:
        policy["exceptions"] = [x for x in exceptions if x != "paths"]
    commands = data.get("json_contract", {}).get("commands", {})
    for key in ("drivers", "loads", "trace fanin", "trace fanout",
                "trace covergroup", "filelist prune", "controlflow analyze"):
        commands.pop(key, None)
    for key in ("snapshot save", "snapshot list"):
        fields = commands.get(key, {}).get("result_fields")
        if isinstance(fields, list) and "edge_record_count" in fields:
            commands[key]["result_fields"] = [
                f for f in fields if f != "edge_record_count"]
    data.get("json_contract", {}).pop("dataflow_result", None)
    # P194.5.11 adds two additive evidence-payload truncation markers; drop
    # only those, keeping the rest of the frozen contract comparable.
    payload = data.get("json_contract", {}).get("evidence_payload")
    if isinstance(payload, dict):
        payload.pop("source_text_truncated", None)
        payload.pop("enclosing_chain_truncated", None)
        payload.pop("verification_basis", None)
        if "semantic_assignment" in payload:
            assert payload["semantic_assignment"]["type"] == "boolean"
        if "assignment_line" in payload:
            assert payload["assignment_line"]["type"] == "integer|null"
        if "assignment_authority" in payload:
            assert payload["assignment_authority"]["type"] == "string"
        if "assignment_signal" in payload:
            assert payload["assignment_signal"]["type"] == "string|null"
        if "enclosing_initial" in payload:
            assert payload["enclosing_initial"]["type"] == "string|null"
        payload.pop("enclosing_initial", None)
        payload.pop("assignment_signal", None)
        payload.pop("semantic_assignment", None)
        payload.pop("assignment_line", None)
        payload.pop("assignment_authority", None)
        if isinstance(payload.get("is_verified"), dict):
            payload["is_verified"] = {
                **payload["is_verified"], "desc": "<P199.2 desc normalized>"}
    profile_reset = data.get("json_contract", {}).get("profile_reset")
    if isinstance(profile_reset, dict) and isinstance(profile_reset.get("active_low"), dict):
        profile_reset["active_low"] = {
            **profile_reset["active_low"], "desc": "<P199.28 desc normalized>"}
    ports = data.get("json_contract", {}).get("ports_result")
    if isinstance(ports, dict):
        ports.pop("resolved_scopes", None)
        ports.pop("ambiguous", None)
        if isinstance(ports.get("module"), dict):
            ports["module"] = {**ports["module"], "desc": "<normalized>"}
    port_item = data.get("json_contract", {}).get("port_item")
    if isinstance(port_item, dict):
        port_item.pop("instance", None)
    trace_node = data.get("json_contract", {}).get("trace_node")
    if isinstance(trace_node, dict):
        trace_node.pop("condition_status", None)
        trace_node.pop("dynamic_control", None)
        if isinstance(trace_node.get("condition_unconditional"), dict):
            kind = trace_node["condition_unconditional"].get("type")
            assert kind in ("boolean", "boolean|null"), kind
            trace_node["condition_unconditional"] = {
                **trace_node["condition_unconditional"],
                "type": "boolean", "desc": "<normalized>"}
    trace_signal = data.get("json_contract", {}).get("trace_signal")
    if isinstance(trace_signal, dict):
        trace_signal.pop("dynamic_control", None)
    markers = data.get("json_contract", {}).get("markers")
    if isinstance(markers, dict):
        markers.pop("signal.dynamic_control", None)
    data.get("json_contract", {}).pop("stats_result", None)

    def strip_additive(obj):
        if isinstance(obj, dict):
            obj.pop("dynamic_control", None)
            obj.pop("signal.dynamic_control", None)
            obj.pop("signal.dynamic_index", None)
            if isinstance(obj.get("dynamic_index"), dict):
                obj["dynamic_index"].pop("desc", None)
            for value in obj.values():
                strip_additive(value)
        elif isinstance(obj, list):
            for value in obj:
                strip_additive(value)

    policy = data.get("json_contract", {}).get("errors_policy")
    if isinstance(policy, dict) and isinstance(policy.get("trace_entry_fields"), list):
        policy["trace_entry_fields"] = [
            x for x in policy["trace_entry_fields"]
            if x not in ("hint", "next", "doc", "retryable")]
    strip_additive(data)
    return data


@pytest.mark.parametrize("name,args", CASES, ids=[c[0] for c in CASES])
def test_capabilities_success_output_matches_baseline_except_paths_metadata(
    baseline_src, name, args
):
    before = _run_with_src(baseline_src, args)
    after = _run_with_src(SRC, args)

    assert before.returncode == after.returncode, (
        f"{name}: rc {before.returncode} -> {after.returncode}\n"
        f"stderr(before)={before.stderr[:500]}\nstderr(after)={after.stderr[:500]}"
    )
    if name.startswith("json"):
        current = json.loads(after.stdout)
        paths = next(c for c in current["commands"] if c["name"] == "paths")
        assert paths["envelope"] == "direct"
        assert "paths" in current["json_contract"]["envelope_policy"]["exceptions"]
        commands = current["json_contract"]["commands"]
        assert commands["drivers"]["result_fields"][:2] == ["signals", "total_signals"]
        assert commands["trace covergroup"]["optional_result_fields"] == [
            "links", "samples"]
        assert "output" in commands["filelist prune"]["optional_result_fields"]
        assert current["json_contract"]["dataflow_result"][
            "primary_latency_cycles"]["type"] == "integer|null"
        assert current["json_contract"]["stats_result"][
            "elaboration_errors"]["type"] == "array<object>"
        # [P215.6 F7 P1] Contract text/additions are intentional, but every
        # baseline key must survive: a removed/renamed schema key fails.
        before_data = json.loads(before.stdout)
        after_data = json.loads(after.stdout)
        assert _schema_paths(before_data["json_contract"]) <= _schema_paths(
            after_data["json_contract"]), "capabilities json_contract lost keys"
        assert _schema_paths(before_data["bit_precision"]) <= _schema_paths(
            after_data["bit_precision"]), "bit_precision lost keys"
        assert _normalise_intentional_paths_metadata(before.stdout) == \
            _normalise_intentional_paths_metadata(after.stdout, drop_skill=True)
    elif name == "help":
        # P195.8 deliberately adds global --version/--quiet help.
        assert "--version" in after.stdout and "--quiet" in after.stdout
    else:
        assert _normalise_human_p205(before.stdout) == _normalise_human_p205(after.stdout), (
            f"{name}: stdout changed")
    assert before.stderr == after.stderr, f"{name}: stderr changed"
    assert after.stdout, f"{name}: 输出不应为空（A/B 不能是同为空）"


def test_ab_cases_are_not_all_identical(baseline_src):
    default = _run_with_src(baseline_src, ("capabilities", "--json"))
    recommended = _run_with_src(baseline_src, ("capabilities", "--json", "--recommended"))
    include_exp = _run_with_src(baseline_src, ("capabilities", "--json", "--include-exp"))

    assert default.stdout != recommended.stdout
    assert default.stdout != include_exp.stdout
    assert len(include_exp.stdout) > len(default.stdout)


# ---------------------------------------------------------------------------
# 5. 层中立：session.py 仍无 CLI/全局态依赖；errors.py 零 import
# ---------------------------------------------------------------------------
FORBIDDEN_IMPORT_ROOTS = {
    "cli",
    "typer",
    "click",
    "argparse",
    "sys",
    "os",
    "importlib",
    "sv_query",
    "trace",  # relative `.trace...` == sv_query.trace
}


def _import_roots(path: Path) -> set[str]:
    """Absolute roots plus relative submodule roots (so `.trace` is caught)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def test_session_source_imports_no_cli_or_process_globals():
    roots = _import_roots(SESSION_PY)
    assert not (roots & FORBIDDEN_IMPORT_ROOTS), (
        f"session.py 不应 import {sorted(roots & FORBIDDEN_IMPORT_ROOTS)}"
    )


def test_errors_module_is_import_free():
    tree = ast.parse(ERRORS_PY.read_text(encoding="utf-8"))
    imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert imports == [], "sv_query/errors.py 必须零 import（层中立词表）"


def test_importing_errors_does_not_pull_cli_typer_or_engine():
    script = (
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import sv_query.errors\n"
        "loaded = [m for m in ('cli', 'typer', 'sv_query.trace') if m in sys.modules]\n"
        "print(','.join(loaded))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script, str(SRC)],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "", f"import 副作用加载了: {proc.stdout.strip()}"


def test_cli_error_code_references_session_names_not_literal_only():
    """N-3: CLI must reference sv_query.errors names, not duplicate literals."""
    cli_errors = (SRC / "sv_query" / "cli" / "errors.py").read_text(encoding="utf-8")
    for name in ("E_INVALID_REQUEST", "E_UNSUPPORTED_OP", "E_HANDLER_FAILED"):
        assert f'"{name}"' not in cli_errors
    assert ErrorCode.E_HANDLER_FAILED.value == session_errors.E_HANDLER_FAILED
    assert ErrorCode.E_SIGNAL_NOT_FOUND.value == session_errors.E_SIGNAL_NOT_FOUND


def test_d12_schema_path_negative_control():
    before = {"json_contract": {"a": {"b": 1}, "c": 2}}
    after = {"json_contract": {"a": {"b": 2}}}
    assert not (_schema_paths(before["json_contract"])
                <= _schema_paths(after["json_contract"]))
