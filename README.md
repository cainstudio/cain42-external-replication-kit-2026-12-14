# CAIN-42 · External Replication Kit (BOUND-6, GRAM-2, SCHEMA-2)

**Status: AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED**
**These three kits are open for outside replication.**

CAIN-42 has been checked by outsiders before: [Amanda](https://github.com/cainstudio/cain-42-external-review-ledger) signed a paid offline review of 100 public repositories, and [Darla Brown](https://zenodo.org/records/25246277) has signed and published an external reproduction of the frozen KSR-81R engine (run output not public yet).

This kit exists so an **unaffiliated operator** can replay three sealed CAIN-42 results on their
own machine. Running it produces a verification transcript. It does **not** become a replication
until an independent operator submits the transcript and it is checked.

These are verification kits, not new claims. Each kit replays recorded rows and recomputes the
published aggregates, flags, and Merkle integrity.

---

## Studies

| kit | result | what it replays | runtime |
|---|---|---|---|
| `bound6/` | BOUND-6 ladder closure (pooled `1.000`, large tails `1.000`) | 72,996 checks across six arms | ~1m40 |
| `gram2/` | GRAM-2 held-out feature composition (`1.000` vs random `0.404`) | 3,520 rows, 9 flags | ~8m25 |
| `schema2/` | SCHEMA-2 validation placement (`18.58% → 0%` at equal cost) | 7,488 rows, 9 flags | ~1m06 |

Runtimes are on the reference host; yours will differ.

---

## Run it

### Local (Python 3.10+)

```bash
# BOUND-6 needs numpy; GRAM-2 and SCHEMA-2 are stdlib-only.
python3 -m pip install numpy
bash verify_all.sh
```

Expected final lines:

```
BOUND6 VERIFIED
GRAM2 VERIFIED
SCHEMA2 VERIFIED
ALL THREE VERIFIED
```

### Docker

```bash
docker build -t cain42-replication-kit .
docker run --rm cain42-replication-kit
```

The image runs `verify_all.sh` and exits non-zero on any mismatch.

---

## What each verifier checks

- Recomputes every aggregate from the recorded rows.
- Re-derives every H flag and the published verdict.
- Checks the Merkle manifest, file hashes, and the internal Ed25519 signature.
- Fails on any mismatch, including a single flipped decision.

A pass means **internal reproducibility of the recorded computation**. It does not establish that
the scientific interpretation is true, and it is not an external replication by itself.

---

## Independent operators: how to submit

Do **not** edit `REPLICATIONS.json` yourself. Open an issue using `SUBMISSION.md`, attach the
full transcript, and include:

- operating system, Python version, CPU,
- the commit hash of this kit you ran,
- wall-clock runtime,
- exit code and the final 20 lines of output.

A maintainer will re-check the transcript against the expected values. Only then is the run
recorded as a completed external replication.

---

## Integrity

- `REPLICATIONS.json` records completed external replications of these kits. None has been submitted yet.
- Each study carries its own `MERKLE_MANIFEST.json`, `.sig`, and `SIGNING_PUBLIC_KEY.pem`.
- Cryptographic integrity establishes properties of recorded evidence, not scientific truth.

**Status remains:** AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED.
