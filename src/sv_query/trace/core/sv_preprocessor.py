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
_FUNCTION_MACRO = "\x00function-like"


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
    if all_macros[name] == _FUNCTION_MACRO:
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


def _resolve_value(name: str, macros: dict[str, str], visited: set | None = None) -> str | None:
    return _resolve_macro_recursive(name, macros, visited)


def _replace_macros(line: str, macros: dict[str, str]) -> str:
    def repl(match):
        value = _resolve_value(match.group(1), macros)
        return value if value is not None else match.group(0)

    return re.sub(r"`(\w+)", repl, line)


def _cond_start(token: str, name: str, active: bool, stack: list,
                macros: dict[str, str]) -> tuple[bool, list]:
    cond = name in macros
    if token == "`ifndef":
        cond = not cond
    stack = stack + [(active, cond)]
    return active and cond, stack


def _cond_elsif(name: str, active: bool, stack: list,
                macros: dict[str, str]) -> tuple[bool, list]:
    if not stack:
        return active, stack
    parent, taken = stack[-1]
    cond = not taken and name in macros
    return parent and cond, stack[:-1] + [(parent, taken or cond)]


def _cond_else(active: bool, stack: list) -> tuple[bool, list]:
    if not stack:
        return active, stack
    parent, taken = stack[-1]
    return parent and not taken, stack[:-1] + [(parent, True)]


def _cond_end(active: bool, stack: list) -> tuple[bool, list]:
    if not stack:
        return active, stack
    return stack[-1][0], stack[:-1]


def _apply_conditional(token: str, name: str, active: bool, stack: list,
                       macros: dict[str, str]) -> tuple[bool, list]:
    if token in ("`ifdef", "`ifndef"):
        return _cond_start(token, name, active, stack, macros)
    if token == "`elsif":
        return _cond_elsif(name, active, stack, macros)
    if token == "`else":
        return _cond_else(active, stack)
    if token == "`endif":
        return _cond_end(active, stack)
    return active, stack


def _define_line(stripped: str, macros: dict[str, str]) -> bool:
    m = re.match(r"`define\s+(\w+)(\()?\s*(.*)", stripped)
    if not m:
        return False
    # Function-like macros are defined for `ifdef but expanded by pyslang;
    # expanding their call sites here would corrupt the macro body/calls.
    if m.group(2):
        macros[m.group(1)] = _FUNCTION_MACRO
        return True
    macros[m.group(1)] = m.group(3).strip()
    return True


def _expand_include_line(line: str, macros: dict[str, str], bases: list[Path],
                         include_dirs: list[str], stack: set[str]) -> str | None:
    target = _include_target(line)
    if target and target.startswith("`"):
        target = macros.get(target[1:], "").strip().strip('"')
    header = _resolve_header(target, bases) if target else None
    if header is None or str(header) in stack:
        return None
    try:
        text = header.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if not text.endswith("\n"):
        text += "\n"
    stack.add(str(header))
    try:
        return _process_source(text, macros, str(header), include_dirs, stack)
    finally:
        stack.discard(str(header))


def _process_define(line: str, token: str, name: str,
                    macros: dict[str, str]) -> bool:
    if token == "`define":
        _define_line(line.strip(), macros)
        return True
    if token == "`undef":
        macros.pop(name, None)
        return True
    return False


def _active_line(line: str, macros: dict[str, str], bases: list[Path],
                 dirs: list[str], include_stack: set[str]) -> tuple[str, bool]:
    token, name = _directive_parts(line)
    if token == "`include":
        return (_expand_include_line(
            line, macros, bases, dirs, include_stack) or line), False
    if _process_define(line, token, name, macros):
        multiline = token == "`define" and line.rstrip().endswith("\\")
        return line, multiline
    return _replace_macros(line, macros), False


_DIRECTIVE_RE = re.compile(
    r"`(ifdef|ifndef|elsif|else|endif|define|undef|include)\b")


def _strip_arg_comment(rest: str) -> str:
    for marker in ("//", "/*"):
        idx = rest.find(marker)
        if idx >= 0:
            rest = rest[:idx]
    return rest.strip()


def _mask_span(text: str, start: int, end: int) -> str:
    return text[:start] + " " * (end - start) + text[end:]


def _code_mask(line: str, in_block: bool) -> tuple[str, bool]:
    """Mask strings and comments so directives inside them are ignored."""
    text = line
    if in_block:
        close = text.find("*/")
        if close < 0:
            return " " * len(text), True
        text = _mask_span(text, 0, close + 2)
    # Strings first: comment markers inside strings are not comments.
    text = re.sub(r'"(?:\\.|[^"\\])*"',
                  lambda m: " " * len(m.group(0)), text)
    open_block = text.find("/*")
    if open_block >= 0:
        close = text.find("*/", open_block + 2)
        if close < 0:
            text = _mask_span(text, open_block, len(text))
            in_block = True
        else:
            text = _mask_span(text, open_block, close + 2)
    line_comment = text.find("//")
    if line_comment >= 0:
        text = _mask_span(text, line_comment, len(text))
    return text, in_block


def _split_cond(token: str, rest: str) -> list[str]:
    words = _strip_arg_comment(rest).split(None, 1)
    arg = words[0] if words else ""
    segments = [f"`{token} {arg}".rstrip()]
    if len(words) > 1:
        segments.append(words[1])
    return segments


def _split_include(rest: str, chunk: str) -> list[str]:
    stripped = rest.lstrip()
    if stripped.startswith('"'):
        close = stripped.find('"', 1)
        if close <= 0:
            return [chunk]
        segments = [f"`include {stripped[:close + 1]}"]
        if stripped[close + 1:]:
            segments.append(stripped[close + 1:])
        return segments
    if stripped.startswith("`"):
        parts = stripped.split(None, 1)
        segments = [f"`include {parts[0]}"]
        if len(parts) > 1:
            segments.append(parts[1])
        return segments
    return [chunk]


def _split_directive_line(line: str, in_block: bool = False) -> tuple[list[str], bool]:
    """Split a line into directive/code segments (one-line conditionals)."""
    masked, in_block = _code_mask(line, in_block)
    matches = list(_DIRECTIVE_RE.finditer(masked))
    if not matches:
        return [line], in_block
    segments = []
    prefix = line[:matches[0].start()]
    if prefix:
        segments.append(prefix)
    for idx, match in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(line)
        token = match.group(1)
        chunk = line[match.start():end]
        rest = chunk[match.end() - match.start():]
        if token in ("ifdef", "ifndef", "elsif"):
            segments.extend(_split_cond(token, rest))
        elif token in ("else", "endif"):
            segments.append(f"`{token}")
            if rest:
                segments.append(rest)
        elif token == "include":
            segments.extend(_split_include(rest, chunk))
        else:  # define / undef consume the rest of the line
            segments.append(chunk)
    return segments, in_block


def _process_segments(raw_line: str, active: bool,
                       cond_stack: list[tuple[bool, bool]],
                       macros: dict[str, str], bases: list[Path], dirs: list[str],
                       include_stack: set[str],
                       block_comment: bool = False) -> tuple[str, bool, list, bool, bool]:
    line_out = []
    in_macro = False
    segments, block_comment = _split_directive_line(raw_line, block_comment)
    for line in segments:
        token, name = _directive_parts(line)
        if token in ("`ifdef", "`ifndef", "`elsif", "`else", "`endif"):
            active, cond_stack = _apply_conditional(
                token, name, active, cond_stack, macros)
            continue
        if not active:
            continue
        text, in_macro = _active_line(line, macros, bases, dirs, include_stack)
        if text.strip():
            line_out.append(text)
    return "\n".join(line_out), active, cond_stack, in_macro, block_comment


def _process_source(content: str, macros: dict[str, str], fname: str = "",
                    include_dirs: list[str] | None = None,
                    stack: set[str] | None = None) -> str:
    """Sequential SV preprocess: conditionals, include, define/undef, macro use."""
    active = True
    include_stack = set() if stack is None else stack
    cond_stack: list[tuple[bool, bool]] = []
    in_macro = False
    block_comment = False
    path = Path(fname)
    bases = [path.resolve().parent] if path.is_file() else []
    bases += [Path(d).resolve() for d in (include_dirs or [])]
    dirs = list(include_dirs or [])
    out = []
    for raw_line in content.split("\n"):
        if in_macro:
            out.append(raw_line)
            if not raw_line.rstrip().endswith("\\"):
                in_macro = False
            continue
        text, active, cond_stack, in_macro, block_comment = _process_segments(
            raw_line, active, cond_stack, macros, bases, dirs, include_stack,
            block_comment)
        out.append(text)
    return "\n".join(out)


def _include_target(line: str) -> str | None:
    text = line.strip()
    if not text.startswith("`include"):
        return None
    rest = text[len("`include"):].strip()
    if rest.startswith('"'):
        end = rest.find('"', 1)
        return rest[1:end] if end > 1 else None
    if rest.startswith("`"):
        name = rest[1:].split()[0] if len(rest) > 1 else ""
        return f"`{name}" if name else None
    return None


def _resolve_header(target: str, bases: list[Path]) -> Path | None:
    for base in bases:
        candidate = (base / target).resolve()
        if candidate.is_file():
            return candidate
    return None


def _expand_includes(content: str, fname: str, include_dirs: list[str],
                     stack: set[str] | None = None) -> str:
    """Inline quoted includes before conditional/macro processing."""
    path = Path(fname)
    stack = set() if stack is None else stack
    bases = [path.resolve().parent] if path.is_file() else []
    bases += [Path(d).resolve() for d in include_dirs]
    out = []
    for line in content.splitlines(keepends=True):
        target = _include_target(line)
        header = _resolve_header(target, bases) if target else None
        if header is None or str(header) in stack:
            out.append(line)
            continue
        try:
            text = header.read_text(encoding="utf-8", errors="replace")
        except OSError:
            out.append(line)
            continue
        if not text.endswith("\n"):
            text += "\n"
        stack.add(str(header))
        out.append(_expand_includes(text, str(header), include_dirs, stack))
        stack.discard(str(header))
    return "".join(out)


def preprocess_macros(sources: dict[str, str], defines: dict[str, str] | None = None,
                      include_dirs: list[str] | None = None) -> dict[str, str]:
    """Cross-file sequential macro/conditional preprocessing.

    Order matters: filelist/source defines are applied as they are seen;
    headers are inlined first so their conditionals see +define values.
    """
    macros: dict[str, str] = dict(defines or {})
    dirs = list(include_dirs or [])
    return {name: _process_source(content, macros, name, dirs)
            for name, content in sources.items()}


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






_SHARED_MACRO_MARKER = "/* svq-shared-macros */"


def _mask_code(text: str) -> str:
    """Blank comments and strings while preserving newlines."""
    def blank(match):
        return "".join("\n" if ch == "\n" else " " for ch in match.group(0))

    masked = re.sub(r'"(?:\\.|[^"\\])*"', blank, text)
    masked = re.sub(r"//[^\n]*", blank, masked)
    masked = re.sub(r"/\*.*?\*/", blank, masked, flags=re.S)
    return masked


def _macro_events(text: str) -> list[tuple[str, str, str]]:
    """Yield (kind, name, block) for active define/undef events."""
    source_lines = text.splitlines()
    mask_lines = _mask_code(text).splitlines()
    events: list[tuple[str, str, str]] = []
    i = 0
    while i < len(mask_lines):
        mask = mask_lines[i]
        defined = re.match(r"\s*`define\s+([A-Za-z_]\w*)", mask)
        if defined:
            block = [source_lines[i]]
            while source_lines[i].rstrip().endswith("\\") and i + 1 < len(source_lines):
                i += 1
                block.append(source_lines[i])
            events.append(("define", defined.group(1), "\n".join(block)))
        else:
            undefined = re.match(r"\s*`undef\s+([A-Za-z_]\w*)", mask)
            if undefined:
                events.append(("undef", undefined.group(1), ""))
        i += 1
    return events


def _macro_blocks(text: str) -> dict[str, str]:
    """Collect active `` `define NAME ...`` blocks, honoring comments/undef."""
    blocks: dict[str, str] = {}
    for kind, name, block in _macro_events(text):
        if kind == "define":
            blocks.setdefault(name, block)
        else:
            blocks.pop(name, None)
    return blocks


def _normalize_macro(block: str) -> str:
    return re.sub(r"\s+", "", block)


def _global_macro_blocks(sources: dict[str, str]) -> dict[str, str]:
    """Collect non-conflicting definitions across sources in filelist order."""
    blocks: dict[str, str] = {}
    conflicts: set[str] = set()
    for text in sources.values():
        for kind, name, block in _macro_events(text):
            if kind == "undef":
                blocks.pop(name, None)
                conflicts.discard(name)
            elif name in blocks and _normalize_macro(blocks[name]) != _normalize_macro(block):
                conflicts.add(name)
            else:
                blocks.setdefault(name, block)
    for name in conflicts:
        blocks.pop(name, None)
    return blocks

def _macro_dependencies(block: str, global_defs: dict[str, str],
                        seen: set[str]) -> set[str]:
    out: set[str] = set()
    for name in re.findall(r"`([A-Za-z_]\w*)", block):
        if name in seen or name not in global_defs:
            continue
        seen.add(name)
        out.add(name)
        out |= _macro_dependencies(global_defs[name], global_defs, seen)
    return out


def _macro_prefix(fname: str, text: str, needed: set[str],
                  global_defs: dict[str, str], inject_timescale: bool) -> str:
    prefix = [_SHARED_MACRO_MARKER]
    for name in sorted(needed):
        block = global_defs[name]
        prefix.append(f"`ifndef {name}\n{block}\n`endif")
    safe_name = fname.replace("\\", "\\\\").replace('"', '\\"')
    return "\n".join(prefix) + f'\n`line 1 "{safe_name}" 0\n'

def share_function_macros(sources: dict[str, str],
                          inject_timescale: bool = True) -> dict[str, str]:
    """Expose function-like macros across per-file compilation units.

    ``sv_preprocessor`` expands object-like macros but leaves function-like
    definitions in place; pyslang only sees definitions in its own source tree.
    Prefix the missing definitions to each source, then reset the reported line
    number with a `line directive so evidence keeps pointing at the original RTL.
    """
    global_defs = _global_macro_blocks(sources)
    if not global_defs:
        return sources

    out: dict[str, str] = {}
    for fname, text in sources.items():
        own = _macro_blocks(text)
        refs = set(re.findall(r"`([A-Za-z_]\w*)\s*\(", text))
        missing = {name for name in refs if name in global_defs and name not in own}
        needed: set[str] = set()
        for name in missing:
            needed.add(name)
            needed |= _macro_dependencies(global_defs[name], global_defs, {name})
        if not needed:
            out[fname] = text
            continue
        out[fname] = _macro_prefix(fname, text, needed, global_defs,
                                   inject_timescale) + text
    return out


def preprocess_all(
    sources: dict[str, str],
    enable_macros: bool = True,
    enable_import_injection: bool = True,
    enable_timescale_injection: bool = True,
    defines: dict[str, str] | None = None,
    include_dirs: list[str] | None = None,
) -> dict[str, str]:
    """[新增 2026-06-25] 组合所有 preprocess phases.

    Order matters:
      1. macro 展开 (修改 source content)
      2. import injection (基于 macro 展开后的 content)
      3. timescale injection (默认给没有 timescale 的模块加)
    """
    out = dict(sources)
    if enable_macros:
        out = preprocess_macros(out, defines=defines, include_dirs=include_dirs)
        out = share_function_macros(
            out, inject_timescale=enable_timescale_injection)
    if enable_import_injection:
        out = auto_inject_package_imports(out)
    if enable_timescale_injection:
        out = inject_default_timescale(out)
    return out
