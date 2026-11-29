#!/usr/bin/env python3
"""check_semantic_regex.py — semantic text-heuristic scanner (P199.20).

Policy:
- Any regex in shipped src is reviewed; new regex must be acknowledged.
- String matching/membership is reported when its receiver/context looks semantic.
- Allowlisted files (currently UVM macros only) are STILL reported, marked
  ``allowed``; the allowlist never silently hides a hit.
- Historical debt is stored in tools/semantic_regex_baseline.json as
  ``known`` (known debt, not approval). New unreviewed findings fail.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "sv_query"
BASELINE = ROOT / "tools" / "semantic_regex_baseline.json"
SCHEMA = "sv_query.semantic_regex_baseline.v1"
ALLOWED = {"src/sv_query/trace/core/query/uvm.py"}
STRING_METHODS = frozenset({
    "startswith", "endswith", "split", "rsplit", "splitlines",
    "find", "rfind", "index", "rindex", "partition", "rpartition",
    "replace", "lower", "upper", "casefold", "strip", "lstrip", "rstrip",
    "join", "count", "isidentifier", "isalnum", "isdigit", "isalpha",
    "isspace", "encode", "decode", "format", "ljust", "rjust", "center",
    "zfill", "title", "capitalize", "swapcase", "expandtabs",
    "removeprefix", "removesuffix",
})
SEMANTIC_HINTS = (
    "signal", "node", "kind", "type", "name", "port", "module", "clock",
    "reset", "condition", "expr", "direction", "edge", "class",
    "constraint", "cover", "uvm", "id", "gate", "cell", "pin", "param",
)


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    kind: str
    context: str
    snippet: str
    semantic: bool
    allowed: bool = False
    occurrence: int = 0

    @property
    def fingerprint(self) -> str:
        raw = "|".join((self.file, self.kind, self.context, self.snippet,
                        str(self.occurrence)))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _source(text: str, node: ast.AST) -> str:
    try:
        seg = ast.get_source_segment(text, node) or ""
    except Exception:
        seg = ""
    return " ".join(seg.split())[:220]


def _context(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> str:
    parts = []
    cur = parents.get(node)
    while cur is not None:
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            parts.append(cur.name)
        cur = parents.get(cur)
    return ".".join(reversed(parts))


def _tokens(text: str) -> set[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return {t.lower() for t in re.split(r"[^A-Za-z0-9]+", spaced) if t}


def _is_kind_expr(node: ast.AST) -> bool:
    if isinstance(node, ast.Attribute) and node.attr in ("name", "kind", "__name__"):
        return True
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "str" and node.args):
        return any(_is_kind_expr(a) for a in node.args)
    return False


def _semantic(snippet: str, context: str) -> bool:
    words = _tokens(f"{snippet} {context}")
    return any(h in words for h in SEMANTIC_HINTS)


def scan_text(text: str, rel: str) -> list[Finding]:
    """Scan one Python file and return ALL findings (including allowed)."""
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        return [Finding(rel, exc.lineno or 0, "syntax_error", "", "", True)]
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent
    findings: list[Finding] = []
    file_allowed = rel in ALLOWED

    def add(node: ast.AST, kind: str, semantic: bool = True) -> None:
        snippet = _source(text, node)
        findings.append(Finding(
            file=rel, line=getattr(node, "lineno", 0), kind=kind,
            context=_context(node, parents), snippet=snippet,
            semantic=semantic, allowed=file_allowed))

    regex_names = {"re"}
    regex_call_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "re" and alias.asname:
                    regex_names.add(alias.asname)
        elif isinstance(node, ast.ImportFrom) and node.module == "re":
            for alias in node.names:
                regex_call_names.add(alias.asname or alias.name)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "re":
                    add(node, "import-re")
        elif isinstance(node, ast.ImportFrom):
            if node.module == "re":
                add(node, "from-re")
        elif isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id in regex_names:
                add(node, "re." + node.attr)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in regex_call_names:
                add(node, "re-call-alias")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in STRING_METHODS:
                recv = _source(text, node.func.value)
                snippet = _source(text, node)
                add(node, "str." + node.func.attr,
                    semantic=_semantic(f"{recv} {snippet}", _context(node, parents)))
        elif isinstance(node, ast.Compare):
            for op, right in zip(node.ops, node.comparators, strict=False):
                left_const = (isinstance(node.left, ast.Constant)
                              and isinstance(node.left.value, str))
                right_const = (isinstance(right, ast.Constant)
                               and isinstance(right.value, str))
                literal_collection = (
                    isinstance(right, (ast.Tuple, ast.Set, ast.List))
                    and right.elts
                    and all(isinstance(e, ast.Constant)
                            and isinstance(e.value, str) for e in right.elts))
                if (isinstance(op, (ast.In, ast.NotIn))
                        and (left_const or right_const or literal_collection)):
                    probe = _source(text, right if left_const else node.left)
                    add(node, "str-in",
                        semantic=_semantic(probe, _context(node, parents)))
                if ((_is_kind_expr(node.left) or _is_kind_expr(right))
                        and isinstance(right, (ast.Constant, ast.Tuple))):
                    add(node, "kind-string")
    # Deduplicate exact duplicate AST hits introduced by multiple checks.
    uniq = {(f.line, f.kind, f.context, f.snippet): f for f in findings}
    ordered = sorted(uniq.values(), key=lambda f: (f.file, f.line, f.kind))
    counts: dict[tuple[str, str, str, str], int] = {}
    result = []
    for f in ordered:
        key = (f.file, f.kind, f.context, f.snippet)
        occ = counts.get(key, 0)
        counts[key] = occ + 1
        result.append(replace(f, occurrence=occ))
    return result


def scan_repo() -> list[Finding]:
    findings = []
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        if "_archived" in path.parts or "__pycache__" in path.parts:
            continue
        findings.extend(scan_text(path.read_text(encoding="utf-8"), rel))
    return findings


def load_baseline() -> set[str]:
    if not BASELINE.exists():
        raise FileNotFoundError(f"missing semantic regex baseline: {BASELINE}")
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA or not isinstance(data.get("known"), list):
        raise ValueError(f"invalid semantic regex baseline: {BASELINE}")
    known = data["known"]
    if not all(isinstance(x, str) for x in known):
        raise ValueError(f"invalid semantic regex baseline entries: {BASELINE}")
    return set(known)


def write_baseline(findings: list[Finding]) -> None:
    known = sorted(f.fingerprint for f in findings if not f.allowed)
    BASELINE.write_text(json.dumps(
        {"schema": SCHEMA,
         "note": "historical known debt, not approval; new fingerprints fail",
         "known": known}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")


def classify(findings: list[Finding], baseline: set[str]) -> list[dict]:
    out = []
    for f in findings:
        known = f.fingerprint in baseline
        status = "allowed" if f.allowed else ("known" if known else "new")
        out.append({
            "file": f.file, "line": f.line, "kind": f.kind,
            "context": f.context, "snippet": f.snippet,
            "semantic": f.semantic, "fingerprint": f.fingerprint,
            "status": status,
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()
    findings = scan_repo()
    if args.update_baseline:
        write_baseline(findings)
        print(f"semantic regex baseline updated: {len(findings)} known findings")
        return 0
    try:
        baseline = load_baseline()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"⛔ semantic regex gate cannot load baseline: {exc}")
        return 2
    classified = classify(findings, baseline)
    counts = {"total": len(classified)}
    for status in ("allowed", "known", "new"):
        counts[status] = sum(1 for f in classified if f["status"] == status)
    new = [f for f in classified if f["status"] == "new"]
    allowed = [f for f in classified if f["status"] == "allowed"]
    known = [f for f in classified if f["status"] == "known"]
    if args.json:
        print(json.dumps({"ok": not new, "counts": counts,
                          "findings": classified}, ensure_ascii=False, indent=2))
    else:
        print(f"语义 regex/字符串启发式扫描: {counts['total']} 处 "
              f"(allowed {counts['allowed']}, known debt {counts['known']}, "
              f"new {counts['new']})")
        if allowed:
            print("允许项（仍需用户最终判断，不静默跳过）:")
            for f in allowed[:20]:
                print(f"  [allowed] {f['file']}:{f['line']} {f['kind']}  {f['snippet'][:100]}")
            if len(allowed) > 20:
                print(f"  ... 还有 {len(allowed) - 20} 条 allowed")
        if known:
            print("已知债务（historical known，不代表批准）:")
            for f in known[:10]:
                print(f"  [known] {f['file']}:{f['line']} {f['kind']}  {f['snippet'][:100]}")
            if len(known) > 10:
                print(f"  ... 还有 {len(known) - 10} 条 known")
        if new:
            print("⛔ 新增未登记语义字符串/regex:")
            for f in new:
                print(f"  [new] {f['file']}:{f['line']} {f['kind']}  {f['snippet'][:120]}")
        elif not allowed:
            print("✅ 无语义 regex/字符串新增")
        else:
            print("✅ 无新增未登记命中；allowed/known 仍需人工判断")
    return 0 if not new else 1


if __name__ == "__main__":
    sys.exit(main())
