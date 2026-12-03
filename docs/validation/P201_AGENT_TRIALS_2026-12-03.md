# P201.4 real-RTL blind agent trials — 2026-12-03

Two independent blind workers (no RTL/source reads; only `run_cli.py --json`)
answered four tasks built from independent RTL oracles in
`tools/agent/task_corpora/p201_blind_trials.json`.

| Trial | Oracle | Worker A | Worker B |
|---|---|---|---|
| T1 picorv32 direct drivers of `mem_ready` | 2 ids | exact | exact |
| T2 SERV direct drivers of `o_ready` | 2 ids | exact | exact |
| T3 CVA6 MMU directed path `flush_i -> i_ptw.flush_i` | found, hop 1, 2 nodes | exact | exact |
| T4 picorv32 wrong driver claim | contradicted | exact | exact |

Scores:

```text
worker-A: 4/4 exact, 0 false-confident, 4/4 evidence-reproducible
worker-B: 4/4 exact, 0 false-confident, 4/4 evidence-reproducible
```

Raw answers: [P201_BLIND_ANSWERS.json](P201_BLIND_ANSWERS.json)  
Scores: [P201_BLIND_SCORES.json](P201_BLIND_SCORES.json)

Reproduce scoring:

```bash
python3 tools/agent/score_blind_trials.py \
  docs/validation/P201_BLIND_ANSWERS.json
```

Scope: two workers / four tasks is a pilot, not a statistically calibrated
accuracy claim. It checks whether an agent can obtain the right answer and
reproducible evidence from the public query surface, and whether it stays
honest on a negative claim.
