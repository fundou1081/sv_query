# P202-A4 — instance output connection scope

Reproduced the reported Ibex-shaped failure on a minimal fixture:

```systemverilog
module top(output logic [7:0] fetch_rdata);
  generate if (1'b1) begin : gen
    sub u_sub(.rdata_o(fetch_rdata));
  end endgenerate
endmodule
```

Before: `drivers top.fetch_rdata` returned 0, and the graph had a phantom
`top.gen.fetch_rdata` node plus the `CONNECTION` edge
`top.gen.u_sub.rdata_o -> top.gen.fetch_rdata`.

After: the connection targets `top.fetch_rdata`; `drivers top.fetch_rdata`
returns `top.gen.u_sub.rdata_o`; no `top.gen.fetch_rdata` node. Generate-local
nets (including part-select connections) keep their generate scope.

Implementation: `connection_extractor._resolve_signal_scope` uses the actual
declaring scope; only generate-local names (or part-select bases declared
locally) stay under the generate block. Graph semantics bumped to 41 (nested/instance-array scope fixes).

Regression: `sim/tests/unit/test_p202_connection_scope.py` (9 tests: if/for/nested/instance-array/site/same-name/gen-label/outer-local); existing
`test_nested_generate_instance.py` remains green. Known residual: instance array named like its containing generate block.
