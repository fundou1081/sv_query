# P204.7.6 — expr_bit_mapping phase

Extracted the expression-level bit mapping methods into a mixin:

```text
src/sv_query/trace/core/query/expr_bit_mapping.py  (522 lines)
class ExprBitMapper
```

Moved:

```text
_expr_source_bits / _expr_dst_bits
_bit_base / _slice_is_ascending / _dst_ir_bit / _rel_bit
_literal_bits_at / _node_any / _const_node_bits
_concat_items / _direct_copy_op / _has_array_endpoint / _edge_expression_ir
_EXPR_PREFIX / _EXPR_SAME_INDEX / _EXPR_SHIFT
```

`SignalTracer(ExprBitMapper)` inherits these methods, so existing call sites and
tests keep the same private method names.

```text
query/signal.py  2109 -> 1609 lines
line budget       2109 -> 1609
```

Verification: bit-layout, shift-semantic, concat-IR, bit-mapping, determinism,
and connection-scope suites (24 targeted tests) pass; graph fingerprint unchanged;
full gate 3687 passed.
