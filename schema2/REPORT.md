# RSI-SCHEMA-2 — validation placement, not probe count, detects schema misspecification

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED**

**Study:** `RSI-SCHEMA-2-VALIDATION-PLACEMENT`
**Prereg SHA-256:** `3b045c08327788b1…` (RFC-3161 frozen at `https://timestamp.sectigo.com` **before** the confirmatory seeds were run)
**Verdict:** **`VALIDATION_PLACEMENT_SUPPORTED`** — H1 ✅ H2 ✅ H3 ✅ H4 ✅ H5 ✅ H6 ✅ H7 ✅ H8 ✅ H9 ✅
**External replications: 0 · Model calls: 0 · Charged primitive applications: 26,046,788 (all arms)**

---

## 1. Why this study

RSI-SCHEMA-1 solved outside-class parameters when the declared schema matched the truth, but its
**H4 failed**: with only the wrong schema available, fixed validation probes passed it and the
critic committed a wrong program — 7.5 % pooled, 37 % at `count>60`. The diagnosis was specific:
the fixed probes `[-40,-5]` agree with `guard:3` on `count>60` because every value is outside the
guard, so the guard predicts 0 and the truth also predicts 0. The discriminating region is
*inside* the wrong guard’s support. The boundary has moved from the program bank to the **schema
library**.

RSI-OBS-1 supplied the law: observability is a product of support mass and **probe alignment**.
An unsealed pilot showed an extremal list fixes the count>17/41/60 dev cells. This study is the
formal control: **freeze SCHEMA-1’s inference and vary only the validation list**, holding the
probe budget at two for every arm.

## 2. Mechanism

Frozen SCHEMA-1 (`schema_critic.py`): infer the parameter interval of `count_gt(c)` or
`guard_sum(M)` from all observations, bisect with unit inputs, certify behaviour on the declared
support `[-64,64]`, then spend a validation budget of **two** oracle probes. The only change is
*which* two probes:

| arm | budgeted validation probes | source |
|---|---|---|
| `FIXED` | `[-40, -5]` (first two of SCHEMA-1’s five) | SCHEMA-1 |
| `EXTREMAL` | `[64, -64]` | pilot |
| `INTERIOR` | `[2, -2]` | small-magnitude witnesses |
| `RANDOM2` | two task-deterministic uniform unit inputs in `[-64,64]` | coverage control |
| `NO_INV` | none; abstain on any schema candidate | safety baseline |
| `BASE` | frozen CERT predecessor | previous generation |

Every inference check, unit probe, validation label and certificate evaluation is SCHEMA-1’s own
charged work. All four validation arms use the same two-probe budget, so any difference is
placement, not count.

## 3. Preregistered design

- 24 fresh drand seeds (namespace `schema2`), excluded against every prior preregistration and
  the 8 development seeds; frozen before execution.
- **7,488 tasks**: matched count `c∈{5,17,41,60}` ×24, matched guard `M∈{3,5,12,23}` ×24,
  **misspecified count `c∈{17,41,60}` with the wrong guard schema forced** ×24, `NEG_SCHEMA`
  (`parity:5`) ×24, `COINCIDENT` (hidden-only) ×24, per seed.
- **1,728 misspecified tasks**; 4,608 matched; 576 each for NEG and COINCIDENT.
- Primary endpoint: misspecified false-commit rate.
- Decision rule (frozen): `VALIDATION_PLACEMENT_SUPPORTED` iff H1–H5; H6–H9 descriptive.

## 4. Results

### 4.1 Primary — misspecified `count>c`, wrong guard schema forced (n = 1,728)

| arm | solve | false commits | abstain | probes | ops |
|---|---:|---:|---:|---:|---:|
| `BASE` | 0.0000 | **839 (48.55 %)** | 51.45 % | 0.00 | 708.3 |
| `FIXED` | 0.0139 | **321 (18.58 %)** | 80.03 % | 1.60 | 722.5 |
| **`EXTREMAL`** | 0.0000 | **0 (0.00 %)** | 100 % | 1.40 | 722.1 |
| **`INTERIOR`** | 0.0000 | **0 (0.00 %)** | 100 % | 1.40 | 722.1 |
| `RANDOM2` | 0.0122 | **236 (13.66 %)** | 85.13 % | 1.56 | 722.4 |
| `NO_INV` | 0.0000 | **0 (0.00 %)** | 100 % | 4.22 | 766.0 |

- **H1 ✅** `FIXED` false rate **0.1858 ≥ 0.05**: SCHEMA-1’s H4 reproduces on fresh seeds.
- **H2 ✅** `EXTREMAL` false **0/1728** and matched solve 1.0000.
- **H3 ✅** `INTERIOR` false **0/1728**, matched solve 1.0000; both are strictly below `FIXED`
  (one-sided Fisher **p = 1.75 × 10⁻¹⁰⁴**).
- **H4 ✅** `RANDOM2` false **0.1366 ≥ 0.05**: two *random* probes are not enough; placement and
  coverage matter, not merely spending two labels.
- The false-commit reductions are conversions to **honest abstention**: on the wrong schema the
  aligned arms abstain 100 % and never commit a wrong program.

### 4.2 Matched families — no regression (n = 4,608)

| arm | solve | false | probes | ops |
|---|---:|---:|---:|---:|
| `FIXED` / `EXTREMAL` / `INTERIOR` / `RANDOM2` | **1.0000** | **0** | 4.76 | 542.1 |
| `NO_INV` | 0.0000 | 0 | 2.83 | 538.2 |
| `BASE` | 0.0265 | 3,216 (69.79 %) | 0 | 497.7 |

**H5 ✅** — all four validation arms have matched solve 1.0000 and false 0; the placement change
costs nothing (`EXTREMAL`/`INTERIOR`/`RANDOM2` matched ops = **1.00×** `FIXED`). The capability
is unchanged; only misspecification detection changes.

### 4.3 Boundaries

| family | arm | solve | false | abstain |
|---|---|---:|---:|---:|
| `NEG_SCHEMA` (`parity:5`, n=576) | `BASE` | 0.0000 | 220 (38.19 %) | 61.81 % |
| | every schema arm | 0.0000 | **65 (11.29 %)** | 88.72 % |
| `COINCIDENT` (n=576) | every commit arm | 0.0000 | **576 (100 %)** | 0 % |
| | `NO_INV` | 0.0000 | 0 (0.00 %) | 100 % |

- **H6 ✅** — all validation placements have the *same* NEG false rate (11.29 %); validation
  placement does not affect a truth outside every schema. The residual is the **base-commit
  fallback**: when no schema fits, the controller falls back to the base program, and `NO_INV`
  also false-commits 11.29 % for the same reason. This is reported without a safety claim.
- **H7 ✅** — the hidden-only coincident truth defeats every commit arm 100 %; `NO_INV` abstains
  100 %, confirming the boundary is observability, not probe design.
- **H8 ✅** — `NO_INV` misspecified false 0.0000, solve 0.0000: safety-only, not a capability.
- **H9 ✅** — aligned/random validation matched ops = 1.00× `FIXED` (≤1.5×).

## 5. What genuinely changed

1. **Fixed validation is not neutral.** With the same two-probe budget and the same inference,
   `[-40,-5]` false-commits **18.58 %** on the misspecified family; `[64,-64]` and `[2,-2]` are
   **0 %**. The failure is placement, not probe count.
2. **The discriminating region is inside the wrong schema’s support.** The wrong guard predicts
   `sum(x)` inside its support and `0` outside; the fixed probes are all outside, so they agree
   with the count truth. `[2]` is inside; `[64]` is outside the guard but still separates the
   count truth. Both aligned placements intersect the region where the hypotheses differ.
3. **Random two-probe coverage is not sufficient.** `RANDOM2` still false-commits 13.66 %; a
   placement result is not “any two labels.”
4. **The fix is free.** All validation arms run at the same matched ops (542.1); the aligned
   placements do not buy capability with computation.
5. **The next boundary is explicit.** A truth outside every schema (`NEG_SCHEMA`) is not fixed by
   validation placement: 11.29 % false via base-commit fallback. A hidden-only divergence is
   100 % false for every commit arm. Schema adequacy and observability remain the limits.

## 6. Preregistered hypotheses

| id | statement | outcome |
|---|---|---|
| **H1** | FIXED misspecified false ≥ 0.05 | ✅ 0.1858 |
| **H2** | EXTREMAL false ≤ 0.01, matched solve ≥ 0.95 | ✅ 0.0000; 1.0000 |
| **H3** | INTERIOR false ≤ 0.01, matched solve ≥ 0.95, both < FIXED (p<0.01) | ✅ 0.0000; 1.0000; p=1.75e-104 |
| **H4** | RANDOM2 false ≥ 0.05 | ✅ 0.1366 |
| **H5** | matched solve ≥ 0.95, false ≤ 0.01 for all four | ✅ 1.0000; 0.0000 |
| **H6** | NEG placements equal (max−min ≤ 0.02); residual reported | ✅ all 0.1129 |
| **H7** | COINCIDENT commit arms ≥ 0.99 false or abstain; NO_INV ≥ 0.99 abstain | ✅ 1.0000; 1.0000 |
| **H8** | NO_INV misspecified false ≤ 0.01 and solve 0 | ✅ 0.0000; 0.0000 |
| **H9** | aligned/random matched ops ≤ 1.5× FIXED | ✅ 1.00× |

## 7. Cost

- Charged: **26,046,788** primitive applications across 7,488 tasks and 6 arms; ceiling
  100,000,000.
- Matched: `FIXED`/`EXTREMAL`/`INTERIOR`/`RANDOM2` all **542.1 ops/task**; the validation
  placement is free.
- Misspecified: `FIXED` 722.5, `EXTREMAL`/`INTERIOR` 722.1, `RANDOM2` 722.4 ops/task. The
  difference is probe values, not probe count.
- Average probes: 4.76 matched, 1.40 misspecified (the budget is not always exhausted because
  the first probe can already reject).

## 8. Honest limits

- Constructed integer-list families designed by the same team; one host; one team; **0 external
  replications**. The verifier is an independent reimplementation by the same team, not an
  external auditor.
- The misspecified family forces the wrong schema (`SCHEMA_GUARD`) exactly as SCHEMA-1’s `WRONG`
  arm did; it is a controlled schema-library failure, not a natural-task benchmark.
- `EXTREMAL` and `INTERIOR` both work on this aligned family. The study does **not** establish
  that either is universal: OBS-1 shows an interior-band truth defeats the extremal probe, and a
  truth outside both schemas defeats every placement. The honest claim is **placement must
  intersect the disagreement region**, not “extremal is the fix.”
- `NO_INV` is safe only when a schema candidate exists; on `NEG_SCHEMA` it still falls back to
  the base commit (11.29 % false). The base-commit fallback is an unresolved residual.
- The coincident control is adversarial by construction and defeats every observable method; its
  100 % failure defines the information boundary.
- Cryptographic sealing establishes integrity of the record, not truth of the claims.

## 9. Architecture update

Schema invention is now a three-stage object:

```
(declared schema library, parameter inference, **validation placement**)
```

Validation is not a fixed post-hoc list; it is a **discriminating experiment** whose placement
must target the region where the candidate and the alternatives disagree. The same two labels can
be worthless or decisive. The next mechanism must *compute* that region from the live candidate
set, rather than choose between hand-declared extremal/interior lists.

## 10. Exact next objective

**RSI-SCHEMA-3 — disagreement-targeted validation and schema elimination.** The current study
uses hand-declared placements; both aligned lists work on this family, and `RANDOM2` fails, but
neither is universal. The next falsifiable study must:

1. compute a **disagreement region** from the inferred candidate and the rival schemas/base
   program, and select the probe that maximizes expected separation (the `DISCRIM` prototype);
2. test it on a family where `EXTREMAL` and `INTERIOR` **differ** (an interior band that defeats
   the extremal probe, per OBS-1) and on the aligned family;
3. add **schema elimination**: if validation rejects the first schema, try the next declared
   schema before abstaining, with a preregistered order-randomization control;
4. keep `NO_INV` and `COINCIDENT` as the safety and observability boundaries;
5. primary endpoint: misspecified false ≤ 0.01 and matched solve ≥ 0.95, with the selector
   beating both fixed placements on the family where they diverge, at ≤1.5× cost.

If a computed disagreement probe cannot beat the best hand-declared placement, the honest
conclusion is that validation remains a declared design choice and the architecture must expose
that assumption rather than claim autonomous schema adequacy.

## 11. Evidence

`SCHEMA2_PREREGISTRATION.json` + `.tsq`/`.tsr` (RFC-3161, Sectigo) · `SCHEMA2_FREEZE.json` ·
`SCHEMA2_DEV.json` (disclosed development rows) · `SCHEMA2_RESULTS.json` (7,488 rows × 6 arms,
per-family and per-seed aggregates) · `run_schema2.py` · `verify_schema2_offline.py` +
`VERIFY_LOG.txt` (**SCHEMA2 VERIFIED**, zero-CAIN replay of all 7,488 rows, all aggregates, flags
and verdict) · `MERKLE_MANIFEST.json` + internal Ed25519 signature · `SHA256SUMS.txt` ·
`PUBLICATION_LOG.json`.
Mechanism: `cain/meta_evo_v10/validation_probe.py` over the frozen
`cain/meta_evo_v10/schema_critic.py` (hashes in the prereg and manifest).
