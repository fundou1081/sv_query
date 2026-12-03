# CVA6 (portable MMU subset)

The upstream full `cva6.f` cannot be elaborated here: it references generated
files and missing vendor submodules (for example `hpdcache_typedef.svh`). Do not
edit the upstream RTL.

The supported real-project closure is the portable MMU subset already archived
in this repository:

```bash
sv_query stats \
  --filelist docs/validation/p187_cva6_2026-11-19/fl_c2_fix.f --json
```

It is a real CVA6 `cva6_mmu` source set (13k+ nodes, 0 elaboration errors), with
its own include/package closure. The P201.1 gate treats it as the CVA6 entry.
