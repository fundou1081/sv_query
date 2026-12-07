# P208.1 — scalar bit-select width fix (P1 candidate, reworked)

## Repro

```systemverilog
module sub(input logic [7:0] a, output logic [7:0] y, output logic z);
  assign y = a;
  assign z = a[0];
endmodule
module top(input logic [7:0] a, output logic [7:0] y, output logic z);
  sub u(.a(a), .y(y), .z(z));
endmodule
```

Before: `top.u.a[0].width=[1,0]` (two bits), `drivers top.u.z` precision bus,
driver width 2.

## Root cause

Driver extraction seeds unknown scalar/select nodes with the legacy `(1,0)`
fallback; `(1,0)` is a real 2-bit range under `WIDTH_CONVENTION`, not a scalar
sentinel. The previous broad normalizer was rejected in review because it also
rewrote unpacked array-port elements and multi-dimensional packed selects.

## Fix

1. `BitSelectHit.element_width` carries the pyslang **result type** bit width
   for `ElementSelect`.
2. `create_hierarchical_bit_nodes` sets `width=(0,0)` only when that semantic
   result width is exactly 1. Arrays of vectors keep element width; 2-D packed
   `p[1]` keeps its real width.
3. `_fix_array_element_widths` always uses the parent array element width and
   clears packed `bit_range` on unpacked array elements.
4. `node_precision` reports an unpacked array element as `bus`, never a packed
   bit, even if its index looks like a bit suffix.
5. `query_precision` treats a known whole scalar as bit, but not an unpacked
   array (`is_array`) or array element.
6. `GRAPH_SEMANTICS_VERSION` 44 -> 45 invalidates pre-fix warm caches; a
   two-run warm-cache regression test checks the normalized width.

## Validation

```text
7 tests: scalar port, array element, 2-D packed, whole array, warm cache,
         packed vector, driver precision
top.u.a[0]=[0,0]; drivers top.u.z bit/width1
top.a[1]/top.u.a[1]=[7,0]; driver widths 8
top.p[1]=[1,0]; driver width 2
top.mem (unpacked array) precision bus
full gate: see TESTING/INDEX (canonical count after this change)
```

Graph baseline changes are only width/bit_range normalization on the affected
bit-select nodes; no edges/nodes added or removed.

Status: **P1 fixed; re-audit PASS WITH CAVEATS at bcfd9d50**. The three
prior P1s are closed. Remaining P2s (non-blocking):

1. Wider 2-D packed subarrays (`logic [1:0][7:0] p; p[1]`) still use the old
   `(1,0)` fallback; pre-existing, not introduced here; the new test covers the
   2-bit case. Tracked separately.
2. Element-select scalar nodes have `bit_range/parent_*` null; traversal has an
   explicit fallback, so bit answers are unchanged.
3. The warm-cache regression checks the second run's width but not a cache-hit
   status field; a manual v44->v45 hydration probe passed.
4. The review artifact is registered in `docs/INDEX.md`.
