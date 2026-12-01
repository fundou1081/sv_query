# ruff: noqa: E402
from pathlib import Path

"""SV Preprocessor - 跨文件宏展开

[Req-20 2026-06-12] 用户洞察: "应该把宏替换后再用语义解析"

为什么需要这个 module:
  SystemVerilog 的 macro (e.g. `define FOO 4) 在 preprocessor 层处理, 跟 semantic AST
  解耦. 但 NaplesPU 项目的 macro 引用是跨文件的 (e.g. coherence:49 用
  `DCACHE_WAY, 定义在 npu_defines.sv), 顺序敏感, 而且很多是间接宏
  (`define DCACHE_WAY `USER_DCACHE_WAY).

  pyslang 自身的 macro 展开受 include 顺序影响, 失败时报 TooFewArguments
  (e.g. $clog2(`DCACHE_WAY) → args: ['$clog2', 1, 0] 因为 `DCACHE_WAY 没展开)

  解决方案: preprocessor 跑在 pyslang 之前
    1. 跨文件收集所有 `define (resolved indirect)
    2. 在每个 .sv source 里替换 `MACRO → literal value
    3. 交给 pyslang 做完整 semantic 解析

  优势 vs 旧 syntax tree + pyslang.clog2 hack (Req-19):
    - 处理所有 system functions ($bits, $signed, $clog2 + 1, ...)
    - 处理 struct/array widths
    - elaboration 真正成功 (vs 部分 AST)
    - 复用 pyslang 而不是重新实现

  不处理:
    - `define FOO(x) (x+1) 函数式宏
    - 多行 `define (需 `define A \
                                    +1)
    - `ifdef 条件编译
    - `include 指令 (pyslang 自己处理)
    - 嵌套太深的递归 (visited set 保护)
"""

import logging
import re

logger = logging.getLogger(__name__)


# 行尾单行注释剥离
def _strip_comment(val: str) -> str:
    """strip 行尾 // 注释 (但保留 /* ... */ 跨行注释)"""
    # 简单方案: 只剥 // 行尾, 不处理 /* ... */
    return re.sub(r"\s*//.*$", "", val).strip()


# Macro value 里的 backtick 递归解析
def _resolve_macro_recursive(
    name: str,
    all_macros: dict[str, str],
    visited: set | None = None,
) -> str | None:
    """递归解析宏, 防止循环引用

    Returns:
        解析后的字面值 (str), 或 None (未定义/循环)
    """
    if visited is None:
        visited = set()
    if name in visited:
        return None  # 循环引用保护
    visited = visited | {name}  # 不可变 copy, 透传给递归

    if name not in all_macros:
        return None

    val = all_macros[name].strip()

    # 递归替换内部的 backtick 引用
    def replace_backtick(text: str) -> str | None:
        """递归替换 `NAME, 循环/未定义 返回 None"""
        any_unresolved = False

        def _repl(m: re.Match) -> str:
            nonlocal any_unresolved
            inner = m.group(1)
            r = _resolve_macro_recursive(inner, all_macros, visited)
            if r is None:
                any_unresolved = True
                return ""  # 删掉这个 token
            return r

        out = re.sub(r"`(\w+)", _repl, text)
        if any_unresolved:
            return None
        return out

    result = replace_backtick(val)
    if result is None:
        return None
    return _strip_comment(result)


def _directive_parts(line: str) -> tuple[str, str]:
    text = line.strip()
    if not text.startswith("`"):
        return "", ""
    parts = text.split(None, 1)
    return parts[0], (parts[1].strip() if len(parts) > 1 else "")


def _cond_start(token: str, name: str, macros: dict[str, str],
                active: bool, stack: list) -> tuple[bool, list, bool]:
    if name not in macros:
        return active, stack, True
    cond = name in macros
    if token == "`ifndef":
        cond = not cond
    stack = stack + [(active, cond)]
    return active and cond, stack, False


def _cond_elsif(token: str, name: str, macros: dict[str, str],
                active: bool, stack: list) -> tuple[bool, list]:
    if not stack:
        return active, stack
    parent, taken = stack[-1]
    new_active = parent and not taken and name in macros
    return new_active, stack[:-1] + [(parent, taken or new_active)]


def _cond_else(active: bool, stack: list) -> tuple[bool, list]:
    if not stack:
        return active, stack
    parent, taken = stack[-1]
    return parent and not taken, stack[:-1] + [(parent, True)]


def _cond_end(active: bool, stack: list) -> tuple[bool, list]:
    if not stack:
        return active, stack
    return stack[-1][0], stack[:-1]


def _defer_step(token: str, depth: int) -> int:
    if token in ("`ifdef", "`ifndef"):
        return depth + 1
    if token == "`endif":
        return depth - 1
    return depth


def _process_conditional(token: str, name: str, macros: dict[str, str],
                         active: bool, stack: list) -> tuple[bool, list, bool, bool]:
    if token in ("`ifdef", "`ifndef"):
        active, stack, deferred = _cond_start(token, name, macros, active, stack)
        return active, stack, deferred, True
    if token == "`elsif" and stack:
        active, stack = _cond_elsif(token, name, macros, active, stack)
        return active, stack, False, True
    if token == "`else" and stack:
        active, stack = _cond_else(active, stack)
        return active, stack, False, True
    if token == "`endif" and stack:
        active, stack = _cond_end(active, stack)
        return active, stack, False, True
    return active, stack, False, False


def _filter_conditionals(content: str, macros: dict[str, str]) -> str:
    """Drop known `ifdef branches; leave unknown blocks to pyslang."""
    out = []
    active = True
    defer_depth = 0
    stack: list[tuple[bool, bool]] = []
    for line in content.split("\n"):
        token, name = _directive_parts(line)
        if defer_depth:
            out.append(line)
            defer_depth = _defer_step(token, defer_depth)
            continue
        active, stack, deferred, handled = _process_conditional(
            token, name, macros, active, stack)
        if deferred:
            defer_depth = 1
            out.append(line)
        elif handled:
            out.append("")
        else:
            out.append(line if active else "")
    return "\n".join(out)


def preprocess_macros(sources: dict[str, str], defines: dict[str, str] | None = None) -> dict[str, str]:
    """跨文件宏展开 + `ifdef 条件裁剪（line count 不变）。"""
    # 1. 跨文件收集 macro 定义 (filelist +define 作为初始值, source 可覆盖)
    all_macros: dict[str, str] = dict(defines or {})
    for content in sources.values():
        for line in content.splitlines():
            stripped = line.lstrip()
            if not stripped.startswith("`define"):
                continue
            m = re.match(r"`define\s+(\w+)\s+(.+)", stripped)
            if m:
                all_macros[m.group(1)] = m.group(2).strip()
    # 条件裁剪先于宏替换，保留原始行号。
    sources = {name: _filter_conditionals(content, all_macros)
               for name, content in sources.items()}

    # 2. 递归解析, 收集 resolved 表
    resolved: dict[str, str] = {}
    for n in all_macros:
        try:
            r = _resolve_macro_recursive(n, all_macros)
            if r is not None and not r.startswith("`"):
                resolved[n] = r
        except RecursionError as e:
            logger.debug("%s: 忽略 RecursionError: %s", __name__, e)  # 跳过循环引用

    # 3. 跨文件替换
    out: dict[str, str] = {}
    for name, content in sources.items():
        lines = content.split("\n")
        new_lines: list[str] = []
        for line in lines:
            # 不替换 `define 行本身
            if line.strip().startswith("`define"):
                new_lines.append(line)
                continue
            for macro_name, val in resolved.items():
                # [Bug fix 2026-06-25] 用 lambda 做 replacement, 防止 val 里的 \
                # 被 re 当作 escape sequence (e.g. val 含 \000 → bad escape).
                # CVA6 cv64a60ax_config_pkg.sv 含 `define IFNDEF_DEFINE(...)` \` 多行宏,
                # 展开后 val 含行尾 \, trigger 这个 bug.
                line = re.sub(
                    r"`" + macro_name + r"\b",
                    lambda m, _v=val: _v,
                    line,
                )
            new_lines.append(line)
        out[name] = "\n".join(new_lines)

    return out


def auto_inject_package_imports(sources: dict[str, str]) -> dict[str, str]:
    """[Bug fix 2026-06-25] 自动给 package files inject missing imports.

    CVA6 的 ariane_pkg.sv 用了 config_pkg::cva6_cfg_t 但没 import config_pkg,
    在 strict compile mode 下报 UnknownClassOrPackage.

    这个 function 检测每个 package file 的 body:
      1. 扫所有 `pkg::symbol` references
      2. 对比 file 里的 `import pkg::*;` 和 package declarations
      3. 自动 inject missing `import pkg::*;` 到 package body 顶部

    Args:
        sources: {filename: source_code}

    Returns:
        改造后的 sources dict (可能 inject import statements)
    """
    import re

    # 1. 收集所有 package declarations
    declared_packages: dict[str, str] = {}  # pkg_name -> file_path
    for path, content in sources.items():
        m = re.search(r"package\s+(\w+)\s*;", content)
        if m:
            declared_packages[m.group(1)] = path

    if not declared_packages:
        return sources

    # 2. 对每个 package file, 检测 referenced packages + 已有 imports
    out = dict(sources)  # copy
    for pkg_name, path in declared_packages.items():
        content = out[path]
        # 找 package body
        m = re.search(r"(package\s+\w+\s*;)(.*?)(endpackage)", content, re.DOTALL)
        if not m:
            continue
        header, body, _footer = m.group(1), m.group(2), m.group(3)

        # 已有 import pkg::*;
        existing_imports = set(re.findall(r"import\s+(\w+)\s*::\*\s*;", body))

        # 检测 body 内的 pkg::symbol references (排除 self + 标准库)
        referenced_pkgs: set[str] = set()
        for rm in re.finditer(r"\b(\w+)::(\w+)", body):
            ref_pkg = rm.group(1)
            # 排除 self reference
            if ref_pkg == pkg_name:
                continue
            # 排除标准 SV types (logic, int, bit, etc.) + 不常见但合法标识符
            if ref_pkg in (
                "std", "uvm", "sv",  # 标准库
                "logic", "bit", "reg", "wire",  # types
            ):
                continue
            # 排除 macros 和 system functions
            if ref_pkg.startswith("$"):
                continue
            referenced_pkgs.add(ref_pkg)

        # 哪些 ref 但没 import + 实际在 filelist 里定义
        referenced_pkgs - existing_imports - set(declared_packages.keys()) - {pkg_name}
        truly_missing = referenced_pkgs - existing_imports - {pkg_name}
        # 必须是 declared 的 package
        truly_missing = truly_missing & set(declared_packages.keys())

        if not truly_missing:
            continue

        # Inject `import X::*;` 到 package header 后面
        import_lines = "\n".join(f"  import {p}::*;" for p in sorted(truly_missing))
        new_header = f"{header}\n  // [auto-injected by sv_query 2026-06-25] missing imports for cross-package refs\n{import_lines}"
        new_content = content.replace(header, new_header, 1)
        out[path] = new_content
        print(f"[auto-import] {pkg_name}: injected imports for {sorted(truly_missing)}", file=__import__("sys").stderr)

    return out


def inject_default_timescale(
    sources: dict[str, str],
    default: str = "`timescale 1ns/1ps",
) -> dict[str, str]:
    """[V8 2026-07-16] Inject default `timescale into modules that lack one.

    Many open-source projects (e.g. openofdm_tx in openwifi-hw) intentionally
    omit `timescale because their top-level modules inherit from include files
    or testbench. pyslang's strict mode flags MissingTimeScale as ERROR.

    To make analysis work on real-world RTL without forcing every project to
    add `timescale, we inject `timescale 1ns/1ps at the very top of each .v
    file that doesn't already have one. This is preprocessing (transformation
    of source content before parsing), NOT fallback (it doesn't hide errors
    in user's analysis).

    Skips:
      - Files already containing `timescale
      - Testbench files (have "_tb" suffix or module name)
    """
    out: dict[str, str] = {}
    for path, src in sources.items():
        # Skip files that already have timescale
        if "`timescale" in src[:500]:
            out[path] = src
            continue
        # Skip testbench files
        fname = Path(path).name.lower()
        if "_tb" in fname or "testbench" in fname or "tb_" in fname:
            out[path] = src
            continue
        # Skip .svh headers (not standalone modules)
        if fname.endswith(".svh") or fname.endswith(".vh"):
            out[path] = src
            continue
        # Inject timescale at very top (before any `include)
        out[path] = default + "\n" + src
    return out


def preprocess_all(
    sources: dict[str, str],
    enable_macros: bool = True,
    enable_import_injection: bool = True,
    enable_timescale_injection: bool = True,
    defines: dict[str, str] | None = None,
) -> dict[str, str]:
    """[新增 2026-06-25] 组合所有 preprocess phases.

    Order matters:
      1. macro 展开 (修改 source content)
      2. import injection (基于 macro 展开后的 content)
      3. timescale injection (默认给没有 timescale 的模块加)
    """
    out = dict(sources)
    if enable_macros:
        out = preprocess_macros(out, defines=defines)
    if enable_import_injection:
        out = auto_inject_package_imports(out)
    if enable_timescale_injection:
        out = inject_default_timescale(out)
    return out
