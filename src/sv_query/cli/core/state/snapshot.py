"""
snapshot save/compare/list/show/delete 子命令
"""

import json
import logging
import sys
from pathlib import Path

import typer

from sv_query.cli._common import PREPROCESS_OPTION
from sv_query.cli._paths import PROJECT_ROOT, ensure_on_path  # noqa: E402

ensure_on_path(PROJECT_ROOT)


from sv_query.cli._recovery import recovery_for
from sv_query.errors import SnapshotNotFoundError as _SnapshotNotFoundError
from sv_query.trace.core.snapshot_manager import SnapshotManager, require_snapshot
from sv_query.trace.unified_tracer import UnifiedTracer

snapshot_app = typer.Typer(help="Snapshot management for graph diff")

logger = logging.getLogger(__name__)


def _walk_error(error: OSError) -> None:
    raise ValueError(f"Failed to walk source directory: {error}") from error


def _get_tracer_from_file(file_path, preprocess_macros: bool = True):
    """从文件构建 UnifiedTracer"""
    import os
    # 收集所有 .sv 文件
    sv_files = []
    if file_path.is_dir():
        for root, _walk_dirs, walk_files in os.walk(file_path, onerror=_walk_error):
            # 跳过隐藏目录和 build 目录
            _walk_dirs[:] = [d for d in _walk_dirs if not d.startswith(".") and d not in ("build", "sim", "__pycache__")]
            for f in walk_files:
                if f.endswith(".sv") or f.endswith(".svh"):
                    sv_files.append(Path(root) / f)
    elif file_path.suffix in (".sv", ".svh"):
        if not file_path.is_file():
            raise ValueError(f"File not found: {file_path}")
        sv_files = [file_path]
    else:
        raise ValueError(f"Unsupported file type: {file_path}")

    if not sv_files:
        raise ValueError(f"No .sv files found in {file_path}")

    # 构建 sources 字典
    sources_dict = {}
    for f in sv_files:
        try:
            with open(f) as fp:
                sources_dict[str(f)] = fp.read()
        except OSError as e:
            raise ValueError(f"Failed to read source {f}: {e}") from e

    if not sources_dict:
        raise ValueError(f"Failed to read any .sv source in {file_path}")
    if not any(text.strip() for text in sources_dict.values()):
        raise ValueError(f"No non-empty .sv source in {file_path}")

    tracer = UnifiedTracer(sources=sources_dict,
                           preprocess_macros=preprocess_macros)
    tracer.build_graph()
    return tracer, [str(f) for f in sv_files]


def _get_tracer_from_filelist(filelist, preprocess_macros=True):
    """[Req-20 2026-06-12] 从 filelist 构建 UnifiedTracer (snapshot filelist 模式)

    [FIX 2026-07-04 B4] Use `UnifiedTracer(filelist=...)` instead of pre-reading
    sources via _read_filelist (which had base_dir bug causing 0 sources).
    """
    tracer = UnifiedTracer(filelist=filelist, preprocess_macros=preprocess_macros)
    tracer.build_graph()
    # [B4] Get file paths from the tracer for the snapshot metadata
    file_paths_list = list(tracer._compiler._sources.keys()) if hasattr(tracer, '_compiler') and tracer._compiler else []
    return tracer, file_paths_list


def _emit_save_error(code: str, message: str, json_output: bool, pretty: bool):
    if json_output:
        from sv_query.cli.errors import ErrorCode, make_error
        print(json.dumps(make_error(ErrorCode(code), message),
                         indent=2 if pretty else None, ensure_ascii=False))
    else:
        print(f"Error: {message}", file=sys.stderr)
    raise typer.Exit(code=1) from None


@snapshot_app.command()
def save(
    path: Path = typer.Argument(None, help="File or directory to snapshot (optional when --filelist is given)"),
    tag: str = typer.Option("", "--tag", "-t", help="Snapshot tag (e.g., v1.2.3)"),
    git: bool = typer.Option(False, "--git", "-g", help="Auto-capture git commit hash"),
    filelist: str = typer.Option(None, "--filelist", help="[Req-20 2026-06-12] Path to filelist (.f/.fl) for multi-file projects"),
    preprocess_macros: bool = PREPROCESS_OPTION,
    json_output: bool = typer.Option(False, "--json", "-j", help="[iter_231] Output JSON (core 契约)"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="[JSON] Pretty-print"),
):
    """Save current code state as a snapshot

    [iter_224] 恒定严格: elaboration error 会 raise; 已解析到的 elaboration 错误
    仍随图存下 (供 fix/snapshot compare 用)。
    [ADD 2026-06-12 Req-20] 支持 --filelist 跑多文件项目
    """
    try:
        # 获取 git commit
        git_commit = ""
        if git:
            import subprocess
            try:
                git_commit = (
                    subprocess.check_output(["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL)
                    .decode().strip()[:8]
                )
            except Exception as e:
                logger.warning("%s: 忽略 Exception: %s", __name__, e)

        # 构建 tracer
        ignored_path = None
        if filelist:
            if path is not None:
                ignored_path = str(path)
            tracer, files = _get_tracer_from_filelist(filelist, preprocess_macros=preprocess_macros)
        else:
            if path is None:
                _emit_save_error("E_INVALID_INPUT",
                                 "either PATH or --filelist is required",
                                 json_output, pretty)
            tracer, files = _get_tracer_from_file(
                path, preprocess_macros=preprocess_macros)
        graph = tracer.get_graph()

        # 获取 elaboration 错误
        elaboration_errors = tracer.get_elaboration_errors()
        # 过滤 None 跟非字符串 file
        failed_files = sorted({e["file"] for e in elaboration_errors if e.get("file") and isinstance(e.get("file"), str)})

        # 获取 tag
        if not tag:
            if git_commit:
                tag = git_commit
            else:
                from datetime import datetime
                tag = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 保存快照
        manager = SnapshotManager()
        graph_data = graph.to_dict()
        mig = tracer.get_module_graph()
        graph_data["module_graph"] = mig.to_dict() if mig is not None else None
        graph_data["elaboration_errors"] = elaboration_errors
        graph_data["failed_files"] = failed_files
        graph_data["strict_mode"] = True  # [iter_224] strict 已彻底移除, 语义恒为 True
        if files is None:
            files = []
        authority = (None if getattr(graph, "legacy_port_layout", False)
                     else getattr(graph, "port_layout_authority", None))
        element_authority = (None if getattr(graph, "legacy_element_layout", False)
                             else getattr(graph, "element_layout_authority", None))
        expression_authority = (None if getattr(graph, "legacy_expression_layout", False)
                                else getattr(graph, "expression_layout_authority", None))
        procedural_authority = (None if getattr(graph, "legacy_procedural_layout", False)
                                else getattr(graph, "procedural_layout_authority", None))
        typed_authority = (None if getattr(graph, "legacy_typed_applicability", False)
                           else getattr(graph, "typed_applicability_authority", None))
        concat_authority = (None if getattr(graph, "legacy_concat_layout", False)
                            else getattr(graph, "concat_layout_authority", None))
        bridge_authority = (None if getattr(graph, "legacy_bridge_layout", False)
                            else getattr(graph, "bridge_layout_authority", None))
        array_authority = (None if getattr(graph, "legacy_array_element_layout", False)
                           else getattr(graph, "array_element_authority", None))
        driver_authority = (None if getattr(graph, "legacy_driver_contract_layout", False)
                            else getattr(graph, "driver_contract_authority", None))
        connection_authority = (
            None if getattr(graph, "legacy_connection_provenance", False)
            else getattr(graph, "connection_provenance_authority", None))
        saved_path = manager.save(
            tag, graph_data, git_commit=git_commit, files=files,
            port_layout_authority=authority,
            element_layout_authority=element_authority,
            expression_layout_authority=expression_authority,
            procedural_layout_authority=procedural_authority,
            typed_applicability_authority=typed_authority,
            concat_layout_authority=concat_authority,
            bridge_layout_authority=bridge_authority,
            array_element_authority=array_authority,
            driver_contract_authority=driver_authority,
            connection_provenance_authority=connection_authority,
            top_modules=tracer.list_top_modules())
        snapshot_bytes = Path(saved_path).stat().st_size

        if json_output:
            print(json.dumps({
                "ok": True, "tag": tag, "path": str(saved_path),
                "files": len(files),
                "node_count": graph_data["node_count"],
                "edge_count": graph_data["edge_count"],
                "edge_record_count": graph_data.get("edge_record_count", 0),
                "snapshot_bytes": snapshot_bytes,
                "elaboration_errors": len(elaboration_errors),
                "failed_files": [str(f) for f in (failed_files or [])],
                **({"ignored_path": ignored_path} if ignored_path else {}),
            }, indent=2 if pretty else None, ensure_ascii=False))
            return

        if ignored_path:
            print(f"Warning: PATH {ignored_path} ignored because --filelist was given",
                  file=sys.stderr)
        print(f"✅ Snapshot saved: {tag}")
        print(f"   Path: {saved_path}")
        print(f"   Files: {len(files)}")
        print(f"   Nodes: {graph_data['node_count']}")
        print(f"   Edges: {graph_data['edge_count']} unique / "
          f"{graph_data.get('edge_record_count', 0)} records")
        print(f"   Size:  {snapshot_bytes / 1024 / 1024:.2f} MB")
        if elaboration_errors:
            n_errors = len(elaboration_errors)
            n_files = len(failed_files)
            print(f"   ⚠️  Elaboration: {n_errors} error(s) in {n_files} file(s)")
            from collections import Counter
            code_counts = Counter(e["code"] for e in elaboration_errors)
            for code, cnt in code_counts.most_common(5):
                print(f"      {code}: {cnt}")
            if len(code_counts) > 5:
                print(f"      ... and {len(code_counts) - 5} more error types")
            if failed_files:
                shown = ", ".join(Path(f).name for f in failed_files[:5])
                more = f", ... +{len(failed_files) - 5}" if len(failed_files) > 5 else ""
                print(f"      Failed files: {shown}{more}")

    except typer.Exit:
        raise
    except Exception as e:
        _emit_save_error("E_INVALID_REQUEST", str(e), json_output, pretty)


def _edge_count_text(info: dict) -> str:
    canonical = info.get("edge_count", 0)
    raw = info.get("edge_record_count", 0)
    return f"{canonical}/{raw}" if raw else f"{canonical}/?"


@snapshot_app.command("list")
def list_cmd(
    tag: str = typer.Argument(None, help="[iter_262] 给 tag → 显示该快照详情 (原 snapshot show); 省略 → 列出全部"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output as JSON"),
):
    """List all snapshots (gives one tag → that snapshot's details)

    [iter_231] 函数改名 `list_cmd` —— 模块级 `def list(...)` 会**遮蔽 builtin list**,
    导致本模块内所有 `list(...)` 调用都去执行这个命令 (实测: `snapshot save --json`
    打印 4956 行快照表; `snapshot save --filelist` 的 `list(sources.keys())` 也中招,
    静默拿到 None)。命令名仍是 `list` (显式 command("list"))。
    """
    manager = SnapshotManager()

    # [iter_262] 合并原 `snapshot show`: 给了 tag 就是"列表的特例 (一个元素)"
    if tag is not None:
        _emit_snapshot_detail(manager, tag, json_output)
        return

    tags = manager.list_tags()
    # [iter_239 1b] 旧位置提示 (只提示, **不读取** —— 不做 silent fallback)
    from sv_query.trace.core.snapshot_manager import LEGACY_SNAPSHOT_DIR
    _legacy = Path(LEGACY_SNAPSHOT_DIR)
    if not tags and _legacy.is_dir() and any(_legacy.glob("*.json")):
        print(f"💡 当前目录 ({manager.base_dir}) 无快照, 但旧位置 {LEGACY_SNAPSHOT_DIR}/ 有 "
              f"{len(list(_legacy.glob('*.json')))} 个 (iter_239 起默认不再写项目目录)。",
              file=sys.stderr)
        print(f"   要使用旧快照: SVQ_SNAPSHOT_DIR={LEGACY_SNAPSHOT_DIR} sv_query snapshot list",
              file=sys.stderr)
    snapshots = manager.list_summary()

    if json_output:
        print(json.dumps(snapshots, indent=2))
    else:
        if not snapshots:
            print("No snapshots found. Run: sv_query snapshot save <file> -t <tag>")
            return
        print(f"Found {len(snapshots)} snapshots:\n")
        print(f"{'Tag':<20} {'Created':<25} {'Nodes':<8} "
              f"{'Edges(u/r)':<12} Files")
        print("-" * 100)
        for s in snapshots:
            created = s.get("created_at", "")[:19]
            if s.get("error"):
                print(f"{s['tag']:<20} {'! invalid':<25} {0:<8} {0:<8} {s['error']}")
                continue
            files = ", ".join([Path(f).name for f in s.get("files", [])[:3]])
            if len(s.get("files", [])) > 3:
                files += f" +{len(s['files']) - 3} more"
            print(f"{s['tag']:<20} {created:<25} {s['node_count']:<8} "
                  f"{_edge_count_text(s):<12} {files}")


def _emit_snapshot_detail(manager, tag: str, json_output: bool) -> None:
    """[iter_262] 单个快照详情 (原 `snapshot show` 的实现, 由 `snapshot list TAG` 分派)。"""
    try:
        require_snapshot(manager, tag)
    except _SnapshotNotFoundError:
        if json_output:
            print(json.dumps({"ok": False, "tag": tag,
                              "error": "snapshot not found",
                              "error_code": "E_SNAPSHOT_NOT_FOUND",
                              **recovery_for("E_SNAPSHOT_NOT_FOUND")},
                             indent=2))
        else:
            print(f"Snapshot not found: {tag}")
        raise typer.Exit(code=1) from None
    except ValueError as exc:
        logger.debug("corrupt snapshot %s; show() surfaces the error: %s", tag, exc)
    info = manager.show(tag)
    if not info:
        if json_output:
            print(json.dumps({"ok": False, "tag": tag,
                              "error": "snapshot not found",
                              "error_code": "E_SNAPSHOT_NOT_FOUND",
                              **recovery_for("E_SNAPSHOT_NOT_FOUND")},
                             indent=2))
        else:
            print(f"Snapshot not found: {tag}")
        raise typer.Exit(code=1)

    if info.get("error"):
        if json_output:
            info.setdefault("error_code", "E_INVALID_REQUEST")
            print(json.dumps(info, indent=2))
        else:
            print(f"Snapshot invalid: {tag}: {info['error']}")
        raise typer.Exit(code=1)

    if info.get("tag_mismatch"):
        print(f"Warning: filename tag {tag!r} != body tag {info['tag_mismatch']!r}",
              file=__import__("sys").stderr)

    if json_output:
        print(json.dumps(info, indent=2))
    else:
        print(f"Tag: {tag}")
        print(f"Created: {info.get('created_at', '')}")
        print(f"Git commit: {info.get('git_commit', 'N/A')}")
        print(f"Files: {len(info.get('files', []))}")
        for f in info.get("files", []):
            print(f"  - {f}")
        print(f"Nodes: {info['node_count']}")
        raw = info.get('edge_record_count', 0)
        print(f"Edges: {info['edge_count']} unique / {raw} records" if raw
              else f"Edges: {info['edge_count']} unique / unknown records")
        if info.get("elaboration_errors"):
            print(f"\nElaboration errors: {len(info['elaboration_errors'])}")


def _delete_json_guard(tag: str, force: bool, json_output: bool,
                       pretty: bool) -> None:
    if force or not json_output:
        return
    print(json.dumps({"ok": False, "tag": tag, "deleted": False,
                      "error": "--force is required with --json",
                      "error_code": "E_INVALID_REQUEST"},
                     indent=2 if pretty else None, ensure_ascii=False))
    raise typer.Exit(code=1)


@snapshot_app.command()
def delete(
    tag: str = typer.Argument(..., help="Snapshot tag"),
    force: bool = typer.Option(False, "--force", "-f", help="Force delete without confirmation"),
    json_output: bool = typer.Option(False, "--json", "-j", help="[iter_231] Output JSON (core 契约)"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="[JSON] Pretty-print"),
):
    """Delete a snapshot"""
    manager = SnapshotManager()
    try:
        require_snapshot(manager, tag)
    except _SnapshotNotFoundError:
        if json_output:
            print(json.dumps({"ok": False, "tag": tag, "deleted": False,
                              "error": "snapshot not found",
                              "error_code": "E_SNAPSHOT_NOT_FOUND",
                              **recovery_for("E_SNAPSHOT_NOT_FOUND")},
                             indent=2 if pretty else None, ensure_ascii=False))
            raise typer.Exit(code=1) from None
        print(f"Snapshot not found: {tag}")
        raise typer.Exit(code=1) from None
    except ValueError as exc:
        logger.debug("corrupt snapshot %s still exists and can be deleted: %s",
                     tag, exc)
    _delete_json_guard(tag, force, json_output, pretty)
    if not force:
        confirm = input(f"Delete snapshot '{tag}'? [y/N]: ")
        if confirm.lower() != "y":
            if json_output:
                print(json.dumps({"ok": True, "tag": tag, "deleted": False,
                                  "cancelled": True},
                                 indent=2 if pretty else None, ensure_ascii=False))
                return
            print("Cancelled")
            return
    manager.delete(tag)
    if json_output:
        print(json.dumps({"ok": True, "tag": tag, "deleted": True},
                         indent=2 if pretty else None, ensure_ascii=False))
        return
    print(f"✅ Deleted: {tag}")


def _looks_like_file(arg: str) -> bool:
    """[iter_260] 判断参数是文件路径还是快照 tag。"""
    try:
        if Path(arg).exists():
            return True
    except OSError as e:      # 路径过长/非法字符: 当作 tag
        logger.debug("路径判断失败 (%s): %s", arg, e)
    return arg.endswith((".sv", ".v", ".svh"))


def _snapshot_compare_error(tag: str, json_output: bool, pretty: bool) -> None:
    if json_output:
        print(json.dumps({"ok": False, "command": "snapshot_compare",
                          "error": f"Snapshot not found: {tag}",
                          "error_code": "E_SNAPSHOT_NOT_FOUND",
                          **recovery_for("E_SNAPSHOT_NOT_FOUND")},
                         indent=2 if pretty else None, ensure_ascii=False))
    else:
        print(f"Snapshot not found: {tag}")
    raise typer.Exit(code=1)


@snapshot_app.command()
def compare(
    tag1: str = typer.Argument(..., help="快照 tag, 或 SV 文件路径 (两个都是文件时走文件模式)"),
    tag2: str = typer.Argument(..., help="第二个快照 tag / SV 文件路径"),
    top: int = typer.Option(20, "--top", "-n", help="Number of top changes to show"),
    signal: str = typer.Option(None, "--signal", "-s", help="[文件模式] 只分析该信号的可达性差异"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Output JSON format"),
    pretty: bool = typer.Option(False, "--pretty", "-p", help="Pretty-print JSON"),
    show_edges: bool = typer.Option(False, "--show-edges/--no-show-edges", help="Show edge-level diff details (default OFF, 跟旧行为兼容)"),
):
    """比较两个快照, 或两个 SV 文件 (iter_260 合并原 `diff compare`)。

    - 两个参数都是**已存在的文件** (或 .sv/.v/.svh 结尾) → 编译成图后做健康度/可达性 diff
    - 否则按**快照 tag** 比较
    """
    # [iter_260] 文件模式: 原 `diff compare` 并入本命令
    if _looks_like_file(tag1) and _looks_like_file(tag2):
        from sv_query.cli.core.state.diff import compare_files
        compare_files(tag1, tag2, signal, json_output, pretty)
        return

    manager = SnapshotManager()
    try:
        snap1 = require_snapshot(manager, tag1)
    except _SnapshotNotFoundError:
        _snapshot_compare_error(tag1, json_output, pretty)
    try:
        snap2 = require_snapshot(manager, tag2)
    except _SnapshotNotFoundError:
        _snapshot_compare_error(tag2, json_output, pretty)

    # [FIX 2026-06-12] 直接用 SnapshotManager.compare (内置逻辑)
    result = manager.compare(tag1, tag2) or {}
    # [FIX 2026-06-12] 显示 node_count 差 (向后兼容 simple compare)
    if snap1 and snap2:
        nc1 = snap1.get("node_count", 0)
        nc2 = snap2.get("node_count", 0)
        result.setdefault("node_count_1", nc1)
        result.setdefault("node_count_2", nc2)
        result.setdefault("node_diff", nc2 - nc1)

    if json_output:
        print(json.dumps(result, indent=2 if pretty else None))
    else:
        if "error" in result:
            print(f"Error: {result['error']}")
            return

        print(f"=== Snapshot Compare: {tag1} vs {tag2} ===\n")
        if "stable_core" in result:
            print(f"Stable core ({result.get('stable_core_count', '?')} nodes):")
            stable = result["stable_core"]
            shown = ", ".join(stable[:5])
            more = f"... ({len(stable) - 5} more)" if len(stable) > 5 else ""
            print(f"  {shown}{more}")
        if "added_nodes" in result:
            nodes_list = result["added_nodes"][:top]
            suffix = f"... ({len(result['added_nodes']) - top} more)" if len(result["added_nodes"]) > top else ""
            print(f"\n  Added nodes ({len(result['added_nodes'])}): {', '.join(nodes_list)}{suffix}")
        if "removed_nodes" in result:
            nodes_list = result["removed_nodes"][:top]
            suffix = f"... ({len(result['removed_nodes']) - top} more)" if len(result["removed_nodes"]) > top else ""
            print(f"  Removed nodes ({len(result['removed_nodes'])}): {', '.join(nodes_list)}{suffix}")
        if "added_edges" in result:
            edges = result["added_edges"]
            print(f"\n  Added edges: {len(edges)}")
            if show_edges:
                for edge in edges[:top]:
                    try:
                        if len(edge) >= 2:
                            print(f"    + {edge[0]} → {edge[1]}")
                    except TypeError as e:
                        logger.warning("%s: 忽略 TypeError: %s", __name__, e)
                if len(edges) > top:
                    print(f"    ... ({len(edges) - top} more)")
        if "removed_edges" in result:
            edges = result["removed_edges"]
            print(f"  Removed edges: {len(edges)}")
            if show_edges:
                for edge in edges[:top]:
                    try:
                        if len(edge) >= 2:
                            print(f"    - {edge[0]} → {edge[1]}")
                    except TypeError as e:
                        logger.warning("%s: 忽略 TypeError: %s", __name__, e)
                if len(edges) > top:
                    print(f"    ... ({len(edges) - top} more)")

        # 兼容性输出
        if "coupling_level" in result:
            print(f"\n  Coupling level: {result['coupling_level']}")
