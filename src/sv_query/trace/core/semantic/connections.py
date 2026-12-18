# connections.py — SemanticAdapter 的 connections 域 mixin (iter_176 分域搬迁)
#
# 方法名/签名与原 SemanticAdapter 完全一致 (API 面冻结测试锁定);
# `self` 即 SemanticAdapter 实例 (状态: _root/_compiler/_target_module/
# _fixed_names/_genvar_context/_spec_members 等), 无独立状态。
"""connections 域: 实例连接/表达式→信号名/索引求值"""
import logging
from typing import Callable, Iterator

import pyslang
from pyslang import ast as _past

from ..._safe import _safe_attr, _safe_str, clean_name, safe_attr, safe_str
from ..ast_utils import is_syntax_list, iter_syntax_list

logger = logging.getLogger(__name__)


class ConnectionsMixin:
    """connections 域方法集 (mixin — 由 SemanticAdapter 组合)"""

    def _eval_select_index(self, sel, gidx: int | None) -> int | None:
        """[iter_109] 位选/元素选索引求值 (generate-for 连接表达式).

        支持: Literal (常量) / Conversion (解包) / NamedValue (generate entry 内
        视为 loop var → gidx) / BinaryOp (+/- 折叠). 求不出返回 None (调用方
        落 '?' 占位, 不静默丢连接).
        """
        if sel is None:
            return None
        k = getattr(sel, "kind", None)
        K = _past.ExpressionKind
        try:
            if k == K.IntegerLiteral:
                # pyslang IntegerLiteral: str() 是类名, 数值在 .value (SVInt)
                _v = getattr(sel, "value", None)
                if _v is not None:
                    try:
                        return int(str(_v))
                    except (ValueError, TypeError):
                        return None
                try:
                    return int(str(sel))
                except (ValueError, TypeError):
                    return None
            if k == K.Conversion:
                for _a in ("operand", "value", "inner", "expr"):
                    _v = getattr(sel, _a, None)
                    if _v is not None:
                        return self._eval_select_index(_v, gidx)
                return None
            if k == K.NamedValue:
                # generate entry 内 NamedValue selector 视为 loop var → gidx
                return gidx
            if k == K.BinaryOp:
                l = self._eval_select_index(getattr(sel, "left", None), gidx)
                r = self._eval_select_index(getattr(sel, "right", None), gidx)
                if l is None or r is None:
                    return None
                op = getattr(sel, "op", None)
                if op == _past.BinaryOperator.Add:
                    return l + r
                if op == _past.BinaryOperator.Subtract:
                    return l - r
                if op == _past.BinaryOperator.Multiply:
                    return l * r
            return None
        except Exception:
            return None



    def _conn_expr_to_signal(self, expr, instance) -> str | None:
        """[iter_109] 解开实例端口连接表达式 → 信号名 (含数组元素/位选).

        处理: NamedValue (直接信号名) / ElementSelect·RangeSelect (base[sel]).
        ElementSelect 的 selector 若是 genvar NamedValue ('i'), 用实例 hp 的
        generate entry 索引替换 (arr[i] → arr[2]); 非 genvar/无法解析 → '?' 占位
        (保持图节点存在, 不静默丢连接).
        """
        if expr is None:
            return None
        k = getattr(expr, "kind", None)
        K = _past.ExpressionKind
        try:
            if k == K.RangeSelect:
                # [iter_119] semantic RangeSelectExpression: left/right 在 expr 上
                # (无 .selector), selectionKind 区分 +: (IndexedUp) / -: (IndexedDown)
                # / 普通 [msb:lsb] (Simple). iter_118 S2 四级嵌套 .a(a[i*4+:4]) /
                # .y(y[j*2+:2]) 因此恒 '?' 占位 — 逐界 _eval_select_index 求值,
                # +:/ -: 换算成 [hi:lo] (msb:lsb) 命名。
                val = getattr(expr, "value", None)
                base = None
                if val is not None and hasattr(val, "symbol") and val.symbol is not None:
                    try:
                        base = str(val.symbol.name)
                    except (UnicodeDecodeError, TypeError):
                        base = None
                if base is None:
                    base = self._conn_expr_to_signal(val, instance)
                if base is None:
                    return None
                _gi = self._genvar_index_from_hp(instance)
                a = self._eval_select_index(getattr(expr, "left", None), _gi)
                b = self._eval_select_index(getattr(expr, "right", None), _gi)
                if a is None or b is None:
                    return f"{base}[?]"
                selkind = getattr(expr, "selectionKind", None)
                if selkind == _past.RangeSelectionKind.IndexedUp:
                    # [base+:width] → 位 [base+width-1 : base]
                    hi, lo = a + b - 1, a
                elif selkind == _past.RangeSelectionKind.IndexedDown:
                    # [base-:width] → 位 [base : base-width+1]
                    hi, lo = a, a - b + 1
                else:
                    hi, lo = max(a, b), min(a, b)
                return f"{base}[{hi}:{lo}]"
            if k == K.ElementSelect:
                val = getattr(expr, "value", None)
                sel = getattr(expr, "selector", None)
                # base: value 的 symbol 名 (也可能是嵌套 select → 递归)
                base = None
                if val is not None and hasattr(val, "symbol") and val.symbol is not None:
                    try:
                        base = str(val.symbol.name)
                    except (UnicodeDecodeError, TypeError):
                        base = None
                if base is None:
                    base = self._conn_expr_to_signal(val, instance)
                if base is None:
                    return None
                # selector → 索引文本 (支持 genvar i / i±k / 常量; 解析失败 → '?')
                idx = "?"
                if sel is not None:
                    _gi = self._genvar_index_from_hp(instance)
                    _val = self._eval_select_index(sel, _gi)
                    if _val is not None:
                        idx = str(_val)
                return f"{base}[{idx}]"
            # NamedValue: 直接信号名
            if k in (K.NamedValue, K.ArbitrarySymbol):
                if hasattr(expr, "symbol") and expr.symbol is not None:
                    try:
                        return str(expr.symbol.name)
                    except (UnicodeDecodeError, TypeError):
                        return None
            return None
        except Exception:
            return None



    def get_instance_port_connections(self, instance) -> list:
        """P215.4e M1: structured connection descriptors (single producer).

        Returns every port connection descriptor in declaration order,
        including unconnected and unresolved relations.  This is the sole
        authority; ``get_instance_connection`` delegates to it.
        """
        from .connection_provenance import describe_port_connection
        from .port_direction import port_direction

        inst_sym = getattr(instance, "_symbol", instance)
        gen_index = self._genvar_index_from_hp(instance)

        def _eval(sel):
            return self._eval_select_index(sel, gen_index)

        descriptors = []
        for conn in getattr(inst_sym, "portConnections", ()) or ():
            port = getattr(conn, "port", None)
            iface_def = getattr(port, "interfaceDef", None) if port is not None else None
            if iface_def is not None:
                descriptors.append(_interface_descriptor(
                    describe_port_connection, conn, port, iface_def, _eval))
                continue
            descriptors.append(describe_port_connection(
                conn, port_direction(port), _eval, _port_bit_width(port)))
        return descriptors

    @staticmethod
    def _descriptor_legacy_pairs(desc) -> list:
        """Resolved legacy ``(port, signal)`` pairs for one descriptor."""
        port = desc.port_name
        if not port:
            return []
        builder = _LEGACY_PAIR_BUILDERS.get(desc.source_expr_kind)
        return builder(desc, port) if builder is not None else []

    def get_instance_connection(self, instance) -> list:
        """获取实例的端口连接 (D7 compatibility wrapper).

        Thin wrapper over :meth:`get_instance_port_connections`: preserves the
        old list-of-``(port, signal_name)`` shape/order for resolved legacy
        pairs; omits unconnected/unresolved descriptors and never emits a
        synthetic ``base[?]``.

        Returns:
            [(port_name, signal_name), ...]
        """
        connections = []
        for desc in self.get_instance_port_connections(instance):
            connections.extend(self._descriptor_legacy_pairs(desc))
        return connections

    # =========================================================================
    # 端口相关
    # =========================================================================



    def get_signal_name(self, signal) -> str:
        """获取信号名称

        DataDeclaration: signal.declarators[0].name.value
        VariableSymbol: signal.name
        """
        # Handle DataDeclaration (syntax tree)
        if hasattr(signal, "declarators"):
            decls = signal.declarators
            if hasattr(decls, "__iter__") and not isinstance(decls, str):
                decl_list = list(decls)
                if decl_list:
                    first_decl = decl_list[0]
                    name = _safe_attr(first_decl, "name", None)
                    if name:
                        # [Bug-fix 2026-06-13] safe_str() 防 binary garbage
                        return _safe_str(name)
                    # [Bug-fix 2026-06-25] name is None (declarator name 解析失败),
                    # 返 f-string 避免 'cannot access local variable' UnboundLocalError.
                    # Vortex.sv 触发 (partial AST).
                    loc = getattr(first_decl, "location", None)
                    if loc is not None:
                        return f"<id@{getattr(loc, 'line', '?')}:{getattr(loc, 'column', '?')}>"
                    return "<id:unknown>"
                # decl_list 为空 (e.g. empty struct)
                return "<id:empty-decl>"
            elif hasattr(decls, "name"):
                try:
                    return str(decls.name)
                except (UnicodeDecodeError, TypeError):
                    return "<id:non-utf8>"

        # Handle VariableSymbol (semantic AST)
        if hasattr(signal, "name"):
            try:
                return str(signal.name)
            except (UnicodeDecodeError, TypeError):
                return "<id:non-utf8>"
        return "unknown"


def _port_bit_width(port) -> int | None:
    try:
        bit_width = getattr(getattr(port, "type", None), "bitWidth", None)
    except Exception:
        return None
    return bit_width if isinstance(bit_width, int) and bit_width > 0 else None


def _interface_descriptor(describe, conn, port, iface_def, evaluate):
    desc = describe(conn, "interface", evaluate, None)
    desc.direction = "interface"
    desc.source_expr_kind = "interface"
    try:
        desc.interface_name = str(getattr(iface_def, "name", "") or "") or None
    except (UnicodeDecodeError, TypeError):
        desc.interface_name = None
    modport = getattr(port, "modport", None)
    desc.modport_name = str(modport) if modport is not None else None
    return desc


def _pair_signal(desc, port):
    if not desc.operands:
        return []
    return _name_pair(port, desc.operands[0].signal_name)


def _pair_element(desc, port):
    if desc.element_base is None:
        return []
    return [(port, f"{desc.element_base}[{desc.element_index}]")]


def _pair_part_select(desc, port):
    if desc.range_base is None:
        return []
    return [(port, f"{desc.range_base}[{desc.range_msb}:{desc.range_lsb}]")]


def _pair_operands(desc, port):
    return _operand_pairs(port, desc.operands) if desc.operands else []


_LEGACY_PAIR_BUILDERS = {
    "signal": _pair_signal,
    "array_element": _pair_element,
    "part_select": _pair_part_select,
    "concat": _pair_operands,
    "repeat": _pair_operands,
}


def _name_pair(port, name):
    return [(port, name)] if name else []


def _operand_pairs(port, operands) -> list:
    from .connection_provenance import OperandKind
    pairs = []
    for operand in operands:
        if not operand.signal_name:
            continue
        if operand.kind == OperandKind.SIGNAL:
            pairs.append((port, operand.signal_name))
        elif operand.kind == OperandKind.RANGE:
            pairs.append((port, f"{operand.signal_name}[{operand.msb}:{operand.lsb}]"))
    return pairs
