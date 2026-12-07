# P208.1 — scalar bit-select width fix (P1 candidate)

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

Before:

```text
top.u.a[0].width = [1,0]   # 2-bit under canonical convention
drivers top.u.z: precision=bus, driver width=2
```

## Root cause

Driver extraction seeds unknown scalar/select nodes with the legacy `(1,0)`
fallback; `(1,0)` is a real 2-bit range under `WIDTH_CONVENTION`, not a scalar
sentinel. The bit-node pass only normalized `RangeSelect`, so a packed
`ElementSelect` child (e.g. `top.u.a[0]`) kept the fallback.

## Fix

`normalize_scalar_bit_widths(ctx)` runs after bit-bridge synthesis:

- only nodes with width `(1,0)`, a trailing single-bit select, and a known
  non-array parent are considered;
- set `width=(0,0)`, `bit_range="[k]"`, `parent_bit_start/end=k`;
- unpacked array elements (`parent.extra.is_array`) keep element width.

`query_precision` also treats a known scalar node (`width[0]==width[1]`) as a
bit query; previously a scalar whole-signal query was reported as `bus`.

## Validation

```text
test_p208_1_scalar_bit_width.py: 3 passed
top.u.a[0] = [0,0]; drivers top.u.z precision=bit, width=1
array element top.mem[1] remains [7,0]
2-bit vector whole query remains bus, a[0] is scalar
full gate: 3714 passed / 0 failed / 126 deferred
```

Graph baselines changed intentionally only in widths/bit_range:

```text
generate_forms: 8 nodes  top.din[0..3] width [1,0] -> [0,0], bit_range -> [k]
scheduler_minimal: 2 nodes Scheduler_minimal.s0_reg[0] same
```

Status: **P1 candidate, pending independent review**.
