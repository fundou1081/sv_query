"""
CLI 公共 helper
================

集中 tracer 构建 / 错误处理 / 通用参数解析, 供所有 CLI command 复用.

设计原则:
- 一个 _build_tracer() 函数处理 --file / --filelist 两种参数组合
- 一个 _tracer_from_kwargs() 简化命令内部调用
- 错误统一走 CompilationError catch, 暴露干净错误信息 (Issue 17/任务3)

[ADD 2026-06-11 Issue 18 / Req-9] 所有 --file 命令加 --filelist 支持
[ADD 2026-06-11 Issue 17] 所有命令 elaboration error 统一处理
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

import typer

from sv_query.trace.core.compiler import CompilationError
from sv_query.trace.core.top_prune import prune_sources
from sv_query.trace.unified_tracer import UnifiedTracer

logger = logging.getLogger(__name__)

# ----------------------------------------------------------------------------
# 1. tracer 构建 (核心 helper, 所有 --file 命令复用)
# ----------------------------------------------------------------------------

def _build_tracer(
    file: Path | None = None,
    filelist: str | None = None,
        log_level: str = "WARNING",
    include_dirs: list | None = None,
    preprocess_macros: bool = True,
    inject_timescale: bool = True,
) -> UnifiedTracer:
    """[ADD 2026-06-11 Req-9] 统一构建 UnifiedTracer, 支持 --file / --filelist

    Args:
        file: 单个 .sv 源文件路径 (--file / -f)
        filelist: filelist 文件路径 (--filelist), 支持 .f / .fl / .filelist
        log_level: 编译器日志级别, 默认 WARNING (可设 ERROR 静音)
        include_dirs: include 搜索路径列表
        preprocess_macros: True (默认) = 跨文件宏展开 (Req-20);
                          False = 信任 pyslang 内置 (退回旧行为)
        inject_timescale: True (默认) = 给缺 `timescale 的文件注入默认值；
                          False = 保留原文件, 供 MissingTimeScale 诊断

    Returns:
        UnifiedTracer 实例 (未 build_graph, 调用方自己调)

    Raises:
        ValueError: --file 和 --filelist 都没给
        FileNotFoundError: filelist / file 路径不存在
    """
    # [Bug fix 2026-07-09 CLI-SIGTRAP] Auto-detect: if `file` ends in filelist
    # extension (.f / .fl / .filelist), 用户用 -f flag 传 filelist 时 typer 会
    # 把值塞进 `file` (--file) 而非 filelist, 然后 pyslang 解析 filelist 作为
    # Verilog source 会崩溃 (SIGTRAP / exit 133).
    # Fix: 检测 `file` 后缀, 若是 filelist, 转走 filelist 路径.
    _FILELIST_EXTS = (".f", ".fl", ".filelist")
    _resolved_filelist = filelist
    _resolved_file = file
    if _resolved_file is not None and str(_resolved_file).lower().endswith(_FILELIST_EXTS):
        # promote file to filelist
        _resolved_filelist = str(_resolved_file)
        _resolved_file = None

    if _resolved_filelist:
        if not Path(_resolved_filelist).exists():
            from sv_query.cli.errors import FilelistNotFoundError
            raise FilelistNotFoundError(
                f"Filelist not found: {_resolved_filelist}")
        # [FIX 2026-06-11 Req-9] 手动读 filelist 转 sources, 避免 add_filelist
        # 处理 relative path 失败的 bug. 用 cwd 作为 base_dir
        # (filelist 里 relative path 相对项目根, 符合开发者心智模型)
        # [Bug fix 2026-06-25] auto-detect base_dir from filelist content.
        # CVA6 filelist 用相对路径 'core/include/ariane_pkg.sv', 应相对 cva6 项目根.
        # Heuristic: 用 filelist 中第一个 relative path 的最长公共前缀作为 base_dir.
        filelist_path = Path(_resolved_filelist).resolve()
        base_dir = _detect_filelist_base_dir(filelist_path, fallback=Path.cwd())
        sources, _fl_incdirs, _fl_defines = _read_filelist_full(
            filelist_path, base_dir=base_dir)
        # [iter_207 R4-3] 合并 filelist 的 +incdir+ (过去丢弃 → 同一 filelist 在
        # graph/stats 失败而在 trace 正常)
        _merged = list(include_dirs or [])
        for _d in _fl_incdirs:
            if _d not in _merged:
                _merged.append(_d)
        tracer = UnifiedTracer(
            sources=sources,
            log_level=log_level,
            include_dirs=_merged,

            preprocess_macros=preprocess_macros,  # [Req-20 2026-06-12]
            inject_timescale=inject_timescale,
            defines=_fl_defines,
        )
    elif _resolved_file is not None:
        if not _resolved_file.exists():
            raise FileNotFoundError(f"Source file not found: {_resolved_file}")
        with open(str(_resolved_file)) as f:
            source = f.read()
        tracer = UnifiedTracer(
            sources={str(Path(_resolved_file).resolve()): source},  # [iter_206] 与 filelist 路径同形态
            log_level=log_level,
            include_dirs=include_dirs or [],

            preprocess_macros=preprocess_macros,  # [Req-20 2026-06-12]
            inject_timescale=inject_timescale,
        )
    else:
        raise ValueError("Either --file or --filelist must be provided")
    return tracer


def _build_pruned_tracer(
    filelist: str,
    top: str,
    log_level: str = "ERROR",
    preprocess_macros: bool = True,
    use_cache: bool = True,
) -> UnifiedTracer:
    """Build from a pruned filelist; fall back to the full filelist on failure.

    The first attempt uses top_prune's conservative subset. If elaboration
    raises or reports errors, rebuild from the complete filelist and record the
    fallback on ``tracer._svq_prune_info``. The fallback is never silent: CLI
    output includes it.
    """
    fl = Path(filelist)
    if not fl.exists():
        from sv_query.errors import FilelistNotFoundError
        raise FilelistNotFoundError(f"Filelist not found: {filelist}")
    if not top:
        raise ValueError("--prune requires --top")
    sources, incdirs, defines = _read_filelist_full(
        str(fl), base_dir=fl.parent.resolve())
    pruned = prune_sources(sources, top)

    def make(selected: list[str]) -> UnifiedTracer:
        return UnifiedTracer(
            sources={p: sources[p] for p in selected},
            log_level=log_level,
            include_dirs=incdirs,
            preprocess_macros=preprocess_macros,
            top_modules=[top],
            defines=defines,
        )

    def info(fallback: bool, reason: str = "") -> dict:
        return {
            "enabled": True,
            "top": top,
            "selected_count": len(pruned.selected),
            "total_files": pruned.total,
            "reason": pruned.reason,
            "fallback": fallback,
            "fallback_reason": reason,
        }

    try:
        tracer = make(pruned.selected)
        tracer.build_graph(use_cache=use_cache, required_capabilities={"graph", "mig"})
        errors = tracer.get_elaboration_errors()
        if errors:
            raise CompilationError(
                f"pruned build has {len(errors)} elaboration error(s)"
            )
        tracer._svq_prune_info = info(False)
        return tracer
    except Exception as exc:
        tracer = make(list(sources))
        tracer.build_graph(use_cache=use_cache, required_capabilities={"graph", "mig"})
        tracer._svq_prune_info = info(True, str(exc))
        return tracer


def _detect_filelist_base_dir(filelist_path: Path, fallback: Path) -> Path:
    """[Bug fix 2026-06-25] auto-detect filelist 的 base_dir.

    CVA6 的 filelist 用相对路径 'core/include/ariane_pkg.sv', 应相对 cva6 项目根.
    Heuristic:
      1. 读 filelist 所有 relative path
      2. 找包含最多 files 的 dir (= 项目根)
      3. 用 filelist.parent 当 base_dir (相对路径以 filelist 目录为基点)

    Args:
        filelist_path: filelist 的绝对路径
        fallback: 如果 heuristic 失败, 用这个

    Returns:
        best guess base_dir (absolute Path)
    """
    # [Simple fix 2026-06-25] 用 filelist.parent 当 base_dir.
    # 常见用法: filelist 在 project root (e.g. /Users/me/project/project.f),
    # relative paths 以 project root 为 base. macOS 上 /tmp 是 symlink,
    # 需 resolve() 避免路径不一致.
    return filelist_path.parent.resolve()


def _read_filelist_full(
    filelist_path: str, base_dir: Path, strict: bool = True,
) -> tuple[dict[str, str], list[str], dict[str, str]]:
    """[iter_207 R4-3] 读 filelist → (sources, include_dirs)。

    过去只返回 sources, **`+incdir+` 被丢弃** → `stats` / `visualize *` 走
    `_build_tracer(sources=...)` 时 include 目录丢失: 依赖 `+incdir+` 的
    `` `include `` 失败 → 头文件里的宏不展开 → `UndeclaredIdentifier` 级联;
    而同一 filelist 用 `trace` (走 `SVCompiler.add_filelist`) 却正常 —— 两条路径
    行为不一致。iter_193 的解析器本就有 `spec.include_dirs`, 这里把它交出去。
    """
    from sv_query.trace.core.filelist import parse_filelist

    base_dirs = [base_dir]
    if Path.cwd() != Path(base_dir).resolve():
        base_dirs.append(Path.cwd())
    spec = parse_filelist(filelist_path, base_dirs=base_dirs)
    sources: dict[str, str] = {}
    for f in spec.files:
        try:
            sources[f] = Path(f).read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            logger.warning("filelist 条目读取失败, 跳过: %s (%s)", f, e)
    if strict and spec.missing:
        raise CompilationError(
            f"filelist {filelist_path} 有 {len(spec.missing)} 个条目缺失/不可解析: "
            + ", ".join(spec.missing[:5]),
            error_code="E_FILELIST_INCOMPLETE",
        )
    spec.warn_missing(filelist_path)
    if not sources:
        raise CompilationError(
            f"filelist {filelist_path} 没有解析到任何源文件 — 请检查路径与基准目录",
            error_code="E_FILELIST_INCOMPLETE",
        )
    incdirs = [one.strip() for d in spec.include_dirs
               for one in d.split(",") if one.strip()]
    return sources, incdirs, dict(spec.defines)


def _read_filelist(filelist_path: str, base_dir: Path) -> dict[str, str]:
    """读 filelist → sources dict (兼容 API; 需要 include dirs 用 `_read_filelist_full`)。"""
    sources, _incdirs, _defines = _read_filelist_full(
        filelist_path, base_dir, strict=False)
    return sources


def display_path(file, sources, filelist) -> str:
    """[iter_206] 统一"被分析文件"的显示路径形态。

    `--file` 与 `--filelist` 必须显示**同一个**文件路径字符串: filelist 模式用的是
    `parse_filelist` 解析出的 key (已 resolve, macOS `/var` → `/private/var`),
    而 `--file` 模式过去直接显示 CLI 原始参数 → 同一文件两种模式输出不同字符串
    (parity 测试实测: `/var/...` vs `/private/var/...`, 9 个测试因此长期失败)。

    5+ 处命令 (risk / sva / ...) 曾各自复制这段逻辑 → 收敛到这里。
    """
    if file:
        return str(Path(file).resolve())
    if sources:
        return list(sources.keys())[0]
    return filelist or ""


def json_requested(argv: list[str] | None = None) -> bool:
    """命令行是否请求了结构化 JSON 输出 (`--json` / `-j`)。"""
    if argv is None:
        from ._invocation import invocation_args
        args = invocation_args()
    else:
        args = argv
    return "--json" in args or "-j" in args


def emit_json_error(
    command: str,
    e: BaseException,
    error_code: str | None = None,
) -> None:
    """[iter_201 F1] 把错误也变成**结构化 JSON** 打到 stdout (与成功信封对称)。

    形状: `{"ok": false, "command": ..., "error": {"type", "message"},
    "error_code": ...}` — stderr 仍保留原有的人读文本 (调用方照常输出), 不丢信息。

    [P183.1/D2] `error_code` 复用 `sv_query.cli.errors.code_for_exception` 的单一映射;
    调用方仅在需要覆盖映射时显式传入。
    """
    import json as _json

    from sv_query.cli._recovery import recovery_for
    from sv_query.cli.errors import code_for_exception

    payload = {
        "ok": False,
        "command": command,
        "error": {"type": type(e).__name__, "message": str(e)},
        "error_code": error_code or code_for_exception(e).value,
    }
    payload.update(recovery_for(payload["error_code"]))
    print(_json.dumps(payload, ensure_ascii=False, indent=2))


def warn_flags_ignored_by_json(json_output: bool, flags: dict[str, object]) -> None:
    """[iter_201 F2/F3] `--json` 模式下被忽略的输出/模式 flag 必须**显式告警**。

    过去静默丢弃 (实测 `--json --svg X` → SVG 未生成且无提示), 与项目
    "不静默" 原则冲突。
    """
    if not json_output:
        return
    ignored = [name for name, value in flags.items() if value not in (None, False, "", 0)]
    if ignored:
        print(
            "⚠️  --json 已启用: 以下输出/模式选项被忽略 (不产出对应产物): "
            + ", ".join(ignored),
            file=sys.stderr,
        )


@dataclass
class ElaborationDiagnostics:
    """[iter_225] fix 类命令的编译诊断结果 (恒定严格下的显式契约).

    Attributes:
        tracer: 已构建的 UnifiedTracer (语法树仍可读)
        errors: 结构化诊断列表 [{"file", "line", "column", "code", "message"}, ...]
        compile_failed: 编译是否因 elaboration error 抛错
        failure: 抛错时的异常文本 (供 compile_failed 且无诊断时上报)
    """
    tracer: UnifiedTracer
    errors: list[dict] = field(default_factory=list)
    compile_failed: bool = False
    failure: str = ""


def collect_elaboration_diagnostics(
    file: Path | None = None,
    filelist: str | None = None,
    log_level: str = "ERROR",
    inject_timescale: bool = True,
) -> ElaborationDiagnostics:
    """[iter_225] fix 类命令专用: "编译失败" 是预期输入, 不是异常.

    恒定严格 (iter_224) 下, 输入本身就带 elaboration 错的项目必然让
    ``build_graph()`` 抛 CompilationError —— 而 ``fix report`` / ``fix imports``
    / ``fix timescale`` / ``fix widths`` 的职责**正是**报告/修复这些错误。

    因此这里显式声明契约 (不是 silent fallback):
    - 只捕获 ``CompilationError`` (其它异常照常抛出)
    - 编译失败后读取编译器已收集的**结构化诊断** (``get_elaboration_errors()``),
      不解析报错文本, 也不把 partial AST 当作"成功"返回给上层
    - 若一个诊断都拿不到 → 重新抛出 (拿不到失败原因 = 真异常, 不能吞)

    Returns:
        ElaborationDiagnostics
    """
    tracer = _build_tracer(
        file=file, filelist=filelist, log_level=log_level,
        inject_timescale=inject_timescale,
    )
    try:
        tracer.build_graph()
    except CompilationError as e:
        errors = tracer.get_elaboration_errors()
        if not errors:
            raise
        logger.debug("%s: 编译失败 (预期: fix 命令就是来诊断它的): %s", __name__, e)
        return ElaborationDiagnostics(
            tracer=tracer, errors=errors, compile_failed=True, failure=str(e),
        )
    return ElaborationDiagnostics(tracer=tracer, errors=tracer.get_elaboration_errors())


def handle_compilation_error(e: CompilationError, ) -> None:
    """[ADD 2026-06-11 任务3] 统一处理 CompilationError, 不暴露 Python traceback

    [ADD 2026-06-12 Req-15 后续] 加 hint: 提示用户先修 filelist (正解).
    [iter_224] strict 已彻底移除 — 工具恒定严格, 不再有 bypass 逃生舱;
    hint 只指向根因 (fixture / src / filelist)。

    Args:
        e: 抛出的 CompilationError
    """
    msg = str(e)
    if json_requested():
        argv = sys.argv[1:]
        command = next((a for a in argv if not a.startswith("-")), "unknown")
        emit_json_error(command, e, getattr(e, "error_code", None))
    # CompilationError 格式: "Elaboration errors:\n<report>"
    # 提取前几行作为简短错误信息
    lines = msg.split("\n")
    header = lines[0] if lines else "Compilation failed"
    print(f"Error: {header}", file=sys.stderr)
    # 简洁输出前 10 行, 不暴露 Python stack
    detail_lines = [line for line in lines[1:] if line.strip()][:10]
    if detail_lines:
        print("\n".join(detail_lines), file=sys.stderr)
        if len(lines) > 11:
            print(f"  ... ({len(lines) - 11} more lines, see logs)", file=sys.stderr)
    # [iter_209] 输入类型错误 (例如把 filelist 当源码传) 不该再建议 --no-strict:
    # 那是"RTL 不完整"场景的提示, 对"传错文件类型"是误导 (实测用户看到
    # "看起来是 filelist" 之后又被建议 --no-strict, 自相矛盾)。
    _is_input_type_error = "请用 --filelist" in msg
    if not _is_input_type_error:
        # 推荐先检查 filelist (错误代码在上面的 [ERROR] 行里, user 可以自己看)
        print(
            "\nHint: First check your filelist is complete (missing modules? missing includes?).",
            file=sys.stderr,
        )
        print(
            "      Fix the root cause (fixture / src / filelist) instead of bypassing the check.",
            file=sys.stderr,
        )
    raise SystemExit(1) from None


# ----------------------------------------------------------------------------
# 3. 通用 --filelist 参数 (typer.Option 复用)
# ----------------------------------------------------------------------------

# 给所有命令 import 这两个 typer.Option, 保持参数风格一致
FILE_OPTION = typer.Option(
    None, "--file", "-f", help="SystemVerilog source file (单文件模式)"
)
FILELIST_OPTION = typer.Option(
    None, "--filelist", help="Path to filelist (.f/.fl) for multi-file projects (项目模式)"
)
LOG_LEVEL_OPTION = typer.Option(
    "WARNING", "--log-level", help="编译器日志级别 (DEBUG/INFO/WARNING/ERROR)"
)
PREPROCESS_OPTION = typer.Option(
    True,
    "--preprocess/--no-preprocess",
    help="Preprocess macros (default): 跨文件 `MACRO 展开, 避免 TooFewArguments. "
         "Use --no-preprocess 退回 pyslang 内置处理 (供不跨文件 define 的小项目用)",
)
