# P215 — root typed graph replacement

Date: 2026-12-13
Status: active; supersedes P214.5–P214.7 and P212.4c–P212.5
Process profile: [arch_update](loop_profiles/arch_update.md) (parent [dev_loop](dev_loop.md))
Decision: stop extending the whitelist/dual-producer migration; make the typed
endpoint compiler the only bit-layout producer.

## 1. Why P214 stops

P214 proved the typed model can produce parity on a narrow path:

```text
P214.1 apply plan -> bit nodes/edges
P214.2 target cutover (continuous/bit/range/non-port)
P214.3 truncation + zero/signed extension
P214.4 literal + replication endpoints
```

But the integration is still a whitelist:

```text
is_target_edge(...) decides which edges typed may own
bit_expansion skips only those edges
everything else keeps the legacy producer
```

That is two producers and an edge-shape predicate. It is acceptable only as a
proof of fixability. As a final architecture it violates:

```text
one semantic -> one implementation
no shape-specific producer
no runtime oracle/env switch
```

The issue is also not closed: the four P211 scope rows (`always_comb/ff`
generate scope, unpacked dynamic element, user-call argument) still fail.

## 2. Non-negotiable design

```text
1. One graph builder path.
2. EndpointCompiler is the only bit-node/bit-edge producer.
3. No is_target_edge whitelist; no legacy skip list.
4. One expression->endpoint producer for assign/always/struct/ports; no
   _attach_special_endpoint shape cases.
5. Scope/dynamic resolution goes through the shared P211 resolver.
6. Unknown is explicit (`None`/COARSE/structured reason), never "the other
   producer handles it".
7. Snapshot/cache versions change with the graph schema, not per phase.
8. Goldens may be migrated once, with a diff/evidence record; no skip/xfail
   masking.
```

## 3. Prerequisites: P211 scope roots

P215 must not start the single-producer switch while the resolver still emits
wrong scoped names. Required first:

```text
P211.4e  always extractor uses ScopeContext locals for generate blocks
P211.5   dynamic element (mem[i]) + user-call argument (y=f(a)) paths
P211.6   delete duplicate mappers + one-time golden refresh
P211.7   independent review + full gate
```

Acceptance for this prerequisite:

```text
13-row scope matrix: 13 pass / 0 xfail
m_always_comb.g.loc -> q
m_always_ff.g.loc -> q
m_array.mem[i] -> y
m_usercall.a -> y
```

## 4. P215 phases

```text
P215.1  contract reset (snapshot v2, endpoint/unknown semantics, acceptance
        matrix); docs only, no runtime switch
P215.2  unified expression->endpoint producer for assign/always/struct/ports;
        remove _attach_special_endpoint and shape whitelists
P215.3  single bit producer: EndpointCompiler applies every applicable edge;
        delete target_cutover/is_target_edge/legacy oracle and bit_expansion
        production
P215.4  typed-first query: remove legacy fallback paths; explicit unknown only
P215.5  snapshot v2 + cache version + one-time golden refresh + contract sync
P215.6  end-to-end acceptance + independent review
```

Dependencies:

```text
P211.4e/P211.5/P211.6 -> P215.2 -> P215.3 -> P215.4 -> P215.5 -> P215.6
```

P215.1 is independent and starts first; it defines the contracts that P215.2–5
must satisfy.

## 5. End-to-end acceptance (not unit parity)

```text
A. GPGPU pinned corpus smoke:
   cta_done_count bus/control, l1d ev_bypass unknown/data

B. Scope matrix:
   13/13 pass, 0 xfail, 0 skip

C. Bit-layout probes via CLI:
   signed extension  iy[7] -> ia[2]
   zero extension    iy[7] -> 1'b0
   truncation        iy[2] -> ia[2]
   literal/repeat    explicit typed bits

D. Architecture checks:
   no bit_expansion producer call path
   no is_target_edge / target_cutover / SVQ_P214_LEGACY_ORACLE
   endpoint compiler is the only bit producer
   old snapshot 1.0 loads; new snapshot 2.0 loads; old endpoint reader rejects
   2.0 explicitly (version, not unknown kind)

E. Full canonical gate green; independent review no P0/P1.
```

## 6. Contract changes explicitly allowed

P215.1 may change the contracts, because the final architecture changes their
meaning:

```text
SNAPSHOT_SURFACE      1.0 -> 2.0 endpoint kinds/capability matrix
P213_1 schema         producer set, canonical literal text, repeat limits
GRAPH_ENDPOINT_ARCH   replace P213.5/P214 migration text with P215
CACHE_CONTRACT        current cache version + bump rule
BIT_LAYOUT_MIGRATION  mark superseded by P215, not an active plan
CLAIMS                historical C-206/207/215/218 wording
```

Contracts must be consistent **before** P215.2 changes runtime behavior.

## 7. What is explicitly forbidden

```text
adding another is_target_edge shape
adding another _attach_special_endpoint branch
keeping legacy "just in case" behind an env var
using target_diff == 0 as the final acceptance for all paths
leaving P211 xfail in place while claiming the issue fixed
```
