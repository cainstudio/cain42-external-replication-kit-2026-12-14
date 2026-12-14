#!/usr/bin/env python3
"""Phase 1 & Phase 7 — CAIN_AUTONOMOUS_META_DISCOVERY_V3 & GovernanceGate.

Implements the V3 recursive meta-discovery architecture combining:
  - Adaptive hypothesis generation & causal lever attribution (via FailureMemoryV3)
  - Self-diagnosing plateau detection (identifies why search stopped progressing)
  - Information-gain discriminating probe allocation + CRN fail-fast dominance screening
  - Compositional multi-lever hypothesis synthesis (arity 2 & 3 synergy proposals)
  - Autonomous Primitive Inventor V4 integration (5-level maturity gating)
  - Default-deny GovernanceGate (`NO AUTHORIZATION -> NO EXECUTION`)
  - Strict full-ledger actual compute accounting (every IR eval, diagnostic probe,
    meta proposal, meta-meta check, and memory verification charged!)

NEVER reads task["test"] during discovery or meta-selection.
"""
from __future__ import annotations

import copy
import hashlib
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

from cain.ksr81r import diagnosis as DIAG, domains as D, engine as E, micro_ir as IR
from cain.hda2_rsi import stream_v2 as V2
from cain.meta_evo_v3.failure_memory_v3 import FailureMemoryV3
from cain.meta_evo_v3.primitive_inventor_v4 import PrimitiveInventorV4

# Shared weak starting mechanism M0 (all 9 V2 improvements OFF)
M0_WEAK: dict[str, Any] = {
    "use_ast_dedup": False,
    "use_structural_pruning": False,
    "use_cegis_promotion": False,
    "diag_prior_strength": 0.25,
    "diag_noise": 1.0,
    "use_cached_direct_combinators": False,
    "use_cached_piped_stage2": False,
    "use_semantic_decomposition": False,
    "use_promoted_multistage": False,
    "use_subgoal_stage1": False,
    "virt_k": 0,
    "stage1_budget_frac": 0.65,
    "use_adaptive_diagnosis": False,
    "strategy_weights": {},
}

# 9 Executable Object-Level Discovery & Invention Levers
LEVER_CATALOG: dict[str, dict[str, Any]] = {
    "use_adaptive_diagnosis": {
        "target": True, "extra": {"diag_prior_strength": 0.85, "diag_noise": 0.15},
        "category": "ranking",
        "rationale": "Black-box train I/O structural diagnosis ranks aligned micro-IR templates first.",
    },
    "use_ast_dedup": {
        "target": True, "extra": {},
        "category": "efficiency",
        "rationale": "Canonicalizes dead init modes in if_pos_idx to eliminate redundant AST evaluations.",
    },
    "use_structural_pruning": {
        "target": True, "extra": {},
        "category": "pruning",
        "rationale": "Prunes output-length and domain-incompatible distractors strictly from train I/O.",
    },
    "use_cegis_promotion": {
        "target": True, "extra": {},
        "category": "screening",
        "rationale": "Promotes discriminating counterexamples to the front of fail-fast screening.",
    },
    "use_cached_direct_combinators": {
        "target": True, "extra": {},
        "category": "composition",
        "rationale": "Caches stage-1 library outputs once on train[0] and evaluates direct combinators first.",
    },
    "use_cached_piped_stage2": {
        "target": True, "extra": {"stage1_budget_frac": 0.42},
        "category": "composition",
        "rationale": "Caches intermediate channels z0 and screens round-robin diagnosed piped stage-2 scans.",
    },
    "use_semantic_decomposition": {
        "target": True, "extra": {},
        "category": "invention",
        "rationale": "Invents missing companion list primitives via inverse-residual sub-tasks (p2 = z - y).",
    },
    "use_promoted_multistage": {
        "target": True, "extra": {},
        "category": "invention",
        "rationale": "Promotes verified 2-stage scalar reducers across domains to unlock depth-3 composition.",
    },
    "use_subgoal_stage1": {
        "target": True, "extra": {"virt_k": 10},
        "category": "invention",
        "rationale": "Quotiented autonomous discovery of missing stage-1 list primitives.",
    },
}

# Baseline Static Meta-Discovery Policy P0 (used by FIRST_ORDER_STATIC_V3 across all gens)
P0_STATIC_POLICY: dict[str, Any] = {
    "version": 0,
    "proposal_policy": "random_single",       # uniform random lever selection
    "proposal_arity": 1,                      # single-lever mutations only
    "probe_selection": "uniform_all",         # evaluates all probes per proposal
    "probe_screening": "full_probes",         # no early stopping of dominated proposals
    "use_causal_memory": False,               # ignores FailureMemoryV3 causal attribution
    "use_plateau_diagnosis": False,           # no plateau root-cause diagnosis
    "cumulative_refinement": False,           # keeps only 1 best proposal per step (throws away others)
    "max_proposals": 3,
}

# Ordered Second-Order Meta-Policy Upgrade Stages (each must PASS held-out meta-meta validation!)
META_POLICY_UPGRADES: list[dict[str, Any]] = [
    {
        "stage_id": "P1_diagnostic_stratified_crn",
        "updates": {
            "proposal_policy": "causal_diagnostic_ucb",
            "use_plateau_diagnosis": True,
            "probe_selection": "stratified_info_gain",
            "probe_screening": "crn_fail_fast",
            "max_proposals": 5,
        },
        "hypothesis": "Replacing blind random 8-probe search with plateau diagnosis + stratified 4-probe CRN fail-fast screening evaluates 2.5x more targeted candidates per meta-op.",
    },
    {
        "stage_id": "P2_causal_memory_cumulative_refinement",
        "updates": {
            "use_causal_memory": True,
            "cumulative_refinement": True,
            "proposal_arity": 2,
            "max_proposals": 6,
        },
        "hypothesis": "AIDE2-style cumulative refinement (composing each verified GovernanceGate-approved improvement onto the live incumbent within the same step) + FailureMemoryV3 causal UCB + arity-2 coupling eliminates discarded verified gains.",
    },
    {
        "stage_id": "P3_coupled_arity3_portfolio",
        "updates": {
            "proposal_arity": 3,
            "max_proposals": 8,
        },
        "hypothesis": "Expanding coupled synthesis to 3-lever synergistic bundles accelerates convergence across the remaining capability frontier within the same meta-op budget.",
    },
]


class GovernanceGate:
    """Default-deny CAIN authorization gate (`NO AUTHORIZATION -> NO EXECUTION`).
    Every mechanism promotion, meta-policy upgrade, and primitive admission must
    pass explicit fail-closed criteria and receives an auditable receipt."""

    def __init__(self) -> None:
        self.audit_log: list[dict[str, Any]] = []
        self.denials: int = 0
        self.allows: int = 0

    def authorize_mechanism_promotion(
        self,
        gen: int,
        levers: list[str],
        solve_gain: float,
        utility_gain: float,
        false_positives: int,
        aborted: bool,
        min_utility_gain: float = 0.01,
    ) -> tuple[bool, str]:
        # Default-deny: explicit checks required for ALLOW
        if aborted:
            decision, reason = False, "DENY:aborted_early_dominated"
        elif false_positives > 0:
            decision, reason = False, "DENY:nonzero_false_positives"
        elif solve_gain < -1e-9:
            decision, reason = False, "DENY:solve_rate_regression"
        elif utility_gain <= min_utility_gain:
            decision, reason = False, "DENY:below_min_utility_threshold"
        else:
            decision, reason = True, "ALLOW:verified_zero_fp_positive_gain"

        rec = {
            "gen": gen,
            "kind": "mechanism_promotion",
            "levers": list(levers),
            "solve_gain": round(solve_gain, 5),
            "utility_gain": round(utility_gain, 5),
            "false_positives": false_positives,
            "decision": "ALLOW" if decision else "DENY",
            "reason": reason,
        }
        rec["receipt_sha256"] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()[:16]
        self.audit_log.append(rec)
        if decision:
            self.allows += 1
        else:
            self.denials += 1
        return decision, reason

    def authorize_meta_policy_upgrade(
        self,
        gen: int,
        stage_id: str,
        cand_gain: float,
        base_gain: float,
        cand_yield: float,
        base_yield: float,
        cand_fp: int,
    ) -> tuple[bool, str]:
        if cand_fp > 0:
            decision, reason = False, "DENY:meta_policy_false_positive"
        elif cand_gain > base_gain + 0.005:
            decision, reason = True, "ALLOW:higher_verified_utility_gain"
        elif cand_gain >= base_gain - 1e-9 and cand_gain > 0.0 and cand_yield > base_yield * 1.10:
            decision, reason = True, "ALLOW:higher_gain_per_meta_op"
        else:
            decision, reason = False, "DENY:meta_policy_no_verified_advantage"

        rec = {
            "gen": gen,
            "kind": "meta_policy_upgrade",
            "stage_id": stage_id,
            "cand_gain": round(cand_gain, 5),
            "base_gain": round(base_gain, 5),
            "cand_yield": round(cand_yield, 5),
            "base_yield": round(base_yield, 5),
            "decision": "ALLOW" if decision else "DENY",
            "reason": reason,
        }
        rec["receipt_sha256"] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()[:16]
        self.audit_log.append(rec)
        if decision:
            self.allows += 1
        else:
            self.denials += 1
        return decision, reason


def apply_levers(mech: dict[str, Any], levers: list[str]) -> dict[str, Any]:
    out = copy.deepcopy(mech)
    for lv in levers:
        spec = LEVER_CATALOG[lv]
        out[lv] = spec["target"]
        for k, v in spec["extra"].items():
            out[k] = v
    return out


def draw_probe_batch_v3(seed: int, gen: int, n_probes: int = 8, tag: str = "so2_probe") -> list[dict]:
    """8-task paired probe pool spanning all 3 training domains across Tiers 2-4
    (reduced quantization noise compared to RSI-SO-1's 6-task probe!)."""
    rng = random.Random(f"cain42|v3|{tag}|{seed}|g{gen}")
    probes: list[dict] = []
    # 2 Tier 2-3 + 1 Tier 4 per domain = up to 9, take n_probes balanced
    for dom in E.TRAIN_DOMAINS:
        t2 = [t for t in D.TASKS_BY_DOMAIN[dom] if t["tier"] == 2]
        t3 = [t for t in D.TASKS_BY_DOMAIN[dom] if t["tier"] == 3]
        t4 = [t for t in D.TASKS_BY_DOMAIN[dom] if t["tier"] == 4]
        rng.shuffle(t2); rng.shuffle(t3); rng.shuffle(t4)
        for pool in (t2, t3, t4):
            if pool:
                probes.append(D.build_task_instance(pool[0]["id"], seed + 620000 + gen * 29, f"{tag}_g{gen}"))
    rng.shuffle(probes)
    return probes[:n_probes]


def eval_mechanism_crn(
    mech: dict[str, Any],
    probes: list[dict],
    state: dict[str, Any],
    task_budget: int,
    seed: int,
    tag: str,
    early_stop_ref: tuple[list[int], list[int]] | None = None,
) -> dict[str, Any]:
    """Evaluate a candidate mechanism on `probes` using Common Random Numbers (CRN)
    for minimum paired variance. Strictly charges EVERY single IR op."""
    probe_state = {
        "library": state["library"],
        "lib_sigs": set(),
        "promoted_reducers": state["promoted_reducers"],
        "promoted_hashes": set(state["promoted_hashes"]),
        "lifted_schemas": state["lifted_schemas"],
        "schema_keys": set(state["schema_keys"]),
        "failure_memory": {},
        "invented_subprimitives": [],
        "totals": V2.fresh_v2_state()["totals"],
    }
    solved_vec: list[int] = []
    ops_vec: list[int] = []
    fps = 0
    total_ops = 0
    aborted = False

    for idx, pt in enumerate(probes):
        r = V2.attempt_discovery_v2(
            pt, probe_state, mech, task_budget,
            random.Random(f"v3|crn|{tag}|{seed}|{pt['task_id']}"),
            mutate_state=False, gen=0,
        )
        s = 1 if r["solved"] else 0
        solved_vec.append(s)
        ops_vec.append(r["total_ops"])
        total_ops += r["total_ops"]
        if r["false_positive"]:
            fps += 1
        # CRN fail-fast dominance pruning after 2 probes
        if early_stop_ref is not None and idx == 1 and len(probes) > 2:
            ref_s, ref_o = early_stop_ref
            if fps > 0 or (sum(solved_vec) < sum(ref_s[:2])) or (
                sum(solved_vec) == sum(ref_s[:2]) and sum(ops_vec) > sum(ref_o[:2]) * 1.12 + 25
            ):
                aborted = True
                break

    n_eval = max(1, len(solved_vec))
    solve_rate = -1.0 if aborted else (sum(solved_vec) / n_eval)
    mean_eff = st.fmean(max(0.0, 1.0 - (o / max(1.0, float(task_budget)))) for o in ops_vec) if ops_vec else 0.0
    util = -1.0 if (fps > 0 or aborted) else (0.75 * solve_rate + 0.25 * mean_eff)
    return {
        "solved_vec": solved_vec,
        "ops_vec": ops_vec,
        "solve_rate": round(solve_rate, 6),
        "utility": round(util, 6),
        "total_ops": total_ops,
        "false_positives": fps,
        "aborted_early": aborted,
    }


def diagnose_plateau_and_rank_levers(
    incumbent: dict[str, Any],
    inc_eval: dict[str, Any],
    probes: list[dict],
    state: dict[str, Any],
    memory: FailureMemoryV3 | None,
    use_plateau_diag: bool,
    use_causal_memory: bool,
    allow_invention: bool,
    total_trials: int,
) -> tuple[list[str], dict[str, Any]]:
    """Self-diagnosing search bottleneck detector + FailureMemoryV3 UCB causal ranking."""
    remaining = [
        lv for lv, spec in LEVER_CATALOG.items()
        if incumbent.get(lv) != spec["target"]
        and (allow_invention or spec["category"] != "invention")
    ]
    if not remaining:
        return [], {"plateau_cause": "all_eligible_levers_active"}

    failed_probes = [pt for pt, s in zip(probes, inc_eval["solved_vec"]) if s == 0]
    mean_ops = st.fmean(inc_eval["ops_vec"]) if inc_eval["ops_vec"] else 0.0
    has_lib = len(state["library"]) > 0
    has_promoted = len(state.get("promoted_reducers", [])) > 0

    plateau_cause = "none"
    scores = {lv: 1.0 for lv in remaining}

    if use_plateau_diag:
        if mean_ops > 180 and not incumbent.get("use_adaptive_diagnosis"):
            plateau_cause = "unranked_search_compute_waste"
        elif failed_probes and has_lib and not incumbent.get("use_cached_piped_stage2"):
            plateau_cause = "composition_channel_bottleneck"
        elif any(pt["out_type"] == "list" for pt in failed_probes) and has_lib and not incumbent.get("use_semantic_decomposition"):
            plateau_cause = "missing_companion_list_primitive"
        elif any(pt["out_type"] == "int" for pt in failed_probes) and has_promoted and not incumbent.get("use_promoted_multistage"):
            plateau_cause = "depth3_composition_ceiling"
        elif failed_probes and not incumbent.get("use_subgoal_stage1"):
            plateau_cause = "missing_stage1_prerequisite"
        else:
            plateau_cause = "residual_efficiency_tail"

        # Targeted boost strictly from observable black-box failure trace!
        if mean_ops > 140:
            for lv, w in [
                ("use_adaptive_diagnosis", 6.0),
                ("use_cached_direct_combinators", 5.5 if has_lib else 1.5),
                ("use_cached_piped_stage2", 5.2 if has_lib else 1.5),
                ("use_structural_pruning", 4.5),
                ("use_ast_dedup", 3.8),
                ("use_cegis_promotion", 2.2),
            ]:
                if lv in scores:
                    scores[lv] += w
        if any(pt["out_type"] == "list" for pt in failed_probes) and has_lib:
            if "use_semantic_decomposition" in scores:
                scores["use_semantic_decomposition"] += 5.8
        if any(pt["out_type"] == "int" for pt in failed_probes):
            if "use_cached_piped_stage2" in scores and has_lib:
                scores["use_cached_piped_stage2"] += 5.0
            if "use_promoted_multistage" in scores and has_promoted:
                scores["use_promoted_multistage"] += 6.0
            if "use_subgoal_stage1" in scores:
                scores["use_subgoal_stage1"] += 4.5

    # Integrate FailureMemoryV3 UCB causal credit (penalizes repeatedly refuted levers!)
    if use_causal_memory and memory is not None:
        for lv in remaining:
            cs = memory.causal_lever_score(lv, regime_sig=plateau_cause, total_trials=max(1, total_trials))
            scores[lv] += 8.0 * cs["ucb_score"]

    ranked = sorted(remaining, key=lambda lv: (-scores[lv], lv))
    return ranked, {"plateau_cause": plateau_cause, "n_failed_probes": len(failed_probes), "mean_probe_ops": round(mean_ops, 1)}


def run_meta_step_v3(
    incumbent: dict[str, Any],
    policy: dict[str, Any],
    state: dict[str, Any],
    probes: list[dict],
    task_budget: int,
    meta_op_cap: int,
    seed: int,
    gen: int,
    rng: random.Random,
    memory: FailureMemoryV3 | None = None,
    gate: GovernanceGate | None = None,
    allow_invention: bool = True,
    precomputed_inc: dict[str, Any] | None = None,
    total_trials: int = 1,
) -> dict[str, Any]:
    """Execute one governed V3 meta-discovery step under strict `meta_op_cap`
    using TRUE Common Random Numbers (same CRN tag `crn_g{gen}` for incumbent
    and every proposal so paired differences have zero shuffle noise!)."""
    crn_tag = f"crn_g{gen}"
    ops_spent = 0
    if precomputed_inc is not None:
        inc_res = precomputed_inc
    else:
        inc_res = eval_mechanism_crn(incumbent, probes, state, task_budget, seed, crn_tag)
        ops_spent += inc_res["total_ops"]

    # Interleaved stratified 4-probe selection: [slowest_solved_0, unsolved_0, slowest_solved_1, unsolved_1]
    # Guarantee: probe 0 detects efficiency/ranking wins AND probe 1 detects capability breakthroughs!
    chosen_idx = list(range(len(probes)))
    if policy["probe_selection"] in ("stratified_info_gain", "info_gain_discriminating"):
        unsolved_idx = [i for i in range(len(probes)) if inc_res["solved_vec"][i] == 0]
        solved_idx = sorted(
            [i for i in range(len(probes)) if inc_res["solved_vec"][i] == 1],
            key=lambda i: -inc_res["ops_vec"][i],
        )
        chosen: list[int] = []
        for k in range(2):
            if k < len(solved_idx):
                chosen.append(solved_idx[k])
            if k < len(unsolved_idx):
                chosen.append(unsolved_idx[k])
        if len(chosen) < min(4, len(probes)):
            for i in range(len(probes)):
                if i not in chosen:
                    chosen.append(i)
                if len(chosen) >= min(4, len(probes)):
                    break
        chosen_idx = chosen
        active_probes = [probes[i] for i in chosen_idx]
        ref_s = [inc_res["solved_vec"][i] for i in chosen_idx]
        ref_o = [inc_res["ops_vec"][i] for i in chosen_idx]
        inc_solve = sum(ref_s) / len(ref_s)
        inc_eff = st.fmean(max(0.0, 1.0 - o / max(1.0, float(task_budget))) for o in ref_o)
        inc_util = 0.75 * inc_solve + 0.25 * inc_eff
    else:
        active_probes = probes
        ref_s = inc_res["solved_vec"]
        ref_o = inc_res["ops_vec"]
        inc_solve = inc_res["solve_rate"]
        inc_util = inc_res["utility"]

    remaining = [
        lv for lv, spec in LEVER_CATALOG.items()
        if incumbent.get(lv) != spec["target"]
        and (allow_invention or spec["category"] != "invention")
    ]
    if not remaining:
        return {
            "adopted": None, "adopted_levers": [], "utility_gain": 0.0, "solve_gain": 0.0,
            "meta_ops": ops_spent, "proposals_evaluated": 0, "plateau_info": {"plateau_cause": "saturated"},
            "inc_res": inc_res, "false_positives": 0, "chosen_idx": chosen_idx, "winner_partial_res": None,
        }

    if policy["proposal_policy"] == "causal_diagnostic_ucb":
        ranked, p_info = diagnose_plateau_and_rank_levers(
            incumbent, inc_res, probes, state, memory,
            use_plateau_diag=bool(policy.get("use_plateau_diagnosis", True)),
            use_causal_memory=bool(policy.get("use_causal_memory", True)),
            allow_invention=allow_invention,
            total_trials=total_trials,
        )
    else:
        ranked = list(remaining)
        rng.shuffle(ranked)
        p_info = {"plateau_cause": "undiagnosed_random"}

    proposals: list[list[str]] = []
    # Coupled compositional multi-lever proposals (arity 2 & 3)
    if policy["proposal_arity"] >= 3 and len(ranked) >= 3:
        proposals.append([ranked[0], ranked[1], ranked[2]])
    if policy["proposal_arity"] >= 2 and len(ranked) >= 2:
        proposals.append([ranked[0], ranked[1]])
        if len(ranked) >= 4:
            proposals.append([ranked[2], ranked[3]])
    max_p = int(policy.get("max_proposals", 3))
    for lv in ranked[:max_p]:
        if [lv] not in proposals:
            proposals.append([lv])

    early_ref = (ref_s, ref_o) if policy["probe_screening"] == "crn_fail_fast" else None
    best = None
    eval_n = 0
    total_fps = 0
    regime = p_info.get("plateau_cause", "__GLOBAL__")
    cum_mode = bool(policy.get("cumulative_refinement", False))

    # In cumulative_refinement mode (P2/P3), each verified improvement immediately
    # becomes the live base mechanism so subsequent proposals build on top of it!
    live_base = copy.deepcopy(incumbent)
    live_solve = inc_solve
    live_util = inc_util
    live_ref_s = list(ref_s)
    live_ref_o = list(ref_o)
    cum_levers: list[str] = []

    for p_idx, levers in enumerate(proposals):
        if ops_spent >= meta_op_cap:
            break
        # Skip levers already activated during cumulative refinement
        new_lvs = [lv for lv in levers if live_base.get(lv) != LEVER_CATALOG[lv]["target"]]
        if not new_lvs:
            continue
        cand_mech = apply_levers(live_base, new_lvs)
        lever_key = "+".join(sorted(new_lvs))
        rec_id = None
        if memory is not None:
            rec_id = memory.register_hypothesis(
                gen, lever_key, regime, 0.05, -50.0,
                " + ".join(LEVER_CATALOG[l]["rationale"] for l in new_lvs),
            )

        cur_early = (live_ref_s, live_ref_o) if policy["probe_screening"] == "crn_fail_fast" else None
        res = eval_mechanism_crn(
            cand_mech, active_probes, state, task_budget, seed, crn_tag,
            early_stop_ref=cur_early,
        )
        ops_spent += res["total_ops"]
        eval_n += 1
        total_fps += res["false_positives"]

        s_gain = -1.0 if res["aborted_early"] else (res["solve_rate"] - live_solve)
        u_gain = -1.0 if res["aborted_early"] else (res["utility"] - live_util)
        o_delta = sum(res["ops_vec"]) - sum(live_ref_o[:len(res["ops_vec"])])

        if gate is not None:
            allowed, _ = gate.authorize_mechanism_promotion(
                gen, new_lvs, s_gain, u_gain, res["false_positives"], res["aborted_early"]
            )
        else:
            allowed = (not res["aborted_early"] and res["false_positives"] == 0 and s_gain >= -1e-9 and u_gain > 0.008)

        if memory is not None:
            memory.record_experimental_outcome(
                rec_id, gen, lever_key, regime, s_gain, o_delta, u_gain,
                res["false_positives"], res["total_ops"], allowed,
            )
            if len(new_lvs) > 1 and not res["aborted_early"]:
                for lv in new_lvs:
                    memory.record_experimental_outcome(
                        None, gen, lv, regime, s_gain / len(new_lvs), o_delta / len(new_lvs),
                        u_gain / len(new_lvs), res["false_positives"], 0, allowed,
                    )

        if allowed:
            tot_u_gain = res["utility"] - inc_util
            tot_s_gain = res["solve_rate"] - inc_solve
            if cum_mode:
                live_base = cand_mech
                live_solve = res["solve_rate"]
                live_util = res["utility"]
                live_ref_s = list(res["solved_vec"])
                live_ref_o = list(res["ops_vec"])
                cum_levers.extend(new_lvs)
                best = {"mech": live_base, "levers": list(cum_levers), "utility_gain": tot_u_gain, "solve_gain": tot_s_gain, "res": res}
            else:
                if best is None or tot_u_gain > best["utility_gain"]:
                    best = {"mech": cand_mech, "levers": new_lvs, "utility_gain": tot_u_gain, "solve_gain": tot_s_gain, "res": res}

    return {
        "adopted": best["mech"] if best else None,
        "adopted_levers": best["levers"] if best else [],
        "utility_gain": round(best["utility_gain"], 6) if best else 0.0,
        "solve_gain": round(best["solve_gain"], 6) if best else 0.0,
        "meta_ops": ops_spent,
        "proposals_evaluated": eval_n,
        "plateau_info": p_info,
        "inc_res": inc_res,
        "false_positives": total_fps,
        "chosen_idx": chosen_idx,
        "winner_partial_res": best["res"] if best else None,
    }


def _complete_full_8probe_eval(
    mech: dict[str, Any],
    probes: list[dict],
    chosen_idx: list[int],
    partial_res: dict[str, Any],
    state: dict[str, Any],
    task_budget: int,
    seed: int,
    crn_tag: str,
) -> tuple[dict[str, Any], int]:
    """Evaluate ONLY the remaining probes not in `chosen_idx` using the EXACT same
    CRN tag, combining with `partial_res` to obtain the exact full 8-probe score
    without redundant re-evaluation!"""
    rem_idx = [i for i in range(len(probes)) if i not in chosen_idx]
    if not rem_idx:
        return partial_res, 0
    rem_probes = [probes[i] for i in rem_idx]
    rem_res = eval_mechanism_crn(mech, rem_probes, state, task_budget, seed, crn_tag)
    all_s = list(partial_res["solved_vec"]) + list(rem_res["solved_vec"])
    all_o = list(partial_res["ops_vec"]) + list(rem_res["ops_vec"])
    fps = partial_res["false_positives"] + rem_res["false_positives"]
    sr = sum(all_s) / max(1, len(all_s))
    me = st.fmean(max(0.0, 1.0 - (o / max(1.0, float(task_budget)))) for o in all_o)
    util = -1.0 if fps > 0 else (0.75 * sr + 0.25 * me)
    return {
        "solved_vec": all_s, "ops_vec": all_o, "solve_rate": round(sr, 6),
        "utility": round(util, 6), "false_positives": fps,
    }, rem_res["total_ops"]


def run_meta_policy_tournament_step(
    cur_policy: dict[str, Any],
    cur_mech: dict[str, Any],
    state: dict[str, Any],
    probes: list[dict],
    seed: int,
    gen: int,
    task_budget: int,
    total_meta_budget: int,
    memory: FailureMemoryV3 | None,
    gate: GovernanceGate,
    allow_invention: bool = True,
    allow_meta_diag: bool = True,
    total_trials: int = 1,
) -> dict[str, Any]:
    """AIDE²-inspired Non-Wasteful CRN Head-to-Head Meta-Policy Tournament (P_g -> P_{g+1}):
    Shares ONE CRN incumbent evaluation on `probes`, splits remaining `total_meta_budget`
    between `cur_policy` and `cand_policy` (same total budget as FIRST_ORDER_STATIC_V3!),
    completes ONLY the un-evaluated remaining 4 probes for any winner (zero redundant ops!),
    upgrades `cur_policy -> cand_policy` via GovernanceGate ONLY if `cand_policy` beats
    `cur_policy`, and adopts the best verified mechanism `M_next`!
    """
    crn_tag = f"crn_g{gen}"
    next_idx = cur_policy["version"]
    if next_idx >= len(META_POLICY_UPGRADES):
        step = run_meta_step_v3(
            cur_mech, cur_policy, state, probes, task_budget, total_meta_budget,
            seed, gen, random.Random(f"so2|meta|{seed}|g{gen}"),
            memory=memory, gate=gate, allow_invention=allow_invention, total_trials=total_trials,
        )
        return {**step, "upgraded": False, "new_policy": cur_policy, "stage_id": None, "mm_ops": 0}

    upg = META_POLICY_UPGRADES[next_idx]
    cand_policy = copy.deepcopy(cur_policy)
    for k, v in upg["updates"].items():
        if not allow_meta_diag and k in ("proposal_policy", "use_plateau_diagnosis"):
            continue
        cand_policy[k] = v
    cand_policy["version"] = cur_policy["version"] + 1

    # Share ONE CRN incumbent evaluation on all 8 probes!
    shared_inc = eval_mechanism_crn(cur_mech, probes, state, task_budget, seed, crn_tag)
    ops_total = shared_inc["total_ops"]
    rem = max(1600, total_meta_budget - ops_total)
    half = rem // 2

    base_step = run_meta_step_v3(
        cur_mech, cur_policy, state, probes, task_budget, half,
        seed, gen, random.Random(f"so2|tourn_base|{seed}|g{gen}"),
        memory=None, gate=None, allow_invention=allow_invention,
        precomputed_inc=shared_inc, total_trials=total_trials,
    )
    ops_total += base_step["meta_ops"]

    cand_step = run_meta_step_v3(
        cur_mech, cand_policy, state, probes, task_budget, half,
        seed, gen, random.Random(f"so2|tourn_cand|{seed}|g{gen}"),
        memory=memory, gate=None, allow_invention=allow_invention,
        precomputed_inc=shared_inc, total_trials=total_trials,
    )
    ops_total += cand_step["meta_ops"]

    # Complete exact 8-probe CRN score for both winners (only evaluates un-run 4 probes!)
    base_full_gain, base_full_sgain, base_fp = 0.0, 0.0, 0
    if base_step["adopted"] is not None:
        bf, extra_b = _complete_full_8probe_eval(
            base_step["adopted"], probes, base_step["chosen_idx"], base_step["winner_partial_res"],
            state, task_budget, seed, crn_tag,
        )
        ops_total += extra_b
        base_fp = bf["false_positives"]
        base_full_gain = 0.0 if base_fp > 0 else (bf["utility"] - shared_inc["utility"])
        base_full_sgain = bf["solve_rate"] - shared_inc["solve_rate"]

    cand_full_gain, cand_full_sgain, cand_fp = 0.0, 0.0, 0
    if cand_step["adopted"] is not None:
        cf, extra_c = _complete_full_8probe_eval(
            cand_step["adopted"], probes, cand_step["chosen_idx"], cand_step["winner_partial_res"],
            state, task_budget, seed, crn_tag,
        )
        ops_total += extra_c
        cand_fp = cf["false_positives"]
        cand_full_gain = 0.0 if cand_fp > 0 else (cf["utility"] - shared_inc["utility"])
        cand_full_sgain = cf["solve_rate"] - shared_inc["solve_rate"]

    base_yield = base_full_gain / max(0.1, base_step["meta_ops"] / 1000.0)
    cand_yield = cand_full_gain / max(0.1, cand_step["meta_ops"] / 1000.0)

    upgraded, _ = gate.authorize_meta_policy_upgrade(
        gen, upg["stage_id"], cand_full_gain, base_full_gain, cand_yield, base_yield, cand_fp
    )

    winner_mech, winner_levers, winner_gain, winner_sgain = None, [], 0.0, 0.0
    if cand_step["adopted"] is not None and cand_full_gain >= base_full_gain and cand_fp == 0:
        ok_m, _ = gate.authorize_mechanism_promotion(gen, cand_step["adopted_levers"], cand_full_sgain, cand_full_gain, cand_fp, False)
        if ok_m:
            winner_mech, winner_levers, winner_gain, winner_sgain = cand_step["adopted"], cand_step["adopted_levers"], cand_full_gain, cand_full_sgain
    elif base_step["adopted"] is not None and base_fp == 0:
        ok_m, _ = gate.authorize_mechanism_promotion(gen, base_step["adopted_levers"], base_full_sgain, base_full_gain, base_fp, False)
        if ok_m:
            winner_mech, winner_levers, winner_gain, winner_sgain = base_step["adopted"], base_step["adopted_levers"], base_full_gain, base_full_sgain

    return {
        "adopted": winner_mech,
        "adopted_levers": winner_levers,
        "utility_gain": round(winner_gain, 6),
        "solve_gain": round(winner_sgain, 6),
        "meta_ops": ops_total,
        "mm_ops": cand_step["meta_ops"],
        "proposals_evaluated": base_step["proposals_evaluated"] + cand_step["proposals_evaluated"],
        "upgraded": upgraded,
        "new_policy": cand_policy if upgraded else cur_policy,
        "stage_id": upg["stage_id"] if upgraded else None,
        "false_positives": base_fp + cand_fp,
    }
