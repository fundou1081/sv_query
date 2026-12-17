"""[iter_323 / PLAN P27] capabilities.json_contract 与真实 JSON 一致。

契约是 agent 的字段真相源：字段类型/含义必须与 fanin/fanout 实际输出一致；
新增字段必须登记，否则测试失败（防止静默漂移）。
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]

FIXTURE = """
module top(input sel, input [7:0] a,b, output reg [7:0] y, output [7:0] z);
  always_comb if (sel) y = a; else y = b;
  assign z = y;
endmodule
"""


def _run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["sv_query", *args], capture_output=True, text=True,
                          timeout=60, cwd=str(PROJECT_ROOT))


def _contract() -> dict:
    d = json.loads(_run(["capabilities", "--json"]).stdout)
    return d, d["json_contract"]


def test_top_level_contract_shape():
    data, c = _contract()
    assert c["schema_version"] == data["schema_version"] == "1"
    assert set(c["top_level"]) >= {"ok", "command", "params", "result", "errors"}
    assert c["precision_values"] == ["bit", "bus", "unknown"]
    assert "policy" in c and "notes" in c


def test_contract_fields_have_type_and_desc():
    _, c = _contract()
    skip = {"commands", "bit_normalization", "paths_modes", "session", "claim_schema"}
    for section, fields in c.items():
        if section in skip or section in ("schema_version", "policy", "scope",
                                          "precision_values", "notes"):
            continue
        if not isinstance(fields, dict):
            continue
        for name, spec in fields.items():
            if not isinstance(spec, dict):
                continue
            assert "type" in spec, f"{section}.{name} missing type"
            assert "desc" in spec, f"{section}.{name} missing desc"
    item = c["trace_node"]["condition_paths"]["item"]
    assert item == {"condition": "string", "path": "array<string>",
                    "simplified": "string", "analysis": "object"}
    assert "null" in c["trace_signal"]["cycles_detected"]["type"]


def test_fanin_output_matches_contract(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text(FIXTURE)
    data = json.loads(_run(["trace", "fanin", "top.y", "--file", str(p),
                            "--json", "--no-cache"]).stdout)
    _, c = _contract()
    cmd = c["commands"]["trace fanin"]
    required_signal = ((set(c["trace_signal"]) | set(cmd["signal_fields"])
                        | {cmd["node_array"]}) - {"query_unknown"})
    allowed_signal = (required_signal | {"query_unknown"}
                      | set(cmd.get("optional_signal_fields", ())))
    assert set(data) == set(c["top_level"])
    sig = data["result"]["signals"][0]
    assert required_signal <= set(sig) <= allowed_signal
    assert set(sig[cmd["node_array"]][0]) == set(c["trace_node"])


def test_fanout_output_matches_contract(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text(FIXTURE)
    data = json.loads(_run(["trace", "fanout", "top.a", "--file", str(p),
                            "--json", "--no-cache"]).stdout)
    _, c = _contract()
    cmd = c["commands"]["trace fanout"]
    required_signal = ((set(c["trace_signal"]) | set(cmd["signal_fields"])
                        | {cmd["node_array"]}) - {"query_unknown"})
    allowed_signal = (required_signal | {"query_unknown"}
                      | set(cmd.get("optional_signal_fields", ())))
    sig = data["result"]["signals"][0]
    assert required_signal <= set(sig) <= allowed_signal
    assert set(sig[cmd["node_array"]][0]) == set(c["trace_node"])


PATH_SRC = """
module top(input [7:0] a, output [7:0] y);
  assign y[7:4] = a[7:4];
endmodule
"""

IMPACT_SRC = """
module top(input [7:0] a, output [7:0] y);
  assign y = a;
endmodule
"""


def test_capabilities_groups_and_contracts_cover_core_commands():
    data = json.loads(_run(["capabilities", "--json"]).stdout)
    groups = set(data["core_groups"])
    core = [c for c in data["commands"] if c.get("layer") == "core"]
    self_used = {c["group"] for c in core}
    assert "diagnose" not in groups
    assert self_used == groups, (self_used, groups)
    missing = {c["name"] for c in core} - set(data["json_contract"]["commands"])
    assert not missing, f"core commands without json_contract: {sorted(missing)}"


def test_paths_contract_matches(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text(PATH_SRC)
    _, c = _contract()
    cmd = c["commands"]["paths"]
    base = set(cmd["base_fields"])
    one = json.loads(_run(["paths", "top.a", "top.y", "--bits", "7:4,7:4",
                           "--directed", "--file", str(p), "--json"]).stdout)
    assert set(one) == base | set(cmd["modes"]["one"])
    assert set(one["bits"]) == set(c["bit_normalization"])
    assert set(c["bit_endpoint"]) - {"query_unknown"} <= set(one["bits"]["src"]) <= set(c["bit_endpoint"])
    allp = json.loads(_run(["paths", "top.a", "top.y", "--bits", "7:4,7:4",
                            "--all", "--directed", "--file", str(p), "--json"]).stdout)
    assert set(allp) == base | set(cmd["modes"]["all"])


def test_dataflow_contract_matches(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text(PATH_SRC)
    _, c = _contract()
    data = json.loads(_run(["dataflow", "analyze", "top.a", "top.y",
                            "--bits", "7:4,7:4", "--file", str(p), "--json"]).stdout)
    cmd = c["commands"]["dataflow analyze"]
    r = data["result"]
    assert set(r) == set(cmd["result_fields"])
    path = r["paths"][0]
    assert set(path) == set(c["dataflow_path"])
    seg = path["segments"][0]
    required = set(c["dataflow_segment"]) - {"evidence"}
    assert required <= set(seg) <= set(c["dataflow_segment"])


def test_impact_contract_matches(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text(IMPACT_SRC)
    _, c = _contract()
    data = json.loads(_run(["trace", "impact", "top.a", "--file", str(p),
                            "--json", "--no-cache"]).stdout)
    cmd = c["commands"]["trace impact"]
    r = data["result"]
    assert set(r) == set(cmd["result_fields"])
    sig = r["signals"][0]
    assert set(c["impact_signal"]) - {"query_unknown"} <= set(sig) <= set(c["impact_signal"])
    assert set(sig["paths"][0]) == set(c["impact_path"])


def test_graph_nodes_contract_matches(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text(IMPACT_SRC)
    _, c = _contract()
    cmd = c["commands"]["graph nodes"]
    plain = json.loads(_run(["graph", "nodes", "--match", "top.y", "--file", str(p),
                             "--json"]).stdout)["result"]
    assert set(plain) == set(cmd["result_fields"])
    assert set(plain["nodes"][0]) == set(c["graph_node"])
    detail = json.loads(_run(["graph", "nodes", "--match", "top.y", "--detail",
                              "--file", str(p), "--json"]).stdout)["result"]
    expected = set(c["graph_node"]) | set(c["graph_node_detail"])
    assert set(detail["nodes"][0]) == expected


def test_error_entry_schema():
    _, c = _contract()
    assert set(c["error_entry"]) == {"signal", "index", "error", "error_code"}
    assert "error_entry" in c["top_level"]["errors"]["type"]


FIFO = str(PROJECT_ROOT / "sim" / "tests" / "integration" / "dataflow_fixtures" / "sync_fifo.sv")


def test_graph_edges_contract():
    _, c = _contract()
    data = json.loads(_run(["graph", "edges", "-f", FIFO, "--json"]).stdout)
    cmd = c["commands"]["graph edges"]
    assert set(data) == set(c["top_level"])
    assert set(data["result"]) == set(cmd["result_fields"])
    assert set(data["result"]["edges"][0]) == set(c["graph_edge"])


def test_search_contract():
    _, c = _contract()
    data = json.loads(_run(["search", "rd_en", "-f", FIFO, "--json"]).stdout)
    assert set(data) == set(c["search_result"])
    assert set(data["files"][0]) == set(c["search_file"])
    assert set(data["files"][0]["lines"][0]) == set(c["search_line"])


def test_stats_contract():
    _, c = _contract()
    data = json.loads(_run(["stats", "-f", FIFO, "--json"]).stdout)
    assert set(data) == set(c["top_level"])
    assert set(data["result"]) == set(c["commands"]["stats"]["result_fields"])


def test_evidence_contract():
    _, c = _contract()
    data = json.loads(_run(["trace", "evidence", "sync_fifo.reg_stage1",
                            "-f", FIFO, "--json"]).stdout)
    cmd = c["commands"]["trace evidence"]
    assert set(data) == set(c["top_level"]) | set(cmd["optional_top_level"])
    assert set(data["result"]) == set(cmd["result_fields"])
    sig = data["result"]["signals"][0]
    assert set(c["evidence_signal"]) - {"query_unknown"} <= set(sig) <= set(c["evidence_signal"])
    assert set(sig["evidence"]) == set(c["evidence_payload"])
    assert set(data["evidence"]) == set(c["evidence_payload"])


def test_controlflow_analyze_contract():
    _, c = _contract()
    data = json.loads(_run(["controlflow", "analyze", "sync_fifo.reg_stage1",
                            "-f", FIFO, "--json"]).stdout)
    cmd = c["commands"]["controlflow analyze"]
    r = data["result"]
    assert set(r) == set(cmd["result_fields"])
    drv = r["conditioned_drivers"][0]
    assert set(drv) == set(c["controlflow_driver"])
    cond = drv["conditions"][0]
    assert set(cond) == set(c["controlflow_condition"])
    assert set(cond["edge"]) == set(c["controlflow_edge"])


def test_controlflow_list_contract():
    _, c = _contract()
    data = json.loads(_run(["controlflow", "list-conditioned",
                            "-f", FIFO, "--json"]).stdout)
    cmd = c["commands"]["controlflow list-conditioned"]
    assert set(data) == set(c["top_level"]) | set(cmd["optional_top_level"])
    assert set(data["result"]) == set(cmd["result_fields"])


STRUCT = str(PROJECT_ROOT / "sim" / "tests" / "fixtures" / "json_contract" / "struct.sv")
CLASS_FIX = str(PROJECT_ROOT / "sim" / "tests" / "fixtures" / "golden_mini" /
                "golden_dataflow_35_class_oop.sv")


def test_instances_contract():
    _, c = _contract()
    data = json.loads(_run(["instances", "-f", STRUCT, "--json"]).stdout)
    assert set(data) == set(c["instances_result"])
    assert set(data["instances"][0]) == set(c["instance_item"])
    err = json.loads(_run(["instances", "top", "-f", STRUCT, "--json"]).stdout)
    assert set(err) <= set(c["direct_error"]) | {"error_code"}


def test_hierarchy_contract():
    _, c = _contract()
    data = json.loads(_run(["hierarchy", "-f", STRUCT, "--json"]).stdout)
    assert set(data) == set(c["hierarchy_result"])
    assert set(data["tree"][0]) == set(c["hierarchy_node"])


def test_ports_contract():
    _, c = _contract()
    data = json.loads(_run(["ports", "top.u", "-f", STRUCT, "--json"]).stdout)
    assert set(data) == set(c["ports_result"])
    assert c["ports_result"]["resolved_scopes"]["type"] == "array<string>"
    assert c["ports_result"]["ambiguous"]["type"] == "boolean"
    assert c["port_item"]["instance"]["type"] == "string"
    assert set(data["ports"][0]) == set(c["port_item"])


def test_params_contract():
    _, c = _contract()
    data = json.loads(_run(["params", "top.u", "-f", STRUCT, "--json"]).stdout)
    assert set(data) == set(c["params_result"])
    assert set(data["parameters"][0]) == set(c["param_item"])


def test_connections_contract():
    _, c = _contract()
    data = json.loads(_run(["connections", "top.u", "-f", STRUCT, "--json"]).stdout)
    assert set(data) == set(c["connections_result"])
    assert set(data["ports"][0]) == set(c["connection_port"])


def test_class_contract_modes():
    _, c = _contract()
    names = json.loads(_run(["class", "-f", CLASS_FIX, "--json"]).stdout)
    assert set(names) == {"ok", "count", "classes"}
    assert set(names) <= set(c["class_result"])

    detail = json.loads(_run(["class", "packet", "-f", CLASS_FIX, "--json"]).stdout)
    assert set(detail) == {"ok", "class", "member_count", "members",
                           "instance_count", "instances"}
    assert set(detail) <= set(c["class_result"])
    assert set(detail["members"][0]) == set(c["class_member"])
    assert set(detail["instances"][0]) == set(c["class_instance"])

    member = json.loads(_run(["class", "packet", "--member", "data",
                              "-f", CLASS_FIX, "--json"]).stdout)
    assert set(member) <= set(c["class_result"])
    assert member["member"] == "data"


def test_structure_error_shapes():
    _, c = _contract()
    bad_conn = json.loads(_run(["connections", "top.u.a", "-f", STRUCT,
                                "--json"]).stdout)
    assert set(bad_conn) <= set(c["direct_error"])
    assert bad_conn["ok"] is False


STRUCT_FIX = str(PROJECT_ROOT / "sim" / "tests" / "fixtures" / "json_contract" / "struct.sv")


def test_verify_consistency_contract():
    _, c = _contract()
    data = json.loads(_run(["verify", "consistency", "--file", STRUCT_FIX,
                            "--checks", "connection", "--json"]).stdout)
    cmd = c["commands"]["verify consistency"]
    assert set(data) == set(c["top_level"])
    assert set(data["result"]) == set(cmd["result_fields"])
    assert set(data["result"]["checks"][0]) <= set(c["verify_check"])


def test_verify_claim_contract():
    _, c = _contract()
    claim = {"type": "connection", "instance": "top.u", "port": "a",
             "internal": "top.u.a"}
    data = json.loads(_run(["verify", "claim", "--file", STRUCT_FIX,
                            "--claim", json.dumps(claim), "--json"]).stdout)
    cmd = c["commands"]["verify claim"]
    assert set(data) == set(c["top_level"])
    assert set(data["result"]) == set(cmd["result_fields"])
    assert data["result"]["status"] == "verified"


def test_profile_contract():
    _, c = _contract()
    data = json.loads(_run(["trace", "profile", "sync_fifo.data_out",
                            "-f", FIFO, "--json"]).stdout)
    cmd = c["commands"]["trace profile"]
    assert set(data) == set(c["top_level"])
    assert set(data["result"]) == set(cmd["result_fields"])
    sig = data["result"]["signals"][0]
    assert set(c["profile_signal"]) - {"query_unknown"} <= set(sig) <= set(c["profile_signal"])
    assert set(sig["type"]) == set(c["profile_type"])
    assert set(sig["bit"]) == set(c["profile_bit"])
    assert set(sig["source"]) == set(c["profile_source"])
    assert set(sig["role"]) == set(c["profile_role"])
    assert set(sig["sequential"]) == set(c["profile_sequential"])
    assert set(sig["clocks"][0]) == set(c["profile_clock"])
    assert set(sig["resets"][0]) == set(c["profile_reset"])


def test_fanin_evidence_contract(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text(FIXTURE)
    data = json.loads(_run(["trace", "fanin", "top.y", "--file", str(p),
                            "--evidence", "--json", "--no-cache"]).stdout)
    _, c = _contract()
    node = data["result"]["signals"][0]["drivers"][0]
    assert set(node) == set(c["trace_node"]) | {"evidence"}
    assert set(node["evidence"]) == set(c["edge_evidence"])


def test_paths_evidence_contract(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text(PATH_SRC)
    data = json.loads(_run(["paths", "top.a", "top.y", "--bits", "7:4,7:4",
                            "--directed", "--evidence", "--file", str(p),
                            "--json"]).stdout)
    _, c = _contract()
    assert set(data) == set(c["commands"]["paths"]["base_fields"]) | \
        set(c["commands"]["paths"]["modes"]["one"]) | {"edge_evidence"}
    assert set(data["edge_evidence"][0]) == set(c["edge_evidence"])


CLASS_REL = str(PROJECT_ROOT / "sim" / "tests" / "fixtures" / "json_contract" / "class_rel.sv")


def test_class_relations_contract():
    _, c = _contract()
    data = json.loads(_run(["class", "child", "--relations", "-f", CLASS_REL,
                            "--json"]).stdout)
    assert set(data) == {"ok", "class", "relations"}
    rel = data["relations"]
    assert set(rel) == set(c["class_relations"])
    assert set(rel["members"][0]) == set(c["class_member"])
    assert set(rel["methods"][0]) == set(c["class_method"])
    assert set(rel["methods"][0]["calls"][0]) == set(c["class_call"])
    assert set(rel["member_instances"][0]) == set(c["class_member_instances"])
    assert set(rel["constraints"][0]) == set(c["class_constraint"])


def test_trace_lookup_contract():
    _, c = _contract()
    data = json.loads(_run(["trace", "lookup", "--path", "sync_fifo.data_out",
                            "-f", FIFO, "--json"]).stdout)
    cmd = c["commands"]["trace lookup"]
    assert set(data) == set(c["top_level"])
    assert set(data["result"]) == set(cmd["result_fields"])
    assert set(data["result"]["paths"][0]) == set(c["lookup_path"])


TYPES_FIX = str(PROJECT_ROOT / "sim" / "tests" / "fixtures" / "json_contract" / "types.sv")


def test_profile_type_contract():
    _, c = _contract()
    data = json.loads(_run(["trace", "profile", "top.st", "-f", TYPES_FIX,
                            "--json"]).stdout)
    t = data["result"]["signals"][0]["type"]
    assert set(t) == set(c["profile_type"])
    assert set(t["enum_values"][0]) == set(c["enum_value"])


def test_trace_manifest_contract():
    _, c = _contract()
    data = json.loads(_run(["trace", "manifest", "--path", "sync_fifo.data_out",
                            "-f", FIFO, "--json"]).stdout)
    cmd = c["commands"]["trace manifest"]
    assert set(data) == set(c["top_level"])
    assert set(data["result"]) == set(cmd["result_fields"])
    e = data["result"]["entries"][0]
    assert set(e) == {"waveform_path", "index", "found", "lookup", "profile"}
    assert set(e["lookup"]) == set(c["lookup_path"])
    assert (set(c["profile_signal"]) - {"query_unknown"}
            <= set(e["profile"]) <= set(c["profile_signal"]))


def test_scope_contract():
    _, c = _contract()
    fixture = str(PROJECT_ROOT / "sim" / "tests" / "fixtures" / "json_contract" /
                  "struct.sv")
    cmd = c["commands"]["scope"]
    data = json.loads(_run(["scope", "top", "-f", fixture, "--json"]).stdout)
    assert set(data) == set(c["top_level"])
    assert set(data["result"]) == set(cmd["result_fields"])
    assert set(data["result"]["children"][0]) == set(c["scope_child"])
    data = json.loads(_run(["scope", "top.u", "-f", fixture, "--json"]).stdout)
    assert set(data["result"]["ports"][0]) == set(c["scope_port"])
    assert set(data["result"]["signals"][0]) == set(c["scope_signal"])
    assert set(data["result"]["parameters"][0]) == set(c["scope_param"])


def test_class_member_candidate_contract():
    _, c = _contract()
    data = json.loads(_run(["class", "packet", "--member", "data", "-f",
                            str(PROJECT_ROOT / "sim" / "tests" / "fixtures" /
                                "golden_mini" / "golden_dataflow_35_class_oop.sv"),
                            "--json"]).stdout)
    cand = data["candidates"][0]
    assert set(cand) == set(c["class_member_candidate"])


def test_condition_analysis_contract(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text(FIXTURE)
    data = json.loads(_run(["trace", "fanin", "top.y", "--file", str(p),
                            "--json", "--no-cache"]).stdout)
    _, c = _contract()
    node = data["result"]["signals"][0]["drivers"][0]
    assert {"condition_simplified", "conditions_simplified",
            "condition_analysis", "condition_analysis_incomplete"} <= set(node)
    assert set(node["condition_analysis"]) == set(c["condition_analysis"])
    assert set(node["condition_paths"][0]) >= {"condition", "path",
                                               "simplified", "analysis"}


def test_graph_subgraph_contract(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text("""
module top(input a, output reg y);
  always_ff @(posedge a) y <= a;
endmodule
""")
    data = json.loads(_run(["graph", "subgraph", "top.y", "-f", str(p),
                            "--depth", "1", "--edge-kinds", "clock",
                            "--json"]).stdout)
    _, c = _contract()
    assert {"nodes", "edges", "boundary", "truncated", "stats"} <= set(data["result"])
    assert data["seeds"][0]["requested"] == "top.y"
    assert set(data["result"]["nodes"][0]) >= set(c["subgraph_node"]) - {"file", "line"}
    assert set(data["result"]["edges"][0]) >= set(c["subgraph_edge"]) - {"file", "line"}


def test_verify_structural_contract(tmp_path):
    p = tmp_path / "t.sv"
    p.write_text("""
module leaf(input a, output y); assign y = a; endmodule
module top(input a, b, output y0, y1);
  leaf u0(.a(a), .y(y0));
  leaf u1(.y(y1));
endmodule
""")
    data = json.loads(_run(["verify", "structural", "-f", str(p),
                            "--json"]).stdout)
    _, c = _contract()
    assert set(data["result"]) >= {"findings", "total", "truncated", "checks"}
    finding = data["result"]["findings"][0]
    assert set(finding) == set(c["structural_finding"])
    assert finding["subgraph"]["seeds"] == finding["seeds"]


def test_class_semantics_contract():
    fix = PROJECT_ROOT / "sim" / "tests" / "fixtures" / "mixed_corpus" / "env_nested_constraint.sv"
    rel = json.loads(_run(["class", "packet", "--relations", "-f", str(fix),
                           "--json"]).stdout)["relations"]
    _, c = _contract()
    assert set(rel["constraint_blocks"][0]) == set(c["constraint_block"])
    env = json.loads(_run(["class", "tb_env", "--relations", "-f", str(fix),
                           "--json"]).stdout)["relations"]
    assert set(env["covergroups"][0]) == set(c["class_covergroup"])

    samples = json.loads(_run(["trace", "covergroup", "cg_env", "--instance", "top.e",
                               "-f", str(fix), "--json"]).stdout)
    assert set(samples["result"]["samples"][0]) == set(c["covergroup_sampling"])
    refs = json.loads(_run(["trace", "coverpoints", "top.e.p.addr",
                            "-f", str(fix), "--json"]).stdout)
    assert set(refs["result"]["matches"][0]) == set(c["coverpoint_ref"])


def test_uvm_relations_contract():
    fix = PROJECT_ROOT / "sim" / "tests" / "fixtures" / "json_contract" / "uvm_relations.sv"
    rel = json.loads(_run(["class", "my_seq", "--relations", "-f", str(fix),
                           "--json"]).stdout)["relations"]
    _, c = _contract()
    assert set(rel["uvm"]) == set(c["class_uvm"])
    assert set(rel["uvm"]["factory_registration"]) >= {"registered", "macro", "type"}
