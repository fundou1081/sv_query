# GPGPU M pinned corpus runner (P208.4)

External project: `https://github.com/ai4chipc/gpgpum.git`
Pinned commit: `ca3817b4f19e8cadedbf68ccb3e6bb8fd2bf4285` (2026-12-06).

The RTL is **not** bundled in sv_query and is not fetched by CI/tests.

## Prepare

```bash
python3 tools/gpgpum_corpus.py prepare --dir /tmp/gpgpum-corpus
```

The tool fetches exactly the pinned commit into the cache directory, generates
`gpgpu-p4/build/minimal/rtl/gpu_config_pkg.sv` with the project's own
`scripts/gen_config.py`, and writes an absolute filelist:

```text
gpgpu-p4/svq_gpgpum.f

config package
rtl/{common,control,core,execution,interconnect,memory,monitor,top}/*.sv
rtl/technology/generic/*.sv
```

The asic/fpga technology variants are excluded because they define the same
module names; generic is the lint-compatible choice. Current filelist: 36
sources.

## Smoke

```bash
python3 tools/gpgpum_corpus.py smoke --dir /tmp/gpgpum-corpus
```

Observed with 0.3.16/P208 state:

```text
commit: ca3817b4...
modules: 34
nodes: 10232

cta_done_count: precision=bus, dynamic_index=false, dynamic_control=true
l1d ev_bypass:  precision=unknown, dynamic_index=true
```

The smoke asserts stats, completion-counter control provenance, and L1D event
data provenance. It is a manual corpus check, not a network-dependent CI job.

## Example debug queries

```bash
FL=/tmp/gpgpum-corpus/gpgpu-p4/svq_gpgpum.f
sv_query stats --filelist "$FL" --json
sv_query graph nodes --filelist "$FL" --match "u_sb.hazard" --json
sv_query drivers 'gpu_top.g_core[0].u_core.u_issue.u_sb.hazard' --filelist "$FL" --json
sv_query trace evidence 'gpu_top.g_core[0].g_l1d.u_l1d.ev_bypass' --filelist "$FL" --json
sv_query verify claim --claim '{"type":"driver","signal":"gpu_top.u_dispatch.cta_done_count","driver":"gpu_top.u_dispatch.done_now","transitive":false}' --filelist "$FL" --json
```

Known graph boundaries documented in `GPGPUM_SCENARIOS_2026-12-07.md`:
`start_pc` does not cross the launch register in directed dataflow; no static
path is not proof of no connection.

## Decision on field-level precision

P208.2d (field-level struct precision for `ev_bypass`) is explicitly deferred.
The current `unknown` for `ev_bypass` is accepted as conservative evidence;
narrowing it would require field-level provenance and a separate review.

Validation: `test_p208_4_gpgpum_corpus.py` (3 tests); full gate 3757.
