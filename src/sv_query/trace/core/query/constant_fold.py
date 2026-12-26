"""Shared constant-fold / bit-projection authority (P224 Authority A).

Neutral core query helper (no CLI imports).  Owns:

* constant truth of a full condition expression / conjunction (4-state safe:
  only provably ``0``/``1`` literals fold; ``x``/``z``/signals stay unknown);
* constant truth of an expression-IR condition;
* scalar-bit target projection bit index and canonical scalar-bit check;
* the query-local CONST node resolver (never mutates the graph).
"""
from __future__ import annotations

from .bit_algebra import parse_const_token


def _is_ws(ch: str) -> bool:
    return ch == " " or ch == "\t" or ch == "\r" or ch == "\n"


def _trim(value: str) -> str:
    start = 0
    end = len(value)
    while start < end and _is_ws(value[start]):
        start += 1
    while end > start and _is_ws(value[end - 1]):
        end -= 1
    return value[start:end]


def const_atom_truth(text: str) -> bool | None:
    """Truth of a provably full-width constant literal atom, else ``None``."""
    tok = _trim(text or "")
    if tok == "1":
        return True
    if tok == "0":
        return False
    parsed = parse_const_token(tok)
    if parsed is None:
        return None
    value, width, _signed = parsed
    if width == 1:
        return bool(value & 1)
    if value == 0:
        return False
    if width > 0 and value == (1 << width) - 1:
        return True
    return None


def _token_punctuation(value: str, i: int):
    ch = value[i]
    pair = value[i:i + 2]
    if pair == "&&":
        return ("op", "&&"), i + 2
    if pair == "||":
        return ("op", "||"), i + 2
    if ch == "!" and pair != "!=":
        return ("not", "!"), i + 1
    if ch == "(":
        return ("lp", "("), i + 1
    if ch == ")":
        return ("rp", ")"), i + 1
    return None, i


def _is_atom_break(value: str, i: int) -> bool:
    ch = value[i]
    pair = value[i:i + 2]
    return (ch == "(" or ch == ")" or pair == "&&" or pair == "||"
            or (ch == "!" and pair != "!="))


def _atom_end(value: str, i: int) -> int:
    n = len(value)
    while i < n and not _is_atom_break(value, i):
        i += 1
    return i


def _tokenize(value: str) -> list[tuple[str, str]]:
    toks: list[tuple[str, str]] = []
    i = 0
    n = len(value)
    while i < n:
        if _is_ws(value[i]):
            i += 1
            continue
        token, next_i = _token_punctuation(value, i)
        if token is not None:
            toks.append(token)
            i = next_i
            continue
        end = _atom_end(value, i)
        atom = _trim(value[i:end])
        if atom:
            toks.append(("atom", atom))
        i = end if end > i else i + 1
    return toks


class _ConstParseError(ValueError):
    pass


class _ConstParser:
    def __init__(self, text: str):
        self.toks = _tokenize(text)
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def parse(self):
        if not self.toks:
            raise _ConstParseError("empty condition")
        node = self.parse_or()
        if self.i != len(self.toks):
            raise _ConstParseError("unexpected trailing token")
        return node

    def parse_or(self):
        parts = [self.parse_and()]
        while self.peek() == ("op", "||"):
            self.take()
            parts.append(self.parse_and())
        return parts[0] if len(parts) == 1 else ("or", parts)

    def parse_and(self):
        parts = [self.parse_unary()]
        while self.peek() == ("op", "&&"):
            self.take()
            parts.append(self.parse_unary())
        return parts[0] if len(parts) == 1 else ("and", parts)

    def parse_unary(self):
        kind = self.peek()[0]
        if kind == "not":
            self.take()
            return ("not", self.parse_unary())
        if kind == "lp":
            self.take()
            node = self.parse_or()
            if self.peek()[0] != "rp":
                raise _ConstParseError("missing )")
            self.take()
            return node
        if kind == "atom":
            return ("atom", self.take()[1])
        raise _ConstParseError("unexpected token")


def _eval_node(node) -> bool | None:
    kind = node[0]
    if kind == "atom":
        return const_atom_truth(node[1])
    if kind == "not":
        inner = _eval_node(node[1])
        return None if inner is None else not inner
    truths = [_eval_node(child) for child in node[1]]
    if kind == "and":
        if any(t is False for t in truths):
            return False
        if all(t is True for t in truths):
            return True
        return None
    if kind == "or":
        if any(t is True for t in truths):
            return True
        if all(t is False for t in truths):
            return False
        return None
    return None


def constant_condition_truth(text: str) -> bool | None:
    """Evaluate a condition only when the **whole** text is provably constant."""
    if not _trim(text or ""):
        return None
    try:
        ast = _ConstParser(text).parse()
    except _ConstParseError:
        return None
    return _eval_node(ast)


def constant_conjunction_truth(elements) -> bool | None:
    """All-elements conjunction rule.

    ``False`` if any element is provably false; ``True`` only if every element
    is provably true; otherwise ``None`` (conservative).  Never a prefix rule.
    """
    items = [str(e) for e in (elements or ()) if _trim(str(e))]
    if not items:
        return None
    truths = [constant_condition_truth(e) for e in items]
    if any(t is False for t in truths):
        return False
    if all(t is True for t in truths):
        return True
    return None


def _edge_condition_parts(edge):
    chain = [_trim(str(c)) for c in (
        getattr(edge, "condition_chain", ()) or ())]
    condition = _trim(str(getattr(edge, "condition", "") or ""))
    elements = [c for c in chain if c]
    if not elements and condition:
        elements = [condition]
    return elements, condition, chain


def edge_condition_truth(edge) -> bool | None:
    """Constant truth of a conditional edge's full condition conjunction."""
    if edge is None:
        return None
    elements, condition, chain = _edge_condition_parts(edge)
    if not elements:
        return None
    result = constant_conjunction_truth(elements)
    if result is False:
        return False
    if condition:
        whole = constant_condition_truth(condition)
        if whole is False:
            return False
        if (whole is True and len(elements) == 1
                and chain == [condition]):
            return True
    return result


def _truth_literal(expr):
    return const_atom_truth(getattr(expr, "literal", ""))


def _truth_first_child(expr):
    children = getattr(expr, "children", ())
    return constant_expr_truth(children[0]) if children else None


def _truth_not(expr):
    inner = _truth_first_child(expr)
    return None if inner is None else not inner


def _child_truths(expr):
    return [constant_expr_truth(c)
            for c in getattr(expr, "children", ())]


def _truth_and(expr):
    truths = _child_truths(expr)
    if any(t is False for t in truths):
        return False
    return True if truths and all(t is True for t in truths) else None


def _truth_or(expr):
    truths = _child_truths(expr)
    if any(t is True for t in truths):
        return True
    return False if truths and all(t is False for t in truths) else None


_EXPR_TRUTH_HANDLERS = {
    "Literal": _truth_literal,
    "Cast": _truth_first_child,
    "Paren": _truth_first_child,
    "Not": _truth_not,
    "And": _truth_and,
    "Or": _truth_or,
}


def constant_expr_truth(expr) -> bool | None:
    """Constant truth of an expression-IR condition (4-state safe)."""
    if expr is None:
        return None
    handler = _EXPR_TRUTH_HANDLERS.get(getattr(expr, "op", ""))
    return handler(expr) if handler is not None else None


def is_constant_id(token: str) -> bool:
    return parse_const_token(token or "") is not None


def constant_node(graph, token: str):
    """Resolve a literal token to the graph node or a query-local CONST node."""
    node = graph.get_node(token) if graph is not None else None
    if node is not None:
        return node
    from ..graph.models import NodeKind, TraceNode
    return TraceNode(id=token, name=token, module="", kind=NodeKind.CONST,
                     width=(0, 0))


def target_bit_for_projection(graph, node_id: str) -> int | None:
    """Bit index to project into for queries on ``node_id``.

    Explicit metadata bit index first; a scalar whole 1-bit node (precision
    ``bit``, no parent bit metadata) projects at bit 0; a bus stays ``None``.
    """
    if graph is None or node_id is None:
        return None
    from .query_provenance import classify_node, semantic_bit_index
    idx = semantic_bit_index(graph, node_id)
    if idx is not None:
        return idx
    node = graph.get_node(node_id)
    if node is None:
        return None
    if getattr(node, "parent_bit_start", None) is not None:
        return None
    if classify_node(graph, node).precision == "bit":
        return 0
    return None


def is_scalar_whole_bit(graph, node_id: str) -> bool:
    """True for a 1-bit whole node with no explicit parent bit metadata."""
    if graph is None or node_id is None:
        return False
    from .query_provenance import classify_node, semantic_bit_index
    if semantic_bit_index(graph, node_id) is not None:
        return False
    node = graph.get_node(node_id)
    if node is None:
        return False
    if getattr(node, "parent_bit_start", None) is not None:
        return False
    if getattr(node, "parent", None) is not None:
        return False
    return classify_node(graph, node).precision == "bit"
