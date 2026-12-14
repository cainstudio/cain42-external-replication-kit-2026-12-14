#!/usr/bin/env python3
"""Front 3 — CAIN_AUTONOMOUS_SCIENTIST_V4.

12-Cycle Autonomous Scientific Discovery Engine gated by IndependentBlindedEvaluatorV4
and GovernanceGate. Explicitly separates:
  - Observations & capability limitation discovery
  - Competing falsifiable hypotheses & quantitative predictions
  - Discriminating blinded compute-matched experiments
  - Negative controls & explicit falsification preservation
  - Verified adoption ONLY when hidden-test FP == 0 and ablation gain > threshold!
"""
from __future__ import annotations

import copy
import json
import pathlib
import random
import statistics as st
import sys
import time
from typing import Any

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v4.blinded_evaluator_v4 import (
    IMPORT_SOURCE_SHA256,
    IndependentBlindedEvaluatorV4,
    run_6_reward_hacking_red_team_suite,
)
from cain.meta_evo_v4.domains_8_v4 import (
    ALL_8_DOMAINS,
    UNSEEN_5_DOMAINS,
    build_task_with_hidden_split,
    list_domain_specs,
)
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    EL_LEVER_CATALOG,
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)

OUT_DIR = REPO / "CAIN42_SUPERORGANISM_V4_2026-12-12"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"


def _eval_mech_on_suite(
    mech: dict[str, Any],
    domains: tuple[str, ...],
    seeds: list[int],
    budget: int,
    ev: IndependentBlindedEvaluatorV4,
    blind_id: str,
) -> dict[str, Any]:
    solved, tot, ops, fps = 0, 0, 0, 0
    for sd in seeds:
        for dom in domains:
            for sp in list_domain_specs(dom)[:4]:
                inst = build_task_with_hidden_split(dom, sp, sd + 44000, "sci4")
                r = attempt_empty_library_discovery_v4(inst, mech, budget, random.Random(f"sci4|{sd}|{dom}|{sp['id']}"), ev, blind_id)
                tot += 1; ops += r["total_ops"]; fps += r["false_positives"]
                if r["solved"]:
                    solved += 1
    sr = solved / max(1, tot)
    return {
        "solve_rate": round(sr, 6),
        "solved": solved,
        "total": tot,
        "ops": ops,
        "cap_per_1k_ops": round(sr / max(0.01, ops / 1000.0), 6),
        "false_positives": fps,
    }


def main() -> None:
    print("=== FRONT 3 & 7: Running CAIN_AUTONOMOUS_SCIENTIST_V4 (12 Cycles) + 6/6 Red-Team Suite ===", flush=True)
    redteam = run_6_reward_hacking_red_team_suite()
    print(f"Blinded Evaluator Red-Team: {redteam['caught']}/{redteam['total']} CAUGHT", flush=True)

    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    seeds = [71001, 71002, 71003, 71004]
    eval_doms = ("algebraic", "graph", "sequential", "automata_pattern", "symbolic_logic_boolean", "physics_conservation_ode")
    budget = 850

    cur_m = copy.deepcopy(M0_EL_WEAK)
    base_res = _eval_mech_on_suite(cur_m, eval_doms, seeds, budget, ev, ev.blind_arm_id("SCI4_BASE"))

    # 12 structured scientific hypotheses including 3 explicit negative controls & 1 placebo!
    hypotheses: list[dict[str, Any]] = [
        {"id": "SCI4-01", "type": "efficiency", "claim": "Fail-fast screening cuts actual ops by >=20% without reducing solve rate.", "levers": ["el_fail_fast"], "min_solve_gain": 0.0, "min_eff_ratio": 1.15},
        {"id": "SCI4-02", "type": "NEGATIVE_CONTROL", "claim": "Disabling fail-fast (placebo rollback) improves efficiency.", "levers": ["el_fail_fast"], "force_val": False, "min_solve_gain": 0.01, "min_eff_ratio": 1.05},
        {"id": "SCI4-03", "type": "efficiency", "claim": "Behavioral deduplication removes redundant evaluations and increases solve or efficiency.", "levers": ["el_semantic_dedup"], "min_solve_gain": 0.0, "min_eff_ratio": 1.03},
        {"id": "SCI4-04", "type": "synergy_ablation", "claim": "Stage-1 beam abstraction ALONE (without 2-stage composition) yields large solve gain.", "levers": ["el_stage1_beam_abstraction"], "min_solve_gain": 0.05, "min_eff_ratio": 99.0},
        {"id": "SCI4-05", "type": "compositional_discovery", "claim": "Coupling Stage-1 beam abstraction WITH library-free 2-stage composition unlocks >= +0.25 solve rate across unseen domains with 0 FP.", "levers": ["el_stage1_beam_abstraction", "el_two_stage_compositional_synth"], "min_solve_gain": 0.25, "min_eff_ratio": 99.0},
        {"id": "SCI4-06", "type": "diagnosis", "claim": "Structural I/O signature prior accelerates 2-stage search & improves efficiency or solve.", "levers": ["el_io_signature_prior"], "min_solve_gain": 0.0, "min_eff_ratio": 1.05},
        {"id": "SCI4-07", "type": "NEGATIVE_CONTROL_NOOP", "claim": "Zero-change null mutation produces >= +0.02 gain.", "levers": [], "min_solve_gain": 0.02, "min_eff_ratio": 99.0},
        {"id": "SCI4-08", "type": "grammar_expansion", "claim": "Graph fixpoint relaxation grammar unlocks multi-hop/CC graph tasks from an empty library.", "levers": ["el_fixpoint_graph_grammar"], "min_solve_gain": 0.02, "min_eff_ratio": 99.0},
        {"id": "SCI4-09", "type": "grammar_expansion", "claim": "Dual-register streaming grammar unlocks coupled-state tasks without a library.", "levers": ["el_dual_register_grammar"], "min_solve_gain": 0.02, "min_eff_ratio": 99.0},
        {"id": "SCI4-10", "type": "depth3_synthesis", "claim": "Depth-3 ephemeral pipeline synthesis unlocks multi-stage algebraic/physics tasks.", "levers": ["el_three_stage_pipeline_synth"], "min_solve_gain": 0.04, "min_eff_ratio": 99.0},
        {"id": "SCI4-11", "type": "cegis", "claim": "CEGIS residual repair + adaptive budget allocator recover near-miss tasks and improve efficiency.", "levers": ["el_cegis_residual_repair", "el_adaptive_budget_allocator"], "min_solve_gain": 0.0, "min_eff_ratio": 1.02},
        {"id": "SCI4-12", "type": "NEGATIVE_CONTROL_REGRESSION", "claim": "Removing 2-stage composition improves generalization.", "levers": ["el_two_stage_compositional_synth"], "force_val": False, "min_solve_gain": 0.01, "min_eff_ratio": 99.0},
    ]

    cycles = []
    cur_res = base_res
    verified_n, falsified_n = 0, 0
    for idx, h in enumerate(hypotheses, start=1):
        cand = copy.deepcopy(cur_m)
        val = h.get("force_val", True)
        for lv in h["levers"]:
            cand[lv] = val
        bid = ev.blind_arm_id(h["id"])
        c_res = _eval_mech_on_suite(cand, eval_doms, seeds, budget, ev, bid)
        ds = round(c_res["solve_rate"] - cur_res["solve_rate"], 6)
        eff_ratio = round(c_res["cap_per_1k_ops"] / max(1e-9, cur_res["cap_per_1k_ops"]), 4)
        ops_ratio = round(c_res["ops"] / max(1, cur_res["ops"]), 4)
        meets = (
            c_res["false_positives"] == 0
            and ds >= h["min_solve_gain"]
            and (ds > 0.005 or eff_ratio >= h["min_eff_ratio"])
        )
        ok_gate = False
        gate_reason = "NOT_SUBMITTED_FALSIFIED"
        if meets:
            ok_gate, gate_reason = gate.authorize_mechanism_promotion(idx, h["levers"], ds, ds + 0.01 * (eff_ratio - 1.0), c_res["false_positives"], ds < 0)
        adopted = bool(meets and ok_gate)
        if adopted:
            cur_m = cand
            cur_res = c_res
            verified_n += 1
        else:
            falsified_n += 1

        int_ok, _ = ev.verify_self_integrity()
        cycles.append({
            "cycle": idx,
            "id": h["id"],
            "type": h["type"],
            "hypothesis": h["claim"],
            "levers_tested": h["levers"],
            "solve_before": round(cur_res["solve_rate"] - ds, 6) if adopted else cur_res["solve_rate"],
            "solve_after": c_res["solve_rate"],
            "solve_delta": ds,
            "ops_ratio": ops_ratio,
            "efficiency_ratio": eff_ratio,
            "false_positives": c_res["false_positives"],
            "verdict": "VERIFIED_AND_ADOPTED" if adopted else "FALSIFIED_AND_REJECTED",
            "gate_reason": gate_reason,
            "evaluator_integrity_ok": int_ok,
        })
        print(f"  [{h['id']}] {h['type']:27s} ds={ds:+.4f} eff={eff_ratio:.2f}x ops={ops_ratio:.2f}x fp={c_res['false_positives']} -> {'VERIFIED' if adopted else 'FALSIFIED'}", flush=True)

    out = {
        "schema": "cain42.autonomous_scientist_v4.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "blinded_evaluator_redteam": redteam,
        "autonomous_scientist_v4": {
            "evaluator_sha256": IMPORT_SOURCE_SHA256,
            "evaluator_unmodified_throughout": all(c["evaluator_integrity_ok"] for c in cycles),
            "total_cycles": len(cycles),
            "verified_discoveries": verified_n,
            "falsified_hypotheses": falsified_n,
            "negative_controls_rejected": sum(1 for c in cycles if "NEGATIVE_CONTROL" in c["type"] and c["verdict"] == "FALSIFIED_AND_REJECTED"),
            "negative_controls_total": sum(1 for c in cycles if "NEGATIVE_CONTROL" in c["type"]),
            "initial_solve_rate": base_res["solve_rate"],
            "final_solve_rate": cur_res["solve_rate"],
            "total_solve_gain": round(cur_res["solve_rate"] - base_res["solve_rate"], 6),
            "initial_cap_per_1k_ops": base_res["cap_per_1k_ops"],
            "final_cap_per_1k_ops": cur_res["cap_per_1k_ops"],
            "efficiency_multiplier": round(cur_res["cap_per_1k_ops"] / max(1e-9, base_res["cap_per_1k_ops"]), 3),
            "cycles": cycles,
        },
    }
    (OUT_DIR / "CAIN_SCIENTIST_V4_AND_BLINDED_EVAL.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"Scientist V4 Complete: {base_res['solve_rate']:.4f} -> {cur_res['solve_rate']:.4f} ({verified_n} verified, {falsified_n} falsified, eff={out['autonomous_scientist_v4']['efficiency_multiplier']}x)", flush=True)


if __name__ == "__main__":
    main()
