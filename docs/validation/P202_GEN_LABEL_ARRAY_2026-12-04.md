# P202.6 — instance array named like its generate block

Reproduced:

```systemverilog
generate if (1'b1) begin : G
  sub G[2] (.a(a), .y(y));
end endgenerate
```

Before: instance paths were `top.G.G[0].G[0]`, connections went to
`top.G.G[0].G[0].a` / `top.G.y[*]`, and `drivers top.y` returned 0.

Fix:

- instance-array elements report their own path as `parent_module`; do not
  append the element name twice (`_array_self_parent`);
- module-path aliases include the root prefix so a generate block resolves to
  the containing module when the declared net lives there.

After:

```text
drivers top.y -> top.G.G[0].y, top.G.G[1].y
no top.G.G[0].G[0] node
```

Regression: `test_instance_array_named_like_generate_block` (+ existing 9
connection-scope tests). Graph semantics 44. Full gate: 3639 passed.
