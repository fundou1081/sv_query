# sv_query query protocol (English)

Audience: agents and tool builders that answer RTL questions through sv_query.
This is the English companion to the canonical Chinese protocol. The runtime
surface, not this page, is authoritative.

## 1. Before querying

1. Run `sv_query capabilities --json` and read the selected command envelope.
2. Use `--filelist` for multi-file projects (never pass a filelist as `--file`).
3. Add `--json`; success is decided by `ok`, not by exit code alone.
4. Do not invent commands or fields; use the generated capability contract.

## 2. Result semantics

| Observation | Meaning |
|---|---|
| `ok=true`, empty list | the query succeeded and matched nothing |
| `ok=false` / `found=false` | target missing or unresolved; not an empty result |
| `truncated=true` | budget/limit hit; do not claim completeness |
| `status=unknown` | evidence insufficient; do not report `verified` |
| `status=contradicted` | evidence conflicts with the claim |

`unknown` is not false and is not automatically a bug. Keep `sample`,
`truncated`, `unknown`, and `partial` distinct in downstream answers.

## 3. Choose the right question

```text
data value source        -> drivers
data consumers           -> loads
condition that gates it  -> controlflow analyze
source/assignment text   -> trace evidence
two-endpoint reachability-> paths / dataflow analyze
claim check              -> verify claim
scope/ports/instances    -> scope / ports / connections / instances
full path to canonical id-> trace lookup
```

`drivers` follows data (`DRIVER`/`CONNECTION`) edges. CLOCK/RESET and control
conditions are intentionally not data drivers.

## 4. Bit-select hints

A bus query may return a bus node while bit-level evidence exists. Inspect:

```json
"has_bit_select_drivers": true,
"bit_nodes": [{"id": "top.bus[7:4]", "parent_bus": "top.bus"}]
```

```json
"bit_node_paths_exist": true,
"bit_node_paths": [{"from": "top.bus[7:4]", "path_count": 1}]
```

Rules:

1. If a bus answer is empty/false, follow the bit hints first.
2. Query the slice's `drivers` / `controlflow analyze` before concluding.
3. `dataflow.is_reachable=false` stays false; hints are additive evidence.
4. Pin final conclusions with `verify claim`.

## 5. Zero drivers are not proof

`drivers count=0` means no modeled data edge was found at this depth. It does not
prove the net is undriven. Before writing "undriven":

1. inspect `graph edges` / `graph nodes` for CONNECTION and BIT_SELECT edges;
2. inspect `connections <instance>` for port-level connections;
3. use `verify claim` for a candidate driver;
4. if the graph still has no evidence, report `unknown`/`unresolved`.

Reasons a zero result can be legitimate or incomplete:

```text
CLOCK/RESET are not data edges
controlflow conditions are not data drivers
interface/package/UVM constructs may be outside the semantic graph
DUT top-level inputs are driven by the testbench, outside the compiled design
bit-precise nodes may be under a bus node
```

## 6. Evidence grades

```text
verified      evidence satisfies the documented claim
partial       some evidence exists but coverage is incomplete
unknown       insufficient evidence / unsupported / budget exhausted
contradicted  evidence conflicts with the claim
```

Never convert `unknown`/`partial` into `verified`. For a negative claim, a
missing target is `unknown`, not a proof.

## 7. Session preview

`sv_query session --serve` is a local JSON-lines query session. The exact op list
and unsupported ops are in `capabilities --json` under `json_contract.session`;
do not hard-code a stale list. It is not a network service.

## 8. Hard stops

Stop and report a limitation when:

- the question requires modifying user RTL or project files;
- a command is not in `capabilities`;
- the result is requested to be stronger than the evidence;
- a required corpus/tool is unavailable (record the skip explicitly).

## 9. Self-check

- [ ] Read `capabilities --json` first.
- [ ] Used `--filelist` for filelists.
- [ ] Checked `ok`, `found`, `truncated`, `unknown`.
- [ ] Followed bit hints for bus queries.
- [ ] Cross-checked zero drivers before saying "undriven".
- [ ] Did not report sample/partial as verified.
