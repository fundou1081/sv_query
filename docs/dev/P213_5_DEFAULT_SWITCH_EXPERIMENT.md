# P213.5 — default-switch experiment record

Date: 2026-12-12
Status: producer-readiness evidence; default switch not started
Parent: [GRAPH_ENDPOINT_ARCHITECTURE.md](GRAPH_ENDPOINT_ARCHITECTURE.md)

## 1. Attempt A — enable the P213.2 producer only

Command:

```bash
SVQ_TYPED_DRIVER=1 python3 -m pytest sim/tests/ -m "not opensource" -q -p no:randomly
```

Result (first run):

```text
75 failed / 3840 pass / 4 xfail / 126 deselected
```

Failure clusters: type extraction (43), struct layout (12+11+2), semantics
(3), fingerprint (1), plus a few isolated tests. The common root cause was not
endpoint semantics: graph build aborted when `resolve_expr` met a
`TypeAliasType` / packed struct / union. `_type_layout` assumed
`getBitVectorRange()` existed whenever `hasFixedRange` was true, but those
types expose `bitWidth` only. Any exception aborted the whole build, so the
test helpers returned `None` / empty graphs.

## 2. Fix — type layout fallback

`src/sv_query/trace/core/semantic/scope_resolver.py`:

```text
hasFixedRange + callable getBitVectorRange -> parse [msb:lsb]
otherwise bitWidth -> (0,0) for width 1, else (width-1, 0)
```

This is the same rule already used by `exprs_drivers.extract_data_width`, but
now in the resolver (single semantic owner). Regression test:
`test_flag_on_builds_type_alias_fixture` builds `type_taxonomy.sv` with the
producer enabled.

## 3. Attempt B — producer flag-on full suite

```text
3914 pass / 1 failed / 4 xfail / 126 deselected / 35 subtests
```

The only failure is `test_real_baseline_is_current` (`query_sha`): enabling the
producer adds endpoint fields to serialized graphs, so the fingerprint baseline
must be migrated intentionally. There are no semantic/query behavior failures.

Interpretation:

```text
P213.2 producer is functionally safe to enable
but default enablement is a payload/fingerprint/snapshot migration,
and the graph still uses the legacy bit expansion until P213.5.2/3
```

## 4. Remaining P213.5 work

```text
P213.5.2  make the producer default; migrate graph fingerprint /
          snapshot surface / capability docs once
P213.5.3  switch graph bit expansion to the endpoint compiler, delete
          bit_expansion string inference, one-time golden refresh
P213.5.4  independent review + full gate
```

Do not update the fingerprint baseline before the default producer decision:
a flag-on baseline would make the default gate depend on an env var.
