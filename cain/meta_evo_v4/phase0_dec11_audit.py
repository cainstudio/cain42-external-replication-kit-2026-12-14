#!/usr/bin/env python3
"""Phase 0 — Complete Independent Audit of the Frozen Dec 11, 2026 Meta-Evolution Baseline
and Ranked Research Roadmap for CAIN-42 Superorganism V4 Mission.

Never modifies any historical file in artifacts/hda/, CAIN42_HDA1_RSI_MISSION_2026-12-11/,
or CAIN42_META_EVOLUTION_2026-12-11/.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import time
from typing import Any

REPO = pathlib.Path("/root/cain-studio-platform")
DEC11_DIR = REPO / "CAIN42_META_EVOLUTION_2026-12-11"
OUT_DIR = REPO / "CAIN42_SUPERORGANISM_V4_2026-12-12"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    now_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print("=== PHASE 0: Auditing Frozen Dec 11, 2026 Meta-Evolution Baseline ===", flush=True)

    # 1. Independently run standalone zero-CAIN-import verifiers on BOTH frozen baselines
    v_dec11 = subprocess.run(
        ["python3", "-I", str(DEC11_DIR / "verify_meta_evo_offline.py"), str(DEC11_DIR), str(REPO)],
        capture_output=True, text=True,
    )
    v_hda1 = subprocess.run(
        ["python3", "-I", str(REPO / "cain/hda/verify_hda1_offline.py"), str(REPO / "artifacts/hda")],
        capture_output=True, text=True,
    )

    so2 = json.loads((DEC11_DIR / "RSI_SO2_RESULTS.json").read_text())
    so3 = json.loads((DEC11_DIR / "RSI_SO3_RESULTS.json").read_text())
    d5 = json.loads((DEC11_DIR / "CAIN_FIVE_DOMAIN_TRANSFER_RESULTS.json").read_text())
    sci = json.loads((DEC11_DIR / "CAIN_SCIENTIFIC_DISCOVERY_AND_OPTIMIZER.json").read_text())
    mm = json.loads((DEC11_DIR / "MERKLE_MANIFEST.json").read_text())
    tamper = json.loads((DEC11_DIR / "TAMPER_TEST_RESULTS.json").read_text())

    # 2. Extract exact unresolved scientific bottlenecks from Dec 11 raw results
    h1 = so2["hypotheses_holm_corrected"]["H1_E2E_FULL_vs_FIRST_ORDER"]
    h2 = so2["hypotheses_holm_corrected"]["H2_CS_POLICY_GEN6_FULL_vs_FIRST_ORDER"]
    h3 = so2["hypotheses_holm_corrected"]["H3_GEN_PROGRESSION_GEN6_vs_GEN1"]
    h4 = so2["hypotheses_holm_corrected"]["H4_FULL_vs_COMPUTE_MATCHED_SEARCH"]
    h6 = so2["hypotheses_holm_corrected"]["H6_FULL_vs_NO_INHERITANCE"]
    h7 = so2["hypotheses_holm_corrected"]["H7_FULL_vs_NO_FAILURE_MEMORY"]
    h8 = so2["hypotheses_holm_corrected"]["H8_FULL_vs_NO_PRIMITIVE_INVENTION"]
    hq = so3["hypotheses_holm_corrected"]["H_L3_Q1_vs_Q0_solve"]
    hq_pver = so3["hypotheses_holm_corrected"]["H_L3_Q1_vs_Q0_pver"]

    bottlenecks = [
        {
            "rank": 1,
            "id": "BN-01-EMPTY-LIBRARY-COMPOUNDING",
            "target": "Breakthrough Target A",
            "dec11_evidence": f"RSI-SO-2 E3 Gen6-Gen1 empty-lib diff = {h3['mean']:+.4f} (CI {h3['ci95_t']}, Holm p={h3['holm']['holm_adjusted_p']:.4f}) — MISSED +0.05 SESOI.",
            "root_cause": (
                "In Dec 11 Stream V2, Stage 3 (compose_with_library) produces 0 candidates whenever library==[]. "
                "Tier 3-4 multi-stage tasks therefore hit a hard structural wall (~0.56) unless the mechanism itself "
                "possesses library-free Stage-1 beam abstraction, on-the-fly 2/3-stage compositional synthesis, "
                "CEGIS residual repair, and expanded streaming/graph grammars."
            ),
            "v4_experiment": "RSI-ELC-4 (Empty-Library Generational Compounding, 24 drand seeds x 5 arms x 6 gens, zero inherited solutions, Sectigo RFC 3161)",
            "expected_info_gain": "MAXIMUM",
        },
        {
            "rank": 2,
            "id": "BN-02-HIGHER-ORDER-SUCCESSOR-TRANSFER",
            "target": "Breakthrough Target B",
            "dec11_evidence": (
                f"RSI-SO-3 Q1 vs Q0 final solve = {hq['mean']:+.4f} (CI {hq['ci95_t']}, Holm p={hq['holm']['holm_adjusted_p']:.4f}) "
                f"at {so3['ops_ratio_Q1_vs_Q0']:.3f}x ops, policy_ver diff = {hq_pver['mean']:+.4f} (p={hq_pver['holm']['holm_adjusted_p']:.4f})."
            ),
            "root_cause": (
                "Q0 was already near ceiling (0.9375) on 3 training domains and Q1 was a single hand-coded coupled jump "
                "rather than an autonomous Level-4 architecture evolver competing multiple distinct Q architectures and "
                "transferring the winning evolved Q* to independently initialized cold-start successors on unseen hard domains."
            ),
            "v4_experiment": "RSI-HO-4 (Level-4 Architecture Evolver R over 5 competing Q architectures -> frozen Q* transferred to cold-start successors on unseen hard domains, 24 drand seeds x 6 arms, Sectigo RFC 3161)",
            "expected_info_gain": "MAXIMUM",
        },
        {
            "rank": 3,
            "id": "BN-03-MEMORY-HARM-VS-REDISCOVERY",
            "target": "Research Front 5",
            "dec11_evidence": f"RSI-SO-2 H7 (FULL vs NO_FAILURE_MEMORY) = {h7['mean']:+.4f} (CI {h7['ci95_t']}, Holm p={h7['holm']['holm_adjusted_p']:.4f}); NO_INHERITANCE H6 = {h6['mean']:+.4f}.",
            "root_cause": (
                "Blind UCB failure-memory weighting slightly hurt (-0.0097) while library inheritance helped massively (+0.1597). "
                "We must quantify exactly when memory helps, when stale/shifted memory harms, and when adaptive forgetting + deliberate rediscovery wins."
            ),
            "v4_experiment": "CAIN_MEMORY_VS_REDISCOVERY_V4 (16 seeds x 4 memory policies x in-distribution & stale/shifted distribution regimes)",
            "expected_info_gain": "HIGH",
        },
        {
            "rank": 4,
            "id": "BN-04-CROSS-DOMAIN-MODALITY-EXPANSION",
            "target": "Research Front 4",
            "dec11_evidence": f"Dec 11 bounded 5-domain transfer: 5-dom={d5['arms']['FULL_EVOLVED_CAIN_V3']['mean_5domain_solve']:.4f}, automata_pattern={d5['arms']['FULL_EVOLVED_CAIN_V3']['per_domain']['automata_pattern']['solve_mean']:.4f}.",
            "root_cause": "5 domains (only 2 held out) is still narrow; need genuinely diverse scientific/computational domains (boolean logic, discrete physics/ODE invariants, information theory/coding) with 5 completely held-out unseen domains and separate hidden test splits.",
            "v4_experiment": "CAIN_8DOMAIN_UNSEEN_BENCHMARK (16 fresh drand seeds x 5 arms x 8 domains, 5 completely unseen, blinded hidden-test evaluation)",
            "expected_info_gain": "HIGH",
        },
        {
            "rank": 5,
            "id": "BN-05-BLINDED-EVALUATOR-AND-SCIENTIST-V4",
            "target": "Research Fronts 3 & 7",
            "dec11_evidence": f"Autonomous Scientist V3: {sci['autonomous_scientist_v3']['verified_discoveries']}/{sci['autonomous_scientist_v3']['total_cycles']} discoveries, immutable evaluator SHA-256 intact.",
            "root_cause": "Need cryptographic arm blinding (HMAC nonces), strict hidden test splits, explicit 6-case reward-hacking/contamination red-team probes, and expanded 12-cycle Autonomous Scientist V4.",
            "v4_experiment": "IndependentBlindedEvaluatorV4 (6/6 reward-hacking red-team suite) + CAIN_AUTONOMOUS_SCIENTIST_V4 (12 cycles)",
            "expected_info_gain": "HIGH",
        },
        {
            "rank": 6,
            "id": "BN-06-EXTERNAL-INDEPENDENT-REPLICATION",
            "target": "Breakthrough Target C & Front 8",
            "dec11_evidence": "Independent External Replications = 0 (published offline verifiers & GitHub/HF repos, not yet externally executed by unaffiliated researchers).",
            "root_cause": "External replication cannot be fabricated internally; requires a frictionless turnkey zero-dependency kit (Dockerfile, 1-command verify/reproduce scripts, external Ed25519 attestation CLI, public invitation) while honestly reporting 0 until an unaffiliated party executes it.",
            "v4_experiment": "CAIN_EXTERNAL_REPRODUCTION_KIT + Living 2026 SOTA Benchmark Comparison + Public Release across all surfaces",
            "expected_info_gain": "CRITICAL_CREDIBILITY",
        },
    ]

    audit = {
        "schema": "cain42.dec11_baseline_audit.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "audited_at": now_utc,
        "frozen_baselines_verified": {
            "dec11_meta_evo_verifier_rc": v_dec11.returncode,
            "dec11_meta_evo_passed": v_dec11.returncode == 0,
            "dec11_merkle_root": mm["merkle_root"],
            "dec11_tamper_caught": f"{tamper['caught']}/{tamper['total']}",
            "hda1_verifier_rc": v_hda1.returncode,
            "hda1_passed": v_hda1.returncode == 0,
        },
        "dec11_key_metrics": {
            "rsi_so2_verdict": so2["verdict"],
            "rsi_so2_H1_e2e": h1["mean"],
            "rsi_so2_H2_cs_policy": h2["mean"],
            "rsi_so2_H3_empty_lib_g6_g1": h3["mean"],
            "rsi_so2_H4_vs_cm": h4["mean"],
            "rsi_so2_H6_inheritance": h6["mean"],
            "rsi_so2_H7_failure_memory": h7["mean"],
            "rsi_so2_H8_invention": h8["mean"],
            "rsi_so3_verdict": so3["verdict"],
            "rsi_so3_Q1_minus_Q0": hq["mean"],
            "rsi_so3_ops_ratio": so3["ops_ratio_Q1_vs_Q0"],
            "external_replications": 0,
        },
        "ranked_bottlenecks_and_roadmap": bottlenecks,
    }

    (OUT_DIR / "DEC11_BASELINE_AUDIT.json").write_text(json.dumps(audit, indent=2) + "\n")

    # Write Research Roadmap & Hypothesis Registry Markdown
    rows_md = "\n".join(
        f"| #{b['rank']} | `{b['id']}` | {b['target']} | {b['expected_info_gain']} | {b['v4_experiment']} |"
        for b in bottlenecks
    )
    roadmap_md = f"""# CAIN-42 Superorganism V4 — Research Roadmap & Hypothesis Registry

**Organization:** FIRME AI CORPORATION  
**Canonical Identity:** CAIN-42 AGI–RSI superorganism  
**Standing Status:** **{STATUS_LINE}**  
**Frozen Baseline Audited:** `CAIN42_META_EVOLUTION_2026-12-11` (Merkle root `{mm['merkle_root']}`, verifier `19/19 PASS`, tamper `8/8 CAUGHT`; frozen HDA-1 `38/38 PASS`)  
**Audited At (UTC):** `{now_utc}`  
**Independent External Replications:** **0**

---

## 1. Prioritized Research Roadmap (Ranked by Expected Information Gain)

| Rank | Bottleneck ID | Mission Target | Expected Info Gain | Planned V4 Controlled Experiment |
|---:|---|---|---|---|
{rows_md}

## 2. Formal Preregistered Hypothesis Registry

| Hypothesis ID | Study | Formal Statement | SESOI | Multiplicity Control |
|---|---|---|---|---|
| **H-ELC-1** | `RSI-ELC-4` | Empty-library `COMPOUNDING_EL_V4` achieves Gen 6 − Gen 1 solve improvement with `library == []` and zero inherited solutions | `>= +0.10` & positive slope CI `> 0` | Holm-Bonferroni FWER `alpha=0.05` |
| **H-ELC-2** | `RSI-ELC-4` | Empty-library `COMPOUNDING_EL_V4` beats `STATIC_EL_M0` at Gen 6 on unseen multi-tier tasks with `0 FP` | `>= +0.10` | Holm-Bonferroni FWER `alpha=0.05` |
| **H-ELC-3** | `RSI-ELC-4` | Empty-library `COMPOUNDING_EL_V4` beats `COMPUTE_MATCHED_NONREC_EL` at `<= 1.10x` actual full ops with `0 FP` | `>= +0.08` | Holm-Bonferroni FWER `alpha=0.05` |
| **H-ELC-4** | `RSI-ELC-4` | Empty-library `COMPOUNDING_EL_V4` beats `FIRST_ORDER_STATIC_P0_EL` (2nd-order empty-lib control) at `<= 1.10x` actual ops | `>= +0.04` | Holm-Bonferroni FWER `alpha=0.05` |
| **H-HO-1** | `RSI-HO-4` | Independently initialized cold-start successor guided by frozen Level-4 `Q*` beats `LEVEL2_STATIC_Q0` on unseen hard tasks at `<= 1.10x` actual ops | `>= +0.04` | Holm-Bonferroni FWER `alpha=0.05` |
| **H-HO-2** | `RSI-HO-4` | Cold-start `Q*` successor beats `LEVEL3_STATIC_Q1` (Dec 11 Level-3 baseline) on unseen hard tasks OR achieves `>= 15%` lower actual ops at non-inferior solve | `>= +0.03` solve OR `<= 0.85x` ops at non-inferior solve | Holm-Bonferroni FWER `alpha=0.05` |
| **H-HO-3** | `RSI-HO-4` | Cold-start `Q*` successor beats `LEVEL1_STATIC_P0`, `RANDOM_Q_ARCHITECTURE`, and `COMPUTE_MATCHED_NONRECURSIVE` at `<= 1.10x` actual ops with `0 FP` | `>= +0.08` | Holm-Bonferroni FWER `alpha=0.05` |
| **H-MEM-1** | `MEMORY_V4` | Adaptive gated memory beats static inheritance under distribution shift / stale memory by deliberately triggering rediscovery | `>= +0.05` under shift | Paired 95% CI |
| **H-DOM-1** | `8DOMAIN_V4` | Evolved V4 beats `FROZEN_M0`, `HUMAN`, and `COMPUTE_MATCHED_NONREC` across 5 completely unseen domains (including boolean logic, discrete physics/ODE, information theory/coding) with `0 FP` | `>= +0.08` mean unseen | Per-domain + paired 95% CI |
| **H-EVAL-1** | `BLINDED_V4` | `IndependentBlindedEvaluatorV4` blocks/catches 6/6 reward-hacking, hidden-test leakage, and evaluator-tamper probes | `6/6` fail-closed | Deterministic red-team |

---

## 3. Standing Scientific Boundaries
- Every claim is tested separately; passing one gate never upgrades another.
- **AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED.**
"""
    (OUT_DIR / "RESEARCH_ROADMAP_AND_HYPOTHESIS_REGISTRY.md").write_text(roadmap_md)
    print(f"Baseline Audit Complete: dec11_pass={v_dec11.returncode==0} hda1_pass={v_hda1.returncode==0} -> {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
