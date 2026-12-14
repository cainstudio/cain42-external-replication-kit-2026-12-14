# RSI-BOUND-6 — magnitude-ladder closure: pooled 0.833 → 1.000, large tails 0 → 1.000, at 31–39 labels

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED**

**Study:** `RSI-BOUND-6-LADDER-EDGE` · **Prereg SHA-256:** `33743fd5b1ed717b…` (RFC-3161 frozen before test seeds)
**Verdict:** **`LADDER_EDGE_SUPPORTED`** — H1 ✅ H2 ✅ H3 ✅ H4 ✅ H5 ✅ H6 ✅
**External replications: 0 · Model calls: 0 · Charged primitive applications: 13,492,224**

---

## 1. Why this study

BOUND-5’s addendum localized the 22.2 % tail abstention to a **magnitude-ladder coverage gap**:
the AUDIT-3 ladder stops at 129 while the declared domain reaches 2049, so `TAIL_MAG_513` and
`TAIL_MAG_1025` never produce a witness. This study closes the gap and gates the cost.

## 2. Mechanism

`cain/meta_evo_v10/multi_axis_v2.py`:

* **Full ladder:** `1,2,3,5,9,17,33,65,129,257,513,1025,2049`.
* **Scaled ladder:** `1,3,9,27,81,243,729,2187`.
* **Witness bracket:** the lower-bound binary search starts at the previous same-axis ladder point,
  not at 1.
* **Tail-edge test:** one probe at the domain edge (`[MAXV]` or `[1]*MAXLEN`); if it is divergent
  the band extends to the edge, so the upper-bound binary search is skipped.
* `tiered_cover_v2` runs the exact 4-label cover, then synthesis after detection (BOUND-5 tier).

## 3. Design

12 fresh seeds, 19 unique families (21 prereg slots; two duplicate slots), 3,648 tasks, 6 arms:
`OLD` (BOUND-5 ladder), `FULL` (full ladder, no bracket/edge), `FULL_EDGE` (full + bracket + edge),
`SCALED_EDGE` (scaled + bracket + edge), `COVER`, `REFUSE`.
Primary: pooled declared solve ≥0.90 at false ≤0.01; large tails ≥0.90; labels ≤40; axis/union/
head/coincident boundaries unchanged; OLD gap replicated.

## 4. Results

### 4.1 The gap closes — H1 ✅, H2 ✅, H5 ✅

| group | OLD solve / labels | FULL solve / labels | FULL_EDGE | SCALED_EDGE |
|---|---:|---:|---:|---:|
| DECL pooled | **0.833 / 30.75** | **1.000 / 35.17** | **1.000 / 27.75** | **1.000 / 25.25** |
| TAIL | 0.778 / 31.22 | 1.000 / 37.11 | 1.000 / 27.67 | 1.000 / 24.33 |
| **LARGE tails** | **0.000 / 23.00** | **1.000 / 49.50** | **1.000 / 39.00** | **1.000 / 31.00** |

`TAIL_MAG_513` and `TAIL_MAG_1025` go from **0/384 solved** to **384/384**, with 0 false commits.
The OLD arm reproduces BOUND-5’s gap (0.833; large tails 0.0), so the fix is causal.

### 4.2 Cost — H3 ✅, H6 ✅

The full ladder without the edge test pays **49.5** labels on the large tails (pilot cost). The
edge test cuts it to **39.0**; the scaled ladder cuts it to **31.0**. Both are ≤40. The bracket and
edge test also reduce ordinary tail/band cost (e.g., declared pooled 30.75 → 25.25 on the scaled
arm).

### 4.3 Boundaries — H4 ✅

| boundary | FULL_EDGE |
|---|---:|
| axis cells solve | **1.000** |
| union solve / false | 0.000 / 0.000 |
| head solve / false | 1.000 / 0.000 |
| coincident false | 1.000 |

`COVER` false-commits the union (1.000); the synthesis arms refuse it (0.000). The f=0 coincident
boundary is unchanged.

### 4.4 The scaled-ladder tradeoff (reported, not hidden)

`SCALED_EDGE` solves **all declared tails and bands except `MAG60_72` (0/192)**. Its geometric
points jump 27→81, so the 60–72 band has no witness. The full ladder’s **65** witnesses it.
`FULL_EDGE` is the primary arm and solves the axis cells 1.000; the scaled arm is the cheaper
tradeoff with this one coverage miss.

**Verdict: `LADDER_EDGE_SUPPORTED`.**

### 4.5 Design defect and correction (disclosed)

Attempt 1’s `FAMS` listed `COINCIDENT` and `HEAD_ONLY` twice — once inside `DECL` and once as
extra slots — producing exact duplicate rows for those two families. The verifier caught the
duplication. The exact repeats were removed by `(seed, family, i)`; per-family rates and every H
flag are unchanged. The raw checkpoint is preserved; the corrected analysis is 3,648 unique rows.
This is a sampling-design defect, not a mechanism result, and it does not alter the endpoints.

## 5. What genuinely changed

1. The BOUND-5 pooled solve gap is closed: **0.833 → 1.000** on the declared families.
2. The large-magnitude tails, previously unsolvable, solve **1.000** with 0 false commits.
3. The tail-edge test removes ~10 labels from the large-tail solve, and the witness bracket
   reduces ordinary tails/bands too.
4. The scaled ladder is 31 labels on the large tails but misses the 60–72 magnitude band; the
   full-edge ladder is 39 labels and covers it.

## 6. Honest limits

* **One axis cell is missed by the scaled ladder** (`MAG60_72`, 0/192); the full-edge arm covers it.
* The edge test assumes the declared domain edge (`MAXV=4096`, `MAXLEN=200`); a divergence beyond
  the declared edge is not covered.
* The ladder extension is specific to the declared OBS domain; no external transfer.
* Constructed families; one host; one team; **0 external replications**.
* BOUND-5’s original H6 bound (≤40) is met by FULL_EDGE (39.0) and SCALED_EDGE (31.0); the
  no-edge full arm (49.5) is the cost baseline, not a candidate.

## 7. Exact next objective

Close the scaled-ladder **MAG60_72** miss with a **hybrid ladder** that includes the declared cell
boundaries (`…,27,33,49,65,81,…`), and re-test:

1. Primary: `SCALED_HYBRID_EDGE` pooled declared solve ≥0.90, large tails ≥0.90 at **≤35 labels**,
   axis cells **1.000**, union/head/coincident unchanged.
2. Compare against the full-edge arm (39 labels) and the current scaled arm (31 labels, one miss).
3. Keep the edge-test and bracket; the f=0/edge boundaries remain.

If the hybrid recovers `MAG60_72` at ≤35 labels, the cost-aware tier is complete. Then the next
capability cycle can move to **undeclared/compositional divergence types**, not further ladder
polishing.

## 8. Evidence

`BOUND6_PREREGISTRATION.json/.tsq/.tsr` · `BOUND6_FREEZE.json` · `BOUND6_RESULTS.json`
(3,648 rows × 6 arms) · `BOUND6_STATS.json` · `run_bound6.py` ·
`verify_bound6_offline.py` + `VERIFY_LOG.txt` · `MERKLE_MANIFEST.json` + Ed25519 signature ·
`SHA256SUMS.txt`.
Code: `cain/meta_evo_v10/multi_axis_v2.py`, `cain/meta_evo_v10/tiered_cover_v2.py`,
`cain/meta_evo_v10/multi_axis.py`, `cain/meta_evo_v10/tiered_cover.py`,
`cain/meta_evo_v10/label_bound.py`.
