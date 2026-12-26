#!/usr/bin/env python3
"""P218 B0 differential bit oracle generator.

Expected values come only from Verilator (Class T exhaustive truth table) or
the SystemVerilog numeric assignment rule cross-checked by Verilator (Class N).
This module intentionally imports only the standard library; it must never
import ``sv_query`` (see the independence self-test).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "sim/tests/fixtures/p218"
MANIFEST = FIXTURES / "manifest.json"
TABLE = ROOT / "tools/oracle/p218_bit_oracle.json"


def _range_width(msb: int, lsb: int) -> int:
    return abs(msb - lsb) + 1


def _weight_index(msb: int, lsb: int, weight: int) -> int:
    """Declared index whose numeric weight (LSB=0) is ``weight``."""
    return lsb + weight if msb > lsb else lsb - weight


def _index_weight(msb: int, lsb: int, index: int) -> int:
    return index - lsb if msb > lsb else lsb - index


def _bit_id(sig: dict, index: int) -> str:
    return f"top.{sig['name']}[{index}]"


def _rule_expected(fx: dict) -> dict:
    """Class N numeric rule: assignment is LSB aligned."""
    dst = fx["dst"]
    slice_spec = fx.get("src_slice") or fx["free_inputs"][0]
    src_w = _range_width(slice_spec["msb"], slice_spec["lsb"])
    signed = bool(fx["axes"].get("signed"))
    out = {}
    for index in range(min(dst["msb"], dst["lsb"]), max(dst["msb"], dst["lsb"]) + 1):
        weight = _index_weight(dst["msb"], dst["lsb"], index)
        if weight < src_w:
            src_index = _weight_index(slice_spec["msb"], slice_spec["lsb"], weight)
            drivers = [_bit_id(slice_spec, src_index)]
            out[_bit_id(dst, index)] = {"support": list(drivers),
                                        "control_bits": [],
                                        "data_drivers": list(drivers),
                                        "constant": None}
        elif signed:
            src_index = _weight_index(slice_spec["msb"], slice_spec["lsb"], src_w - 1)
            drivers = [_bit_id(slice_spec, src_index)]
            out[_bit_id(dst, index)] = {"support": list(drivers),
                                        "control_bits": [],
                                        "data_drivers": list(drivers),
                                        "constant": None}
        else:
            out[_bit_id(dst, index)] = {"support": [], "control_bits": [],
                                         "data_drivers": [], "constant": 0}
    return out


def support_from_truth_table(rows: list[dict], nbits: int,
                             free_map: list[tuple[int, str]],
                             dst_bits: list[str]) -> dict:
    """Exact Boolean support from a complete truth table.

    ``rows[i]["x"]`` is the assignment index and ``rows[i]["bits"]`` maps each
    destination bit id to 0/1. Flips are enumerated in assignment-bit space and
    translated to input bit ids through ``free_map``.
    """
    by_x = {row["x"]: row["bits"] for row in rows}
    total = 1 << nbits
    if len(by_x) != total:
        raise ValueError(f"truth table incomplete: {len(by_x)} != {total}")
    expected = {}
    for dst in dst_bits:
        support: set[str] = set()
        values = {by_x[x][dst] for x in range(total)}
        for pos, bit_id in free_map:
            flipped = 1 << pos
            if any(by_x[x][dst] != by_x[x ^ flipped][dst]
                   for x in range(total)):
                support.add(bit_id)
        constant = None
        if not support and len(values) == 1:
            constant = next(iter(values))
        expected[dst] = {"support": sorted(support), "control_bits": [],
                         "data_drivers": sorted(support),
                         "constant": constant}
    return expected


def _verilator_env() -> dict:
    env = dict(os.environ)
    cxx_inc = Path("/Library/Developer/CommandLineTools/SDKs/"
                   "MacOSX.sdk/usr/include/c++/v1")
    if sys.platform == "darwin" and cxx_inc.is_dir():
        env["CXXFLAGS"] = (env.get("CXXFLAGS", "") + f" -I{cxx_inc}").strip()
    return env


def verilator_version() -> str:
    out = subprocess.run(["verilator", "--version"], capture_output=True,
                         text=True, timeout=60).stdout
    return out.strip().splitlines()[0] if out.strip() else ""


def _run_tb(work: Path, dut: str, tb: str) -> str:
    work.mkdir(parents=True, exist_ok=True)
    (work / "dut.sv").write_text(dut, encoding="utf-8")
    (work / "tb.sv").write_text(tb, encoding="utf-8")
    obj = work / "obj"
    proc = subprocess.run(
        ["verilator", "--binary", "--timing", "-Wno-fatal",
         "--top-module", "tb", "--Mdir", str(obj),
         str(work / "dut.sv"), str(work / "tb.sv")],
        capture_output=True, text=True, timeout=300, env=_verilator_env())
    if proc.returncode != 0:
        raise RuntimeError(f"verilator build failed: {proc.stderr[-2000:]}")
    exe = obj / "Vtb"
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    if run.returncode != 0:
        raise RuntimeError(f"simulation failed: {run.stderr[-1000:]}")
    return run.stdout


def _decl(sig: dict) -> str:
    return f"logic [{sig['msb']}:{sig['lsb']}] {sig['name']};"


def _truth_table_tb(fx: dict) -> str:
    dst = fx["dst"]
    free = fx["free_inputs"]
    nbits = sum(_range_width(s["msb"], s["lsb"]) for s in free)
    total = 1 << nbits
    decls = [_decl(dst)] + [_decl(s) for s in free]
    conns = ", ".join(f".{s['name']}({s['name']})" for s in free + [dst])
    assigns = []
    off = 0
    for s in free:
        w = _range_width(s["msb"], s["lsb"])
        mask = (1 << w) - 1
        expr = f"(x >> {off}) & {mask}" if off else f"x & {mask}"
        assigns.append(f"      {s['name']} = {expr};")
        off += w
    idx = range(min(dst["msb"], dst["lsb"]), max(dst["msb"], dst["lsb"]) + 1)
    fmt = "ROW %0d" + " %0d" * len(idx)
    args = "x, " + ", ".join(f"{dst['name']}[{i}]" for i in idx)
    return (
        "module tb;\n  " + "\n  ".join(decls) + f"\n  top dut({conns});\n"
        "  integer x;\n  initial begin\n"
        f"    for (x = 0; x < {total}; x = x + 1) begin\n"
        + "\n".join(assigns) + "\n      #1;\n"
        f'      $display("{fmt}", {args});\n'
        "    end\n    $finish;\n  end\nendmodule\n")


def _parse_rows(out: str, dst_bits: list[str]) -> list[dict]:
    rows = []
    for line in out.splitlines():
        if not line.startswith("ROW "):
            continue
        parts = line.split()
        rows.append({"x": int(parts[1]),
                     "bits": {b: int(parts[2 + i]) for i, b in enumerate(dst_bits)}})
    return rows


def _free_map(fx: dict) -> list[tuple[int, str]]:
    mapping = []
    off = 0
    for s in fx["free_inputs"]:
        w = _range_width(s["msb"], s["lsb"])
        for weight in range(w):
            index = _weight_index(s["msb"], s["lsb"], weight)
            mapping.append((off + weight, _bit_id(s, index)))
        off += w
    return mapping


def _walking_one_tb(fx: dict) -> str:
    src = fx["free_inputs"][0]
    dst = fx["dst"]
    width = _range_width(src["msb"], src["lsb"])
    conns = f".{src['name']}({src['name']}), .{dst['name']}({dst['name']})"
    idx = range(min(dst["msb"], dst["lsb"]), max(dst["msb"], dst["lsb"]) + 1)
    fmt = "VEC %0d" + " %0d" * len(idx)
    args = "k, " + ", ".join(f"{dst['name']}[{i}]" for i in idx)
    return (
        f"module tb;\n  {_decl(src)}\n  {_decl(dst)}\n  top dut({conns});\n"
        f"  integer k;\n  initial begin\n"
        f"    for (k = 0; k < {width}; k = k + 1) begin\n"
        f"      {src['name']} = (1 << k);\n      #1;\n"
        f'      $display("{fmt}", {args});\n'
        "    end\n    $finish;\n  end\nendmodule\n")


def _class_t(fx: dict, work: Path) -> dict:
    src = (FIXTURES / fx["file"]).read_text(encoding="utf-8")
    dst = fx["dst"]
    dst_bits = [_bit_id(dst, i) for i in
                range(min(dst["msb"], dst["lsb"]), max(dst["msb"], dst["lsb"]) + 1)]
    out = _run_tb(work / fx["id"], src, _truth_table_tb(fx))
    rows = _parse_rows(out, dst_bits)
    nbits = sum(_range_width(s["msb"], s["lsb"]) for s in fx["free_inputs"])
    expected = support_from_truth_table(rows, nbits, _free_map(fx), dst_bits)
    control_ids = set()
    for sig in fx.get("control_inputs", []):
        for weight in range(_range_width(sig["msb"], sig["lsb"])):
            control_ids.add(_bit_id(
                sig, _weight_index(sig["msb"], sig["lsb"], weight)))
    for exp in expected.values():
        exp["control_bits"] = sorted(set(exp["support"]) & control_ids)
        exp["data_drivers"] = sorted(set(exp["support"]) - control_ids)
    table = {
        "id": fx["id"], "class": "T", "axes": fx["axes"],
        "source_sha256": hashlib.sha256(src.encode()).hexdigest(),
        "free_inputs": fx["free_inputs"], "expected": expected,
        "truth_table_rows": len(rows),
        "truth_table_sha256": hashlib.sha256(
            json.dumps(rows, sort_keys=True).encode()).hexdigest(),
    }
    if len(rows) <= 64:
        table["truth_table"] = rows
    return table


def _class_n(fx: dict, work: Path) -> dict:
    src = (FIXTURES / fx["file"]).read_text(encoding="utf-8")
    dst = fx["dst"]
    idx = range(min(dst["msb"], dst["lsb"]), max(dst["msb"], dst["lsb"]) + 1)
    dst_bits = [f"top.{dst['name']}[{i}]" for i in idx]
    out = _run_tb(work / fx["id"], src, _walking_one_tb(fx))
    vectors = []
    for line in out.splitlines():
        if not line.startswith("VEC "):
            continue
        parts = [int(p) for p in line.split()[1:]]
        vectors.append({"input_one_hot": parts[0],
                        "bits": dict(zip(dst_bits, parts[1:], strict=True))})
    expected = _rule_expected(fx)
    src_sig = fx["free_inputs"][0]
    for vec in vectors:
        weight = vec["input_one_hot"]
        src_bit = _bit_id(src_sig, _weight_index(
            src_sig["msb"], src_sig["lsb"], weight))
        want = {b: (1 if expected[b]["data_drivers"] == [src_bit] else 0)
                for b in dst_bits}
        if vec["bits"] != want:
            raise AssertionError(
                f"{fx['id']} walking-one mismatch at bit {weight}: "
                f"verilator={vec['bits']} rule={want}")
    return {
        "id": fx["id"], "class": "N", "axes": fx["axes"],
        "source_sha256": hashlib.sha256(src.encode()).hexdigest(),
        "free_inputs": fx["free_inputs"], "expected": expected,
        "vectors": vectors,
    }


def generate() -> dict:
    if shutil.which("verilator") is None:
        raise RuntimeError("verilator not found")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    fixtures = []
    with tempfile.TemporaryDirectory(prefix="svq_p218_oracle_") as td:
        work = Path(td)
        for fx in manifest["fixtures"]:
            fixtures.append(_class_t(fx, work) if fx["class"] == "T"
                            else _class_n(fx, work))
    return {"verilator_version": verilator_version(),
            "generated_by": "tools/verilator_oracle.py --matrix p218",
            "fixtures": fixtures}


def _canon(data: dict) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--matrix", default="p218")
    ap.add_argument("--out", default=str(TABLE))
    ap.add_argument("--check-table", action="store_true")
    ap.add_argument("--regenerate", action="store_true")
    ap.add_argument("--justify", default="")
    args = ap.parse_args(argv)
    if shutil.which("verilator") is None:
        print("verilator not found", file=sys.stderr)
        return 2
    fresh = generate()
    text = _canon(fresh)
    out = Path(args.out)
    if not args.check_table:
        if out.exists() and not args.regenerate:
            print(f"refusing to overwrite {out} without --regenerate --justify",
                  file=sys.stderr)
            return 2
        if args.regenerate and not args.justify.strip():
            print("--regenerate requires --justify <reason>", file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(json.dumps({"ok": True, "written": str(out),
                          "fixtures": len(fresh["fixtures"])}))
        return 0
    if not out.is_file():
        print(f"oracle table missing: {out}", file=sys.stderr)
        return 2
    checked = json.loads(out.read_text(encoding="utf-8"))
    if checked.get("verilator_version") != fresh["verilator_version"]:
        print(f"verilator version mismatch: table={checked.get('verilator_version')!r} "
              f"env={fresh['verilator_version']!r}", file=sys.stderr)
        if args.regenerate and args.justify.strip():
            out.write_text(text, encoding="utf-8")
            print(json.dumps({"ok": True, "regenerated": str(out),
                              "justify": args.justify}))
            return 0
        return 3
    if _canon(checked) != text:
        print("oracle table is stale; regenerate with --regenerate --justify",
              file=sys.stderr)
        if args.regenerate and args.justify.strip():
            out.write_text(text, encoding="utf-8")
            print(json.dumps({"ok": True, "regenerated": str(out),
                              "justify": args.justify}))
            return 0
        return 1
    print(json.dumps({"ok": True, "fixtures": len(checked["fixtures"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
