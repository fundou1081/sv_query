"""Generate-block label capture pass (moved out of graph_builder for line budget)."""
from __future__ import annotations

import logging

from pyslang import ast as _ast

from ...._safe import safe_attr

logger = logging.getLogger(__name__)


def _lhs_symbol(left_expr):
    kind = getattr(left_expr, 'kind', None)
    if kind == _ast.ExpressionKind.ElementSelect:
        base = getattr(left_expr, 'value', None) or getattr(left_expr, 'base', None)
        return getattr(base, 'symbol', None) if base is not None else None
    if kind == _ast.ExpressionKind.NamedValue:
        symbol = getattr(left_expr, 'symbol', None)
        if symbol is not None:
            return symbol
        expr = getattr(left_expr, 'expression', None)
        return getattr(expr, 'symbol', None) if expr is not None else None
    return None


def _extract_lhs_base_signal(left_expr) -> str:
    """Return the base signal short name for one LHS expression."""
    if left_expr is None:
        return ''
    symbol = _lhs_symbol(left_expr)
    if symbol is None:
        return ''
    sig_name = getattr(symbol, 'name', '') or ''
    return sig_name or str(symbol)


def _extract_lhs_constant_index(left_expr) -> int | None:
    """Return the elaborated constant index of an ``ElementSelect`` LHS."""
    if left_expr is None:
        return None
    if getattr(left_expr, 'kind', None) != _ast.ExpressionKind.ElementSelect:
        return None
    sel = getattr(left_expr, 'selector', None)
    if sel is None:
        return None
    constant = getattr(sel, 'constant', None)
    if constant is None:
        return None
    try:
        if hasattr(constant, 'integer'):
            return int(constant.integer)
        if hasattr(constant, 'value'):
            return int(constant.value)
        return int(str(constant))
    except (TypeError, ValueError):
        return None


def _record_array_signal(graph, sig_name, gb_name, const_idx, entry_idx) -> None:
    graph._gen_block_map[sig_name] = gb_name
    if const_idx is not None:
        graph._gen_iter_map[f'{sig_name}[{const_idx}]'] = entry_idx
    graph._gen_iter_map.setdefault(sig_name, entry_idx)


def _body_items(target_top):
    """Guarded ``target_top.body`` iteration (non-UTF-8 safe, empty on failure)."""
    return safe_attr(target_top, "body", ()) or ()


def _capture_generate_block_arrays(graph, target_top) -> None:
    """1st pass: GenerateBlockArray (for-loop) entries."""
    for item in _body_items(target_top):
        if getattr(item, 'kind', None) != _ast.SymbolKind.GenerateBlockArray:
            continue
        gb_name = getattr(item, 'name', '')
        entries = getattr(item, 'entries', None)
        if not gb_name or not entries:
            continue
        for entry_idx, entry in enumerate(entries):
            for sub in entry:
                if getattr(sub, 'kind', None) != _ast.SymbolKind.ContinuousAssign:
                    continue
                asg = getattr(sub, 'assignment', None)
                left = getattr(asg, 'left', None) if asg is not None else None
                sig_name = _extract_lhs_base_signal(left)
                if not sig_name:
                    continue
                const_idx = _extract_lhs_constant_index(left)
                _record_array_signal(graph, sig_name, gb_name, const_idx, entry_idx)


def _capture_generate_blocks(graph, target_top) -> None:
    """2nd pass: GenerateBlock (if/case) entries; skips inactive branches."""
    for item in _body_items(target_top):
        if getattr(item, 'kind', None) != _ast.SymbolKind.GenerateBlock:
            continue
        if getattr(item, 'isUninstantiated', False):
            continue
        gb_name = getattr(item, 'name', '')
        if gb_name:
            _record_block_assigns(graph, item, gb_name)


def _record_block_assigns(graph, item, gb_name) -> None:
    try:
        for sub in item:
            if getattr(sub, 'kind', None) != _ast.SymbolKind.ContinuousAssign:
                continue
            asg = getattr(sub, 'assignment', None)
            left = getattr(asg, 'left', None) if asg is not None else None
            sig_name = _extract_lhs_base_signal(left)
            if sig_name:
                graph._gen_block_map[sig_name] = gb_name
    except Exception as e:
        logger.warning("gen_block 映射写入失败: %s", e)


def capture_generate_block_map(graph, target_module, find_target_top):
    """Capture pyslang generate block labels into graph maps."""
    try:
        target_top = find_target_top(target_module or '')
        if target_top is None:
            return
        _capture_generate_block_arrays(graph, target_top)
        _capture_generate_blocks(graph, target_top)
        import sys
        if graph._gen_block_map:
            print(
                f"[V16.11.1] captured {len(graph._gen_block_map)} generate block labels: "
                f"{dict(list(graph._gen_block_map.items())[:5])}{'...' if len(graph._gen_block_map) > 5 else ''}",
                file=sys.stderr,
            )
    except Exception as e:
        logger.warning("_capture_generate_block_map failed: %s", e)
