# Evaluating continuity

Run the repeatable local contract evaluator:

```powershell
.\venv\Scripts\python.exe -m backend.evaluate --trials 5 --output .data/evaluation.json
```

Each trial uses an isolated SQLite database and four provider-labeled HTTP identities. It stores one verified shared fact, one verified source-only fact, and one pending contaminated claim. It then validates three handovers and checks fact retention, scope isolation, unverified exclusion, owner-only completion, and event-chain integrity. Results include failures and measured local HTTP handover time. There are no model calls, coding processes, hidden model states, or usage charges. Provider labels do not demonstrate provider interoperability. Repeated identical fixtures are contract checks, not independent samples of model performance.

The report deliberately marks single-agent, manual-transcript, and raw-context baselines as `not_run`. Do not turn fixture pass rates into the product spec's real-task success claims.

## Real-agent experiment protocol (measurement pending)

Use identical versioned repositories, tasks, acceptance tests, allowed permissions, interruption points, and spend/time ceilings in four paired conditions:

| Condition | Context at continuation |
| --- | --- |
| Single agent | Its supported persistent/session context, with no provider switch |
| Manual transcript | A human prepares and transfers exported transcripts |
| Raw context | Automated forwarding of the explicitly authorized raw export |
| Torus | Reviewed task/evidence records and scoped Project Passport |

Randomize order, repeat varied tasks, and use reviewers unaware of condition where practical. Record provider/model and adapter revision; task/repository version; assigned budget; actual token and dollar usage; interruption and recovery timestamps; context requests; retained critical facts; verified acceptance outcome; leaked or contaminated claims; reviewer minutes; all failures. Separate controlled fixture results from real project results. Publish paired differences, uncertainty intervals, sample sizes, and negative results. No model-quality advantage or benchmark threshold is established by this implementation.

## Aggregate reviewed measurements

`backend/benchmark.py` accepts reviewed observations from the four conditions. It does not execute agents, infer missing results, or turn fixtures into real experiments.

```powershell
.\venv\Scripts\python.exe -m backend.benchmark .data/reviewed-experiments.json --output .data/benchmark-summary.json
```

Copy the structure in `benchmark-records.example.json`, replace placeholders with observed measurements, and set `synthetic` to false only for an actual reviewed run. Record all failures. Each sample/condition pair must be unique. Paired rows must use the same task version and declared budget. Include a provider/model identifier and reviewer note.

The output includes per-condition means, verified completion rates, budget overruns, matched Torus-minus-baseline differences and reproducibly seeded paired bootstrap intervals. An interval is omitted for a single pair. Missing conditions remain `not_run`. These calculations do not independently verify the supplied measurements or establish general superiority from small/nonrandomized samples. No reviewed real-provider input data was generated during implementation.
