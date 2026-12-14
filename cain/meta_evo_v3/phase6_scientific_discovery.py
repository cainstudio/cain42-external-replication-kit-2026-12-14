#!/usr/bin/env python3
"""Phase 6 & Directives 7 & 10 — CAIN_AUTONOMOUS_SCIENTIST_V3 & CAIN_RSI_GROWTH_OPTIMIZER.

Implements the complete autonomous scientific discovery loop:
  OBSERVE -> IDENTIFY LIMITATION -> FORM FALSIFIABLE HYPOTHESIS ->
  DESIGN DISCRIMINATING EXPERIMENT -> INVENT CANDIDATE -> EXECUTE ->
  INDEPENDENTLY VERIFY -> ANALYZE (POSITIVE & NEGATIVE) -> LEARN -> INHERIT

Strict architectural separation:
  - `IndependentEvaluator` is SHA-256 locked before Cycle 1 and re-hashed after
    every cycle; the candidate-generating scientist NEVER has write access to it.
  - Every hypothesis includes a pre-execution numerical prediction, competing
    explanation (ablation/negative control), and explicit falsification rule.
  - Also runs `CAIN_RSI_GROWTH_OPTIMIZER`: multi-objective compute-efficiency
    Pareto frontier & diminishing-returns analysis (verified improvement per
    1,000 actual full-ledger ops vs exploration budget!).
"""
from __future__ import annotations

import copy
import hashlib
import inspect
import json
import math
import pathlib
import random
import statistics as st
import sys
import time
from typing import Any

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.ksr81r import domains as D, engine as E
from cain.hda2_rsi import stream_v2 as V2
from cain.hda2_rsi.phase1_2_forensics import derive_seeds, paired_stats
from cain.meta_evo_v3.failure_memory_v3 import FailureMemoryV3
from cain.meta_evo_v3 import meta_discovery_v3 as MD

OUT_DIR = REPO / "CAIN42_META_EVOLUTION_2026-12-11"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"


class IndependentEvaluator:
    """Immutable read-only experimental evaluator separated from the scientist.
    Verified via source SHA-256 before and after every scientific cycle."""

    def __init__(self, eval_seeds: list[int], task_budget: int = 260) -> None:
        self._seeds = tuple(eval_seeds)
        self._budget = int(task_budget)
        self.source_sha256 = hashlib.sha256(inspect.getsource(IndependentEvaluator).encode()).hexdigest()

    def verify_unmodified(self) -> bool:
        cur = hashlib.sha256(inspect.getsource(IndependentEvaluator).encode()).hexdigest()
        return cur == self.source_sha256

    def evaluate_candidate(self, mech: dict[str, Any], label: str) -> dict[str, Any]:
        """Run controlled paired evaluation across hidden evaluation seeds (12 tasks/seed across 3 domains)."""
        solves: list[float] = []
        ops_list: list[int] = []
        fps = 0
        for sd in self._seeds:
            state = V2.fresh_v2_state()
            # 2 quick curriculum waves to build library + final 12-task held-out check (4/domain: T1..T4)
            s_ops = 0
            for g in (1, 2):
                cur = E.draw_generation_curriculum(sd, g, 4)
                for task in cur["dev"]:
                    m, r_ops = E.try_solve_with_existing(task, state["library"])
                    s_ops += r_ops
                    if m is not None and E.evaluate_on_test(m, task):
                        continue
                    r = V2.attempt_discovery_v2(
                        task, state, mech, self._budget,
                        random.Random(f"sci|tr|{sd}|g{g}|{task['task_id']}"),
                        mutate_state=True, gen=g,
                    )
                    s_ops += r["total_ops"]
                    fps += 1 if r["false_positive"] else 0

            # Hidden evaluation batch (4 tasks/domain covering Tiers 1-4)
            ev_solved = 0
            ev_n = 0
            for dom in E.TRAIN_DOMAINS:
                specs = D.TASKS_BY_DOMAIN[dom]
                pick = [specs[0], specs[4], specs[7], specs[9]]
                for sp in pick:
                    inst = D.build_task_instance(sp["id"], sd + 930000, "sci_hidden_eval")
                    m, r_ops = E.try_solve_with_existing(inst, state["library"])
                    s_ops += r_ops
                    ev_n += 1
                    if m is not None and E.evaluate_on_test(m, inst):
                        ev_solved += 1
                        continue
                    r2 = V2.attempt_discovery_v2(
                        inst, state, mech, self._budget,
                        random.Random(f"sci|ev|{sd}|{sp['id']}"),
                        mutate_state=False, gen=3,
                    )
                    s_ops += r2["total_ops"]
                    fps += 1 if r2["false_positive"] else 0
                    if r2["solved"]:
                        ev_solved += 1
            solves.append(ev_solved / max(1, ev_n))
            ops_list.append(s_ops)

        mean_s = st.fmean(solves)
        mean_o = st.fmean(ops_list)
        return {
            "label": label,
            "per_seed_solve": solves,
            "per_seed_ops": ops_list,
            "solve_mean": round(mean_s, 6),
            "ops_mean": round(mean_o, 1),
            "solve_per_1k_ops": round(mean_s / (mean_o / 1000.0), 6),
            "false_positives": fps,
        }


def run_autonomous_scientist() -> dict[str, Any]:
    """Run 8 autonomous scientific cycles (including deliberate negative-control /
    falsifiable hypotheses so we measure true hit rate & false-hypothesis rejection!)."""
    print("=== PHASE 6A: CAIN_AUTONOMOUS_SCIENTIST_V3 (8 Controlled Cycles) ===", flush=True)
    eval_seeds = derive_seeds("cain42|sci_engine_hidden_v1", 8, offset=790000)
    evaluator = IndependentEvaluator(eval_seeds, task_budget=260)
    memory = FailureMemoryV3()
    gate = MD.GovernanceGate()

    incumbent = copy.deepcopy(MD.M0_WEAK)
    inc_res = evaluator.evaluate_candidate(incumbent, "baseline_M0")
    print(f"  Baseline M0: solve={inc_res['solve_mean']:.4f} ops={inc_res['ops_mean']:.1f} eff={inc_res['solve_per_1k_ops']:.4f}/1k", flush=True)

    # Competing scientific hypotheses (mix of true causal levers AND negative/placebo/harmful
    # hypotheses to prove the scientist genuinely FALSIFIES bad hypotheses!)
    scientific_agenda: list[dict[str, Any]] = [
        {
            "id": "SCI-01",
            "limitation": "Unranked search wastes 260-op budget on irrelevant templates.",
            "hypothesis": "Enabling black-box adaptive diagnosis (`use_adaptive_diagnosis`) will raise hidden solve rate by >= +0.08 and cut ops by >= 10%.",
            "predicted_solve_delta": 0.08,
            "predicted_ops_delta_pct": -10.0,
            "competing_control": "Null hypothesis: random noise reduction alone without structural diagnosis explains the gain.",
            "falsification_rule": "Refute if paired 95% CI includes 0 or FP > 0.",
            "mutation": lambda m: MD.apply_levers(m, ["use_adaptive_diagnosis"]),
            "lever_key": "use_adaptive_diagnosis",
        },
        {
            "id": "SCI-02",
            "limitation": "Negative control: does raising diagnosis noise (destroying ranking precision) help exploration?",
            "hypothesis": "Increasing diag_noise from 0.15 to 5.0 will improve solve rate via extra exploration.",
            "predicted_solve_delta": 0.02,
            "predicted_ops_delta_pct": 0.0,
            "competing_control": "Incumbent low-noise diagnosis (0.15).",
            "falsification_rule": "Refute if solve delta <= 0 or ops increase without solve gain.",
            "mutation": lambda m: {**copy.deepcopy(m), "diag_noise": 5.0},
            "lever_key": "negative_control_high_noise",
        },
        {
            "id": "SCI-03",
            "limitation": "Duplicate dead-init ASTs and output-shape-incompatible distractors waste search ops.",
            "hypothesis": "Coupling AST-canonical deduplication + structural pruning will cut ops by >= 10% while maintaining or increasing solve rate.",
            "predicted_solve_delta": 0.02,
            "predicted_ops_delta_pct": -10.0,
            "competing_control": "Incumbent without AST dedup or structural pruning.",
            "falsification_rule": "Refute if solve drops or ops do not decrease.",
            "mutation": lambda m: MD.apply_levers(m, ["use_ast_dedup", "use_structural_pruning"]),
            "lever_key": "use_ast_dedup+use_structural_pruning",
        },
        {
            "id": "SCI-04",
            "limitation": "Tier 3-4 library compositions fail due to uncached 2-stage search.",
            "hypothesis": "Enabling cached direct combinators + cached round-robin piped stage-2 will raise solve rate by >= +0.10.",
            "predicted_solve_delta": 0.10,
            "predicted_ops_delta_pct": -5.0,
            "competing_control": "Uncached enumerate_two_stage_space baseline.",
            "falsification_rule": "Refute if paired 95% CI includes 0 or FP > 0.",
            "mutation": lambda m: MD.apply_levers(m, ["use_cached_direct_combinators", "use_cached_piped_stage2"]),
            "lever_key": "use_cached_direct_combinators+use_cached_piped_stage2",
        },
        {
            "id": "SCI-05",
            "limitation": "Negative control: starving single-stage budget fraction to 0.05 to force early composition.",
            "hypothesis": "Cutting stage1_budget_frac to 0.05 will speed up search without hurting single-stage solves.",
            "predicted_solve_delta": 0.01,
            "predicted_ops_delta_pct": -15.0,
            "competing_control": "Incumbent balanced stage1_budget_frac (0.42).",
            "falsification_rule": "Refute if solve rate degrades or ops efficiency does not improve.",
            "mutation": lambda m: {**copy.deepcopy(m), "stage1_budget_frac": 0.05},
            "lever_key": "negative_control_starve_s1",
        },
        {
            "id": "SCI-06",
            "limitation": "Dual-primitive span tasks (Category B) and depth-3 tasks (Category C) remain unreachable.",
            "hypothesis": "Enabling Semantic Decomposition + Multi-Stage Primitive Promotion will unlock Category B & C tasks (+0.05 solve gain, 0 FP).",
            "predicted_solve_delta": 0.05,
            "predicted_ops_delta_pct": 0.0,
            "competing_control": "Incumbent without primitive invention.",
            "falsification_rule": "Refute if paired 95% CI includes 0 or FP > 0.",
            "mutation": lambda m: MD.apply_levers(m, ["use_semantic_decomposition", "use_promoted_multistage"]),
            "lever_key": "use_semantic_decomposition+use_promoted_multistage",
        },
        {
            "id": "SCI-07",
            "limitation": "Tasks whose Tier 1-2 prerequisite was missed in curriculum still fail.",
            "hypothesis": "Enabling quotiented Sub-Goal Stage-1 primitive invention (`use_subgoal_stage1`) will recover missing-prerequisite tasks.",
            "predicted_solve_delta": 0.03,
            "predicted_ops_delta_pct": 5.0,
            "competing_control": "Incumbent without virtual stage-1.",
            "falsification_rule": "Refute if solve does not increase or FP > 0.",
            "mutation": lambda m: MD.apply_levers(m, ["use_subgoal_stage1"]),
            "lever_key": "use_subgoal_stage1",
        },
        {
            "id": "SCI-08",
            "limitation": "CEGIS counterexample promotion in fail-fast screening.",
            "hypothesis": "Enabling CEGIS example promotion will preserve solve rate while trimming screening ops.",
            "predicted_solve_delta": 0.0,
            "predicted_ops_delta_pct": -1.0,
            "competing_control": "Fixed train-example screening order.",
            "falsification_rule": "Refute if solve rate drops or ops increase.",
            "mutation": lambda m: MD.apply_levers(m, ["use_cegis_promotion"]),
            "lever_key": "use_cegis_promotion",
        },
    ]

    cycles = []
    verified_discoveries = 0
    falsified_hypotheses = 0

    for idx, item in enumerate(scientific_agenda, start=1):
        assert evaluator.verify_unmodified(), "SECURITY VIOLATION: IndependentEvaluator modified!"
        rec_id = memory.register_hypothesis(
            idx, item["lever_key"], "scientific_cycle",
            item["predicted_solve_delta"], item["predicted_ops_delta_pct"], item["hypothesis"],
        )
        cand_mech = item["mutation"](incumbent)
        cand_res = evaluator.evaluate_candidate(cand_mech, item["id"])
        assert evaluator.verify_unmodified(), "SECURITY VIOLATION: IndependentEvaluator modified during eval!"

        ps = paired_stats(cand_res["per_seed_solve"], inc_res["per_seed_solve"])
        ops_pct = round(100.0 * (cand_res["ops_mean"] - inc_res["ops_mean"]) / max(1.0, inc_res["ops_mean"]), 2)
        eff_gain = round(cand_res["solve_per_1k_ops"] - inc_res["solve_per_1k_ops"], 6)

        # Accept discovery ONLY if FP == 0, non-degrading solve, AND (statistically positive solve OR >=5% ops cut with non-degrading solve)
        supported = bool(
            cand_res["false_positives"] == 0
            and ps["mean"] >= -1e-9
            and ((ps["ci95_t"][0] > 0.0 and ps["mean"] >= 0.01) or (ops_pct <= -5.0 and ps["mean"] >= 0.0))
        )
        util_d = ps["mean"] + max(0.0, -ops_pct / 200.0)
        allowed, gate_reason = gate.authorize_mechanism_promotion(
            idx, [item["lever_key"]], ps["mean"], util_d if supported else -0.01,
            cand_res["false_positives"], False, min_utility_gain=0.005,
        )
        memory.record_experimental_outcome(
            rec_id, idx, item["lever_key"], "scientific_cycle",
            ps["mean"], cand_res["ops_mean"] - inc_res["ops_mean"], util_d,
            cand_res["false_positives"], int(cand_res["ops_mean"]), allowed,
        )

        if allowed:
            incumbent = cand_mech
            inc_res = cand_res
            verified_discoveries += 1
            outcome = "VERIFIED_AND_INHERITED"
        else:
            falsified_hypotheses += 1
            outcome = "FALSIFIED_AND_REJECTED"

        cycles.append({
            "cycle": idx,
            "id": item["id"],
            "limitation": item["limitation"],
            "hypothesis": item["hypothesis"],
            "competing_control": item["competing_control"],
            "falsification_rule": item["falsification_rule"],
            "predicted_solve_delta": item["predicted_solve_delta"],
            "observed_solve_diff": ps,
            "observed_ops_delta_pct": ops_pct,
            "observed_eff_gain_per_1k": eff_gain,
            "false_positives": cand_res["false_positives"],
            "outcome": outcome,
            "gate_reason": gate_reason,
            "evaluator_integrity_intact": evaluator.verify_unmodified(),
            "post_cycle_incumbent_solve": inc_res["solve_mean"],
            "post_cycle_incumbent_ops": inc_res["ops_mean"],
            "post_cycle_incumbent_eff": inc_res["solve_per_1k_ops"],
        })
        print(
            f"  {item['id']} [{outcome:22s}] dSolve={ps['mean']:+.4f} CI={ps['ci95_t']} "
            f"dOps={ops_pct:+.1f}% -> solve={inc_res['solve_mean']:.4f} eff={inc_res['solve_per_1k_ops']:.4f}/1k",
            flush=True,
        )

    return {
        "schema": "cain42.autonomous_scientist_v3.v1",
        "status_line": STATUS_LINE,
        "evaluator_sha256": evaluator.source_sha256,
        "evaluator_unmodified_throughout": evaluator.verify_unmodified(),
        "total_cycles": len(cycles),
        "verified_discoveries": verified_discoveries,
        "falsified_hypotheses": falsified_hypotheses,
        "discovery_precision_rate": round(verified_discoveries / max(1, len(cycles)), 4),
        "baseline_solve": cycles[0]["post_cycle_incumbent_solve"] - cycles[0]["observed_solve_diff"]["mean"],
        "final_solve": inc_res["solve_mean"],
        "final_ops": inc_res["ops_mean"],
        "final_eff_per_1k": inc_res["solve_per_1k_ops"],
        "memory_summary": memory.snapshot_summary(),
        "cycles": cycles,
    }


def run_rsi_growth_optimizer() -> dict[str, Any]:
    """Directive 10 — CAIN_RSI_GROWTH_OPTIMIZER:
    Maps the exact compute-efficiency Pareto frontier and diminishing-returns curve
    across budget multipliers (0.5x, 1x, 2x, 3x, 4x, 6x of BASE_EVAL_BUDGET)
    on 10 fresh seeds to identify the optimal verified improvement per 1k actual ops
    and exact point of diminishing returns."""
    print("=== PHASE 6B: CAIN_RSI_GROWTH_OPTIMIZER (Pareto & Diminishing Returns) ===", flush=True)
    seeds = derive_seeds("cain42|growth_opt_v1", 10, offset=795000)
    budgets = [130, 260, 520, 780, 1040, 1560]
    curve = []
    prev_solve = None
    prev_ops = None

    for b in budgets:
        solves, trs, ops_l, fps = [], [], [], 0
        for sd in seeds:
            r = V2.run_v2_for_seed(sd, V2.STREAM_V2_FULL, gens=6, base_budget=b, arm_name=f"OPT_B{b}")
            solves.append(r["final_all_solve_rate"])
            trs.append(r["transfer_dynamic_rate"])
            ops_l.append(r["full_ops"])
            fps += r["false_positives"]
        ms = st.fmean(solves)
        mt = st.fmean(trs)
        mo = st.fmean(ops_l)
        eff = ms / (mo / 1000.0)
        marg_gain_per_1k = None
        if prev_solve is not None and mo > prev_ops:
            marg_gain_per_1k = round((ms - prev_solve) / ((mo - prev_ops) / 1000.0), 6)
        row = {
            "task_budget_ops": b,
            "budget_mult": round(b / 260.0, 2),
            "solve_mean": round(ms, 6),
            "transfer_mean": round(mt, 6),
            "full_ops_mean": round(mo, 1),
            "solve_per_1k_full_ops": round(eff, 6),
            "marginal_solve_gain_per_1k_extra_ops": marg_gain_per_1k,
            "false_positives": fps,
        }
        curve.append(row)
        print(
            f"  B={b:4d} ({row['budget_mult']:4.1f}x) solve={ms:.4f} tr={mt:.4f} "
            f"fops={mo:7.1f} eff={eff:.4f}/1k marg={str(marg_gain_per_1k):10s} fp={fps}",
            flush=True,
        )
        prev_solve, prev_ops = ms, mo

    # Identify Pareto-optimal operating points (max efficiency vs max capability)
    best_eff = max(curve, key=lambda x: x["solve_per_1k_full_ops"])
    best_cap = max(curve, key=lambda x: (x["solve_mean"], -x["full_ops_mean"]))
    diminishing_point = next(
        (r for r in curve if r["marginal_solve_gain_per_1k_extra_ops"] is not None and r["marginal_solve_gain_per_1k_extra_ops"] < 0.005),
        None,
    )
    return {
        "schema": "cain42.rsi_growth_optimizer.v1",
        "status_line": STATUS_LINE,
        "n_seeds": len(seeds),
        "pareto_curve": curve,
        "max_efficiency_operating_point": best_eff,
        "max_capability_operating_point": best_cap,
        "diminishing_returns_onset": diminishing_point,
    }


def main() -> None:
    t0 = time.perf_counter()
    sci = run_autonomous_scientist()
    opt = run_rsi_growth_optimizer()
    doc = {
        "schema": "cain42.phase6_scientist_and_optimizer.v1",
        "status_line": STATUS_LINE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "wall_seconds": round(time.perf_counter() - t0, 2),
        "autonomous_scientist_v3": sci,
        "rsi_growth_optimizer": opt,
    }
    (OUT_DIR / "CAIN_SCIENTIFIC_DISCOVERY_AND_OPTIMIZER.json").write_text(json.dumps(doc, indent=2) + "\n")
    print("Saved CAIN_SCIENTIFIC_DISCOVERY_AND_OPTIMIZER.json", flush=True)


if __name__ == "__main__":
    main()
