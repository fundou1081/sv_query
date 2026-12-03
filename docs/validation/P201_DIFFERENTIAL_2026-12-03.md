# P201.2 differential oracle — 2026-12-03

Tool: `tools/verilator_oracle.py` (generated fixtures in a temp dir; external
RTL untouched). Verilator 5.048, `--binary --timing`.

| Case | sv_query side | Verilator side | Result |
|---|---|---|---|
| bit slice | `trace_fanin("top.y[i]")` returns `top.a[j]` / `top.b[j]` | input values `a=1010,b=0101`, output `y=01011010` | PASS (8/8 bits) |
| struct | claim `top.p2.data <- top.p1.other` verified; wrong member contradicted | `din=0x5A`, `p1.other=0xAA`, `dout=0xAA` | PASS |
| latency | dataflow `d -> q` latency 3 | q rises 3 posedges after d | PASS |

Raw report: [P201_DIFFERENTIAL.json](P201_DIFFERENTIAL.json).

Reproduce:

```bash
python3 tools/verilator_oracle.py --out docs/validation/P201_DIFFERENTIAL.json
```

This is a small differential suite, not a full RTL equivalence proof. It
covers the three claims most likely to drift silently: bit fanin, packed-struct
offset, and register latency.
