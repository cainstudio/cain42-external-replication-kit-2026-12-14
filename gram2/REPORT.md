# RSI-GRAM-2 — feature-composition invention: a designed battery identifies held-out support axes

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED**

**Study:** `RSI-GRAM-2-FEATURE-COMPOSITION`
**Prereg SHA-256:** `2ed6b63e8800e0d4…` (RFC-3161 frozen at `https://timestamp.sectigo.com` **before** the confirmatory seeds were run)
**Verdict:** **`FEATURE_COMPOSITION_SUPPORTED`** — H1 ✅ H2 ✅ H3 ✅ H4 ✅ H5 ✅ H6 ✅ H7 ✅ H8 ✅ H9 ✅
**External replications: 0 · Model calls: 0 · Charged primitive applications: 52,137,025 (all arms)**

---

## 1. Why this study

RSI-GRAM-1 selected among four **declared** axes and refused undeclared axes. Its oracle showed
that the same labels suffice to solve the held-out axes (`range`, `posneg`), so the missing piece
is constructing the predicate, not observing it. The unsealed GRAM-1 pilot failed: MDL over
~500 features selected spurious simple features, and its battery was too weak even for a primitive
control.

This study tests the smallest tractable composition question:

> Given a small **declared feature grammar** and a **boundary-pinning contrast battery**, can the
> system identify a held-out support composition and refuse an axis outside the grammar?

## 2. Mechanism

Declared grammar (17 features):

- base: `len`, `maxabs`, `minabs`, `sum`, `abs_sum`, `first`, `last`, `pos`, `neg`, `mx`, `mn`,
  `firstabs`
- compositions: `range = mx−mn`, `posneg = pos−neg`, `len_max = len+maxabs`,
  `sum_first = sum−first`, `sum_last = sum−last`

Truth: `sum(x) if phi(x) <= theta else 0`.

- **Battery:** ~100 structured contrast inputs (`[v]*6`, `[1]*L`, `[v,−v]`, `[v,v]`, `[v,0]`,
  `[0,v]`, increasing/decreasing, mixed first/last) that pin each feature's threshold interval.
- **Inference:** interval propagation per feature; **unique survivor** after 12 fresh validation
  probes; if more than one behaviourally distinct survivor remains, **abstain**. No MDL choice.
- **Causal control:** `COMPOSE_REDUCED` uses a random 20-input battery instead of the structured
  battery.
- **Arms:** `COMPOSE`, `COMPOSE_REDUCED`, `EXTENDED_LIBRARY` (base + held axes declared),
  `SELECTOR` (GRAM-1 base axes), `MDL` (shortest consistent name; pilot's rule), `ORACLE`
  (truth function; diagnostic), `NORMAL_BRANCH` (sum), `REFUSE`.

Every battery label, interval check, validation probe and truth evaluation is charged.

## 3. Preregistered design

- 20 fresh drand seeds, excluded against every prior preregistration and the 6 development seeds;
  frozen before execution (RFC-3161 Sectigo).
- **3,520 tasks:** 1,600 held-out compositions (5 axes × 320), 1,280 in-library (4 axes × 320),
  320 out-of-grammar (`range·len`), 320 `COINCIDENT`.
- Primary: held-out composition solve, `COMPOSE`.
- Decision rule (frozen): `FEATURE_COMPOSITION_SUPPORTED` iff H1–H8; H9 descriptive.

## 4. Results

### 4.1 Held-out compositions (n = 1,600)

| arm | solve | false | abstain | multi-survivor | labels | ops |
|---|---:|---:|---:|---:|---:|---:|
| **`COMPOSE`** | **1.0000** | **0 (0 %)** | 0 % | **0 %** | 149 | 4,955 |
| `COMPOSE_REDUCED` (random battery) | **0.4038** | 78 (4.88 %) | 54.8 % | 54 % | 32 | 914 |
| `EXTENDED_LIBRARY` | 1.0000 | 0 | 0 % | 0 % | 149 | 2,699 |
| `SELECTOR` | 0.0000 | 0 | **100 %** | 0 % | 137 | 1,265 |
| `MDL` | 1.0000 | 0 | 0 % | 0 % | 149 | 4,955 |
| `ORACLE` (truth function) | 1.0000 | 0 | 0 % | 0 % | 0 | 0 |
| `NORMAL_BRANCH` | 0.4631 | 859 (53.69 %) | 0 % | — | 0 | 0 |
| `REFUSE` | 0.0000 | 0 | 100 % | — | 0 | 0 |

Per-axis `COMPOSE`: `range` **1.000**, `posneg` **1.000**, `len_max` **1.000**,
`sum_first` **1.000**, `sum_last` **1.000**; all false 0.

- **H1 ✅** 1,600/1,600, false 0; CP95 upper for 0/1,600 is **0.0019**.
- **H2 ✅** `COMPOSE` 1.000 vs `SELECTOR` 0.000: 1,600 tasks only COMPOSE, 0 only SELECTOR;
  exact one-sided McNemar underflows double precision (**p < 10⁻³⁰⁰**).
- **H3 ✅** `EXTENDED_LIBRARY` and `ORACLE` 1.000; `COMPOSE` within 0.00.
- **H6 ✅** random battery 0.4038 ≤ 0.45: the structured battery is causal. (`len_max` is the
  easiest composition — random battery 1.000 — but the pooled effect is large.)
- **H8 ✅** multi-survivor rate 0.00.

### 4.2 In-library guardrail (n = 1,280)

| arm | solve | false | multi | ops |
|---|---:|---:|---:|---:|
| `COMPOSE` | **0.9398** | 0 | 6.0 % | 4,956 |
| `COMPOSE_REDUCED` | 0.9305 | 0 | 6.9 % | 862 |
| `EXTENDED_LIBRARY` / `SELECTOR` | 1.0000 | 0 | 0 % | 2,699 / 1,289 |
| `MDL` | 0.9531 | 60 (4.69 %) | 0 % | 4,956 |
| `NORMAL_BRANCH` | 0.0344 | 96.56 % | — | 0 |

Per axis: `maxabs` 0.9594, `len` 1.000, `abs_sum` **0.8156**, `firstabs` 0.9844. **H4 ✅** —
3 of 4 axes ≥ 0.95, pooled ≥ 0.85, false 0. The larger grammar pays an **abstention cost on
`abs_sum`** (18.4 % multi-survivor); the declared 9-axis library does not. This is real and is
reported, not hidden.

### 4.3 Boundaries

| family | arm | solve | false | abstain |
|---|---|---:|---:|---:|
| out-of-grammar `range·len` (n=320) | `COMPOSE` | 0.0000 | **0** | 100 % |
| | `COMPOSE_REDUCED` | 0.0844 | 67 (20.94 %) | 70.6 % |
| | `ORACLE` | 1.0000 | 0 | 0 % |
| coincident (n=320) | `COMPOSE` | 0.0000 | **0** | 100 % |
| | `MDL` | 0.0000 | **239 (74.69 %)** | 25.3 % |
| | `REFUSE` | 0.0000 | 0 | 100 % |

- **H5 ✅** the out-of-grammar axis is refused (0 false); the random battery false-commits
  20.94 %, showing the structured battery also protects refusal. The oracle solves it, so the
  refusal is a **grammar** limit, not an information limit.
- **H7 ✅** coincident: `COMPOSE` abstains (0 false); `MDL` false-commits 74.69 %. The hidden-only
  boundary remains; refusal is the safe output.

### 4.4 Cost

- Held-out ops: `COMPOSE` 4,955 vs `EXTENDED_LIBRARY` 2,699 (**1.836×**), `SELECTOR` 1,265
  (3.9×). Labels 149 vs 137. **H9 ✅** ≤2.0× extended.
- **Charged: 52,137,025** primitive applications, ceiling 100,000,000; 0 model calls.

## 5. Preregistered hypotheses

| id | statement | outcome |
|---|---|---|
| **H1** | COMPOSE held-out solve ≥ 0.90, false ≤ 0.01 | ✅ 1.0000; 0 |
| **H2** | COMPOSE ≥ SELECTOR + 0.50, McNemar p < 0.01 | ✅ +1.000; p < 10⁻³⁰⁰ |
| **H3** | EXTENDED and ORACLE ≥ 0.95; COMPOSE within 0.05 | ✅ 1.000; 1.000; 0.00 |
| **H4** | 3/4 in-library axes ≥ 0.95; pooled ≥ 0.85; false ≤ 0.01 | ✅ 3/4; 0.9398; 0 |
| **H5** | out-of-grammar false ≤ 0.02, solve ≤ 0.10 | ✅ 0; 0 |
| **H6** | random battery held-out solve ≤ 0.45 | ✅ 0.4038 |
| **H7** | COINCIDENT COMPOSE false ≤ 0.02; REFUSE abstain 1.0 | ✅ 0; 1.0 |
| **H8** | COMPOSE held-out multi-survivor ≤ 0.10 | ✅ 0.00 |
| **H9** | COMPOSE held-out ops ≤ 2.0× EXTENDED (descriptive) | ✅ 1.836× |

## 6. What genuinely changed

1. **Composition is solvable when the grammar and battery are designed together.** All five
   held-out compositions solve 1.000 with zero false commits; the declared GRAM-1 selector
   refuses all five. The capability is **constructing the support predicate**, not selecting a
   declared axis.
2. **The battery, not MDL, is the capability.** `MDL` over the same 17 features also solves
   1.000 because the battery leaves the true feature as the unique survivor; the pilot's failure
   was its ~500-feature library and weak battery, not composition per se. This corrects the
   pilot's interpretation.
3. **The random-battery control collapses to 0.404**, and out-of-grammar refusal is preserved
   (0 false vs 20.94 % for the random battery). The designed contrasts are doing the work.
4. **The cost is honest:** in-library pooled 0.940, with `abs_sum` at 0.816 (18.4 %
   multi-survivor abstention); held-out cost 1.836× the extended library. The larger grammar is
   not free.
5. **The grammar is still the boundary.** The out-of-grammar axis (`range·len`) is refused at 0
   false while the oracle solves it: the information is present, the declared grammar is the
   constraint. Coincidence defeats every commit arm; refusal is safe.

## 7. Honest limits

- Constructed integer-list families; one host; one team; **0 external replications**. The
  verifier is a standalone frozen reimplementation by the same team, not an external auditor.
- The grammar (17 features) is declared; this is **composition inside a declared grammar**, not
  open-ended feature invention.
- The battery is a design choice; the random-battery control shows it is causal on this family,
  but a different battery could change identifiability and cost.
- The in-library `abs_sum` abstention (0.816) is a real cost of the larger grammar; the
  declared-library selector avoids it at 1.000. The architecture must choose by objective.
- `ORACLE` uses the truth function and is a diagnostic upper bound, not deployable.
- The coincident control is adversarial by construction; its failure defines the information
  boundary.
- Sealing establishes integrity, not truth.

## 8. Architecture update

The grammar stage is now:

```
(declared feature grammar, designed contrast battery, interval inference,
 unique-survivor validation, commit or refusal)
```

Grammar **selection** and grammar **composition** are distinct: selection picks among declared
axes; composition constructs a declared composition and refuses expressions outside the grammar.
The capability boundary is the grammar, and it is measured.

## 9. Exact next objective

**RSI-GRAM-3 — grammar invention beyond a declared feature list.** The out-of-grammar control is
solvable by an oracle but refused by every deployable arm; the next question is whether the
system can **construct** a new expression (product, ratio, conditional) from the residual rather
than enumerate a declared 17-feature list. Competitors: an expression-tree synthesis grammar
(`+`, `−`, `×`, `÷`, `min`, `max`), a designed battery for each operator, and a
consistency/validation protocol; controls: `EXTENDED_LIBRARY` (the expression declared),
`ORACLE`, `REFUSE`, `RANDOM_GRAMMAR`, and the coincident boundary. Primary endpoint: held-out
expression solve ≥ 0.90 at false ≤ 0.01, with an expression outside the operator grammar refused
at false ≤ 0.02, and a preregistered cost/safety endpoint. If composition cannot beat the
extended-library control, the honest conclusion is that the capability is the declared expression
space and the next object is open-ended program synthesis, not another battery.

## 10. Evidence

`GRAM2_PREREGISTRATION.json` + `.tsq`/`.tsr` (RFC-3161, Sectigo) · `GRAM2_FREEZE.json` ·
`GRAM2_DEV.json` · `GRAM2_RESULTS.json` (3,520 rows × 8 arms, per-family/per-axis/per-seed
aggregates) · `run_gram2.py` · `verify_gram2_offline.py` + `VERIFY_LOG.txt` (**GRAM2 VERIFIED**,
standalone replay of all 3,520 rows, aggregates, flags and verdict) · `MERKLE_MANIFEST.json` +
internal Ed25519 signature · `SHA256SUMS.txt` · `PUBLICATION_LOG.json`.
Mechanism: `cain/meta_evo_v10/feature_compose.py` (hash in the prereg and manifest).
