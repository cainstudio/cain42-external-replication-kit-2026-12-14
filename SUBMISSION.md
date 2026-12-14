# Replication submission protocol

Open an issue titled `External replication: <STUDY> — <operator>` with this block filled in.
Attach the full terminal transcript (not a screenshot).

```json
{
  "study": "BOUND6 | GRAM2 | SCHEMA2",
  "operator": "name",
  "affiliation": "independent / university / company",
  "independent_of_firme": true,
  "machine": "OS, CPU, RAM",
  "python": "3.x.y",
  "kit_commit": "<git rev-parse HEAD of this repo>",
  "runtime_seconds": 0,
  "exit_code": 0,
  "final_lines": "paste the last 20 lines",
  "transcript_sha256": "sha256 of the saved transcript file"
}
```

Rules:

1. Run the kit unmodified. Do not edit the verifier, data, or expected values.
2. Report the exact command, runtime, and exit code.
3. A maintainer will re-check the transcript against `EXPECTED.md` and the sealed manifests.
4. Only then is the run added to `REPLICATIONS.json` with `status: COMPLETED`.
5. Failed or partial runs are recorded too, with `status: FAILED` or `PARTIAL`.

Internal replay, CI runs, and runs by FIRME personnel are **not** external replications.
