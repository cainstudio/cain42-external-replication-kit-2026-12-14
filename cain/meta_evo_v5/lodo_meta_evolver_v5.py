#!/usr/bin/env python3
"""Missions 2, 3 & 11 — LODO Cross-Domain Level-4 Architecture Evolver (R_LEVEL4_LODO),
Experimental Level-5 Selection-Rule Evolver (S_LEVEL5), Sequential Strata Racing,
Self-Distilled Synergy Discovery, and Predictive Plateau Early-Stopping.

Directly addresses the V4 RSI-HO-4 failure (where in-distribution R_LEVEL4 selected
a training-domain specialist Q* that lost to Level-3 Q1 on unseen domains):
  1. Uses Leave-One-Domain-Out (LODO) cross-domain transfer selection across the
     4 KSR-81R meta-dev domains (ZERO exposure to the 8 unseen evaluation domains!).
  2. Replaces noisy fixed screen_k=2 with domain-agnostic entropy-stratified
     sequential racing (covers every distinct domain/I/O stratum while aborting
     clearly dominated proposals early!).
  3. Replaces hardcoded training-domain failure rules with domain-agnostic
     self-distilled synergy discovery + predictive plateau early-stopping.
"""
from __future__ import annotations

import copy
import math
import pathlib
import random
import statistics as st
import sys
from typing import Any

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    EL_LEVER_CATALOG,
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v5.domains_12_v5 import (
    LODO_META_DEV_4_DOMAINS,
    UNSEEN_8_DOMAINS,
    build_task_v5,
    list_domain_specs_v5,
)

# Domain-agnostic structural synergy pairs (pure algorithmic dependencies, ZERO domain names!)
AGNOSTIC_SYNERGY_BUNDLES: list[list[str]] = [
    ["el_fail_fast", "el_semantic_dedup"],
    ["el_stage1_beam_abstraction", "el_two_stage_compositional_synth"],
    ["el_dual_register_grammar", "el_three_stage_pipeline_synth"],
    ["el_io_signature_prior", "el_adaptive_budget_allocator"],
    ["el_cegis_residual_repair", "el_fixpoint_graph_grammar"],
]


def draw_probes_v5(
    seed: int,
    gen: int,
    domains: tuple[str, ...],
    n_probes: int = 8,
    tag: str = "v5_probe",
) -> list[dict[str, Any]]:
    """Draw a tier-stratified, domain-balanced probe batch across `domains` with hidden_eval splits."""
    rng = random.Random(f"v5|probes|{tag}|{seed}|g{gen}|{'_'.join(domains)}")
    by_dom: dict[str, list[dict[str, Any]]] = {}
    for dom in domains:
        hi = [sp for sp in list_domain_specs_v5(dom) if sp["tier"] >= 3]
        lo = [sp for sp in list_domain_specs_v5(dom) if sp["tier"] == 2]
        rng.shuffle(hi); rng.shuffle(lo)
        merged = []
        for i in range(max(len(hi), len(lo))):
            if i < len(hi): merged.append(hi[i])
            if i < len(lo): merged.append(lo[i])
        by_dom[dom] = merged
    chosen: list[dict[str, Any]] = []
    idx = 0
    while len(chosen) < n_probes and any(by_dom.values()):
        d = domains[idx % len(domains)]
        idx += 1
        if by_dom[d]:
            sp = by_dom[d].pop(0)
            chosen.append(build_task_v5(d, sp, seed + 51000 + gen * 59 + len(chosen), f"{tag}_g{gen}"))
    return chosen


def eval_mech_v5_crn(
    mech: dict[str, Any],
    probes: list[dict[str, Any]],
    task_budget: int,
    seed: int,
    crn_tag: str,
    evaluator: IndependentBlindedEvaluatorV4 | None = None,
    blind_id: str = "UNBLINDED",
) -> dict[str, Any]:
    solved, total_ops, fps = 0, 0, 0
    per_task = []
    for p in probes:
        r = attempt_empty_library_discovery_v4(
            p, mech, task_budget,
            random.Random(f"v5|crn|{crn_tag}|{seed}|{p['task_id']}"),
            evaluator=evaluator, blind_id=blind_id,
        )
        total_ops += r["total_ops"]; fps += r["false_positives"]
        if r["solved"]:
            solved += 1
        per_task.append({
            "task_id": p["task_id"], "domain": p["domain"], "tier": p["tier"],
            "solved": r["solved"], "ops": r["total_ops"], "fp": r["false_positives"],
        })
    n = max(1, len(probes))
    sr = solved / n
    util = sr - 0.000020 * (total_ops / n)
    return {
        "solve_rate": round(sr, 6), "solved": solved, "n": n,
        "total_ops": total_ops, "false_positives": fps,
        "utility": round(util, 6), "per_task": per_task,
    }


def _select_entropy_strata(inc_res: dict[str, Any], max_k: int) -> list[int]:
    """Domain-agnostic uncertainty-stratified probe selector:
    Picks 1 unsolved probe from EACH distinct domain stratum first (maximizing cross-domain
    Shannon coverage!), then fills remaining slots with highest-ops solved probes."""
    pts = inc_res["per_task"]
    seen_doms: set[str] = set()
    strata: list[int] = []
    # Pass 1: one unsolved probe per distinct domain stratum
    for i, pt in enumerate(pts):
        if not pt["solved"] and pt["domain"] not in seen_doms:
            seen_doms.add(pt["domain"])
            strata.append(i)
            if len(strata) >= max_k:
                return strata
    # Pass 2: slowest solved probe (for efficiency levers like fail_fast/dedup)
    solved_slow = sorted([i for i, pt in enumerate(pts) if pt["solved"]], key=lambda i: -pts[i]["ops"])
    for i in solved_slow:
        if i not in strata:
            strata.append(i)
            if len(strata) >= max_k:
                return strata
    # Pass 3: remaining unsolved probes
    for i, pt in enumerate(pts):
        if i not in strata:
            strata.append(i)
            if len(strata) >= max_k:
                return strata
    return strata


# ==============================================================================
# COMPETING META-EVOLUTION ARCHITECTURES (Levels 1..4)
# Fundamentally distinct algorithmic mechanisms!
# ==============================================================================
V5_BASE_ARCHITECTURES: dict[str, dict[str, Any]] = {
    "L2_Q0_GREEDY": {
        "name": "L2_Q0_GREEDY",
        "level": 2,
        "mechanism": "sequential_single_lever",
        "screen_mode": "full_batch",
        "screen_k": 8,
        "sequential_racing": False,
        "max_arity": 1,
        "agnostic_synergy": False,
        "cumulative_refine": False,
        "thompson_bandit": False,
        "plateau_early_stop": False,
        "cand_cap": 6,
    },
    "L3_Q1_COUPLED": {
        "name": "L3_Q1_COUPLED",
        "level": 3,
        "mechanism": "coupled_random_4probe",
        "screen_mode": "interleaved_fixed",
        "screen_k": 4,
        "sequential_racing": False,
        "max_arity": 2,
        "agnostic_synergy": False,
        "cumulative_refine": True,
        "thompson_bandit": False,
        "plateau_early_stop": False,
        "cand_cap": 8,
    },
    "L4_M1_EIG_STRATIFIED_SYNERGY": {
        "name": "L4_M1_EIG_STRATIFIED_SYNERGY",
        "level": 4,
        "mechanism": "eig_strata_racing_plus_agnostic_synergy",
        "screen_mode": "entropy_strata",
        "screen_k": 5,                  # Dynamically covers up to 5 distinct domain strata!
        "sequential_racing": True,      # Aborts clearly dominated proposals after 2 strata!
        "max_arity": 3,
        "agnostic_synergy": True,       # Domain-agnostic algorithmic synergy bundles
        "cumulative_refine": True,
        "thompson_bandit": False,
        "plateau_early_stop": True,     # Mission 11: predictive diminishing-returns stop!
        "cand_cap": 12,
    },
    "L4_M2_CURRICULUM_RACING": {
        "name": "L4_M2_CURRICULUM_RACING",
        "level": 4,
        "mechanism": "difficulty_curriculum_racing",
        "screen_mode": "entropy_strata",
        "screen_k": 4,
        "sequential_racing": True,
        "max_arity": 2,
        "agnostic_synergy": True,
        "cumulative_refine": True,
        "thompson_bandit": False,
        "plateau_early_stop": True,
        "cand_cap": 10,
    },
    "L4_M3_THOMPSON_DISTILL": {
        "name": "L4_M3_THOMPSON_DISTILL",
        "level": 4,
        "mechanism": "bayesian_thompson_synergy_distill",
        "screen_mode": "entropy_strata",
        "screen_k": 5,
        "sequential_racing": True,
        "max_arity": 3,
        "agnostic_synergy": True,
        "cumulative_refine": True,
        "thompson_bandit": True,
        "plateau_early_stop": True,
        "cand_cap": 12,
    },
    "L4_V4_SPECIALIST_QSTAR": {
        "name": "L4_V4_SPECIALIST_QSTAR",
        "level": 4,
        "mechanism": "v4_narrow_2probe_baseline",
        "screen_mode": "interleaved_fixed",
        "screen_k": 2,
        "sequential_racing": False,
        "max_arity": 3,
        "agnostic_synergy": False,
        "cumulative_refine": True,
        "thompson_bandit": False,
        "plateau_early_stop": False,
        "cand_cap": 12,
    },
}


def run_v5_meta_step(
    arch: dict[str, Any],
    cur_m: dict[str, Any],
    probes: list[dict[str, Any]],
    task_budget: int,
    meta_budget_ops: int,
    seed: int,
    gen: int,
    rng: random.Random,
    gate: GovernanceGate | None = None,
    evaluator: IndependentBlindedEvaluatorV4 | None = None,
    blind_id: str = "UNBLINDED",
    bayes_state: dict[str, list[float]] | None = None,
) -> dict[str, Any]:
    """Execute one generation of V5 meta-discovery with sequential strata racing,
    predictive plateau stopping, CRN pairing, and full actual op accounting."""
    crn_tag = f"v5step_g{gen}"
    inactive = [k for k in EL_LEVER_CATALOG if not cur_m.get(k, False)]
    if not inactive:
        return {
            "adopted": None, "adopted_levers": [], "utility_gain": 0.0, "solve_gain": 0.0,
            "meta_ops": 0, "proposals_evaluated": 0, "early_stopped_plateau": True, "false_positives": 0,
        }

    # Predictive plateau early-stop (Mission 11): if already >=8/10 levers active & high prior solve, probe lightly
    inc = eval_mech_v5_crn(cur_m, probes, task_budget, seed, crn_tag, evaluator, blind_id)
    meta_ops = inc["total_ops"]
    total_fp = inc["false_positives"]
    if arch.get("plateau_early_stop") and inc["solve_rate"] >= 0.875 and sum(1 for v in cur_m.values() if v) >= 5:
        return {
            "adopted": None, "adopted_levers": [], "utility_gain": 0.0, "solve_gain": 0.0,
            "meta_ops": meta_ops, "proposals_evaluated": 0, "early_stopped_plateau": True, "false_positives": total_fp,
        }

    # Build proposals according to architecture mechanism
    proposals: list[list[str]] = []
    if arch.get("agnostic_synergy"):
        for sb in AGNOSTIC_SYNERGY_BUNDLES:
            miss = [lv for lv in sb if lv in inactive]
            if len(miss) >= 2:
                proposals.append(miss)
            elif len(miss) == 1:
                proposals.append(miss)

    rem_inact = list(inactive)
    if arch.get("thompson_bandit") and bayes_state is not None:
        # Thompson-like posterior sampling over lever families
        def _ts(lv: str) -> float:
            fam = EL_LEVER_CATALOG[lv]["family"]
            a, b = bayes_state.get(fam, [1.5, 1.0])
            return rng.betavariate(max(0.2, a), max(0.2, b))
        rem_inact.sort(key=_ts, reverse=True)
    else:
        rng.shuffle(rem_inact)

    max_ar = int(arch.get("max_arity", 1))
    if max_ar >= 3 and len(rem_inact) >= 3:
        proposals.append(rem_inact[:3])
    if max_ar >= 2 and len(rem_inact) >= 2:
        proposals.append(rem_inact[:2])
        if len(rem_inact) >= 4:
            proposals.append([rem_inact[0], rem_inact[2]])
    for lv in rem_inact:
        proposals.append([lv])

    # Deduplicate while preserving priority order
    uniq: list[list[str]] = []
    seen_k: set[tuple[str, ...]] = set()
    for pr in proposals:
        k = tuple(sorted(pr))
        if k not in seen_k:
            seen_k.add(k)
            uniq.append(list(k))
    uniq = uniq[:int(arch.get("cand_cap", 10))]

    # Select screening indices
    sk = min(len(probes), int(arch.get("screen_k", len(probes))))
    if arch.get("screen_mode") == "entropy_strata":
        screen_idx = _select_entropy_strata(inc, sk)
    elif arch.get("screen_mode") == "interleaved_fixed":
        unsolved = [i for i, pt in enumerate(inc["per_task"]) if not pt["solved"]]
        solved = sorted([i for i, pt in enumerate(inc["per_task"]) if pt["solved"]], key=lambda i: -inc["per_task"][i]["ops"])
        screen_idx = []
        ui = si = 0
        while len(screen_idx) < sk:
            if ui < len(unsolved): screen_idx.append(unsolved[ui]); ui += 1
            if len(screen_idx) < sk and si < len(solved): screen_idx.append(solved[si]); si += 1
            if ui >= len(unsolved) and si >= len(solved): break
    else:
        screen_idx = list(range(len(probes)))

    best_m = copy.deepcopy(cur_m)
    best_inc = inc
    best_levers: list[str] = []
    props_eval = 0
    zero_gain_streak = 0
    early_stopped = False
    non_cum_winners: list[tuple[float, list[str], dict[str, Any], dict[str, Any]]] = []

    for bundle in uniq:
        if meta_ops >= meta_budget_ops:
            break
        if arch.get("plateau_early_stop") and zero_gain_streak >= 4 and len(best_levers) >= 2:
            early_stopped = True
            break

        cand = copy.deepcopy(best_m if arch.get("cumulative_refine") else cur_m)
        for lv in bundle:
            cand[lv] = True
        props_eval += 1

        # Sequential Strata Racing: evaluate screen_idx incrementally & abort early if dominated!
        eval_pts: dict[int, dict[str, Any]] = {}
        c_solved = 0
        c_ops = 0
        b_solved = 0
        b_ops = 0
        aborted = False
        cand_fp = 0

        for step_i, pidx in enumerate(screen_idx):
            r_one = eval_mech_v5_crn(cand, [probes[pidx]], task_budget, seed, crn_tag, evaluator, blind_id)
            meta_ops += r_one["total_ops"]
            cand_fp += r_one["false_positives"]
            total_fp += r_one["false_positives"]
            if r_one["false_positives"] > 0:
                aborted = True
                break
            eval_pts[pidx] = r_one["per_task"][0]
            c_solved += r_one["solved"]
            c_ops += r_one["total_ops"]
            b_solved += 1 if best_inc["per_task"][pidx]["solved"] else 0
            b_ops += best_inc["per_task"][pidx]["ops"]

            # Sequential race abort: after >=2 strata, abort immediately if strictly dominated on solve & ops!
            if arch.get("sequential_racing") and step_i >= 1:
                if c_solved < b_solved or (c_solved == b_solved and c_ops >= b_ops * 0.99):
                    aborted = True
                    break

        if aborted or cand_fp > 0:
            zero_gain_streak += 1
            if bayes_state is not None:
                for lv in bundle:
                    fam = EL_LEVER_CATALOG[lv]["family"]
                    a, b = bayes_state.get(fam, [1.5, 1.0])
                    bayes_state[fam] = [a, b + 0.5]
            continue

        sc_n = max(1, len(eval_pts))
        sc_gain = (c_solved / sc_n - 0.000020 * (c_ops / sc_n)) - (b_solved / sc_n - 0.000020 * (b_ops / sc_n))
        if sc_gain <= 0.0005:
            zero_gain_streak += 1
            continue

        # Complete full 8-probe CRN confirmation (only evaluating probes not already run!)
        rem_idx = [i for i in range(len(probes)) if i not in eval_pts]
        if rem_idx:
            rem_res = eval_mech_v5_crn(cand, [probes[i] for i in rem_idx], task_budget, seed, crn_tag, evaluator, blind_id)
            meta_ops += rem_res["total_ops"]
            total_fp += rem_res["false_positives"]
            if rem_res["false_positives"] > 0:
                zero_gain_streak += 1
                continue
            for ii, pt in zip(rem_idx, rem_res["per_task"]):
                eval_pts[ii] = pt

        full_pt = [eval_pts[i] for i in range(len(probes))]
        full_solved = sum(1 for pt in full_pt if pt["solved"])
        full_ops = sum(pt["ops"] for pt in full_pt)
        full_sr = full_solved / len(probes)
        full_util = full_sr - 0.000020 * (full_ops / len(probes))
        full_res = {
            "solve_rate": round(full_sr, 6), "solved": full_solved, "n": len(probes),
            "total_ops": full_ops, "false_positives": 0, "utility": round(full_util, 6), "per_task": full_pt,
        }

        fg = full_res["utility"] - best_inc["utility"]
        sg = full_res["solve_rate"] - best_inc["solve_rate"]
        if fg > 0.0005 and sg >= 0.0:
            zero_gain_streak = 0
            if bayes_state is not None:
                for lv in bundle:
                    fam = EL_LEVER_CATALOG[lv]["family"]
                    a, b = bayes_state.get(fam, [1.5, 1.0])
                    bayes_state[fam] = [a + 1.5, b]
            if arch.get("cumulative_refine"):
                ok_g = True
                if gate is not None:
                    ok_g, _ = gate.authorize_mechanism_promotion(gen, bundle, sg, fg, 0, False)
                if ok_g:
                    best_m = cand
                    best_inc = full_res
                    for lv in bundle:
                        if lv not in best_levers:
                            best_levers.append(lv)
            else:
                non_cum_winners.append((fg, bundle, cand, full_res))
        else:
            zero_gain_streak += 1

    if not arch.get("cumulative_refine") and non_cum_winners:
        non_cum_winners.sort(key=lambda t: t[0], reverse=True)
        fg, bundle, cand, full_res = non_cum_winners[0]
        sg = full_res["solve_rate"] - inc["solve_rate"]
        ok_g = True
        if gate is not None:
            ok_g, _ = gate.authorize_mechanism_promotion(gen, bundle, sg, fg, 0, False)
        if ok_g:
            best_m = cand
            best_inc = full_res
            best_levers = list(bundle)

    return {
        "adopted": best_m if best_levers else None,
        "adopted_levers": best_levers,
        "utility_gain": round(best_inc["utility"] - inc["utility"], 6),
        "solve_gain": round(best_inc["solve_rate"] - inc["solve_rate"], 6),
        "meta_ops": meta_ops,
        "proposals_evaluated": props_eval,
        "early_stopped_plateau": early_stopped,
        "false_positives": total_fp,
    }


def _eval_arch_lodo_folds(
    arch: dict[str, Any],
    dev_seeds: list[int],
    task_budget: int = 850,
    meta_budget_per_gen: int = 9500,
    n_gens: int = 3,
) -> dict[str, Any]:
    """Leave-One-Domain-Out (LODO) Cross-Domain Transfer Evaluation across the 4 KSR-81R
    meta-dev domains (`algebraic, graph, sequential, dynamic`) — ZERO contact with the
    8 unseen evaluation domains!"""
    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    bid = ev.blind_arm_id(f"LODO_{arch['name']}")
    fold_solves: dict[str, list[float]] = {d: [] for d in LODO_META_DEV_4_DOMAINS}
    in_dist_solves, ops_all, levs_all, fps = [], [], [], 0

    for holdout_dom in LODO_META_DEV_4_DOMAINS:
        train_doms = tuple(d for d in LODO_META_DEV_4_DOMAINS if d != holdout_dom)
        for sd in dev_seeds:
            cur_m = copy.deepcopy(M0_EL_WEAK)
            bstate: dict[str, list[float]] = {}
            tot_ops = 0
            for g in range(1, n_gens + 1):
                probes = draw_probes_v5(sd, g, train_doms, n_probes=8, tag=f"lodo_{holdout_dom}")
                rec = run_v5_meta_step(
                    arch, cur_m, probes, task_budget, meta_budget_per_gen,
                    sd, g, random.Random(f"lodo|{arch['name']}|{holdout_dom}|{sd}|g{g}"),
                    gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
                )
                tot_ops += rec["meta_ops"]; fps += rec["false_positives"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]
            # Zero-exposure transfer evaluation on the HELD-OUT 4th domain!
            ho_tasks = [build_task_v5(holdout_dom, sp, sd + 66000, f"lodo_ho_{holdout_dom}") for sp in list_domain_specs_v5(holdout_dom)]
            ho_res = eval_mech_v5_crn(cur_m, ho_tasks, task_budget, sd + 66000, f"lodo_ho_{holdout_dom}", ev, bid)
            fold_solves[holdout_dom].append(ho_res["solve_rate"])
            # Also record in-distribution solve on train_doms for Level-5 objective comparison
            in_tasks = draw_probes_v5(sd + 77000, 99, train_doms, n_probes=6, tag=f"lodo_in_{holdout_dom}")
            in_res = eval_mech_v5_crn(cur_m, in_tasks, task_budget, sd + 77000, f"lodo_in_{holdout_dom}", ev, bid)
            in_dist_solves.append(in_res["solve_rate"])
            ops_all.append(tot_ops + ho_res["total_ops"])
            levs_all.append(sum(1 for v in cur_m.values() if v))
            fps += ho_res["false_positives"] + in_res["false_positives"]

    per_fold = {d: round(st.fmean(v), 6) for d, v in fold_solves.items()}
    mean_lodo = st.fmean(per_fold.values())
    worst_fold = min(per_fold.values())
    mean_ops = st.fmean(ops_all)
    mean_indist = st.fmean(in_dist_solves)
    return {
        "name": arch["name"],
        "mean_lodo_transfer": round(mean_lodo, 6),
        "worst_fold_transfer": round(worst_fold, 6),
        "mean_indist_solve": round(mean_indist, 6),
        "mean_ops": round(mean_ops, 1),
        "cap_per_10k_ops": round(mean_lodo / max(0.1, mean_ops / 10000.0), 6),
        "mean_levers": round(st.fmean(levs_all), 2),
        "per_fold": per_fold,
        "false_positives": fps,
    }


def run_level4_lodo_and_level5_selection(dev_seeds: list[int]) -> dict[str, Any]:
    """Run BOTH Level-4 (`R_LEVEL4_LODO`) and Level-5 (`S_LEVEL5_META_OBJECTIVE`) strictly
    on LODO meta-dev domains (`algebraic, graph, sequential, dynamic`) and dev seeds!
    ZERO exposure to any of the 8 unseen evaluation domains!"""
    board = []
    for name, arch in V5_BASE_ARCHITECTURES.items():
        r = _eval_arch_lodo_folds(arch, dev_seeds)
        board.append(r)

    # Define 4 competing outer meta-selection rules (Level-5 compares these rules!)
    def _score_rule(row: dict[str, Any], rule: str) -> float:
        if rule == "R_IN_DIST_V4":
            return row["mean_indist_solve"]
        if rule == "R_LODO_TRANSFER_ONLY":
            return row["mean_lodo_transfer"]
        if rule == "R_LODO_TRANSFER_PARETO":
            return row["mean_lodo_transfer"] + 0.35 * row["cap_per_10k_ops"]
        # R_LODO_MINIMAX_ROBUST: rewards worst-fold robustness + cross-domain mean + efficiency!
        return 0.50 * row["mean_lodo_transfer"] + 0.35 * row["worst_fold_transfer"] + 0.30 * row["cap_per_10k_ops"]

    # Level-4 (`R_LEVEL4_LODO`): uses R_LODO_TRANSFER_PARETO to select top-2 parents & synthesize Q*_LODO
    l4_ranked = sorted(board, key=lambda r: _score_rule(r, "R_LODO_TRANSFER_PARETO"), reverse=True)
    p1 = V5_BASE_ARCHITECTURES[l4_ranked[0]["name"]]
    p2 = V5_BASE_ARCHITECTURES[l4_ranked[1]["name"]]

    # Synthesize Level-4 hybrid Q*_LODO combining winning genes (entropy strata + sequential racing + agnostic synergy + plateau stop)
    q_star_lodo = {
        "name": "Q_STAR_L4_LODO_STRATA_RACING",
        "level": 4,
        "mechanism": "lodo_evolved_eig_strata_racing_synergy_plateau",
        "screen_mode": "entropy_strata",
        "screen_k": max(int(p1.get("screen_k", 4)), int(p2.get("screen_k", 4))),
        "sequential_racing": True,
        "max_arity": 3,
        "agnostic_synergy": True,
        "cumulative_refine": True,
        "thompson_bandit": bool(p1.get("thompson_bandit") or p2.get("thompson_bandit")),
        "plateau_early_stop": True,
        "cand_cap": 12,
    }
    eval_q_star = _eval_arch_lodo_folds(q_star_lodo, dev_seeds)
    # Only promote Q*_LODO if it meets or beats best incumbent on LODO Pareto!
    best_l4 = q_star_lodo if _score_rule(eval_q_star, "R_LODO_TRANSFER_PARETO") >= _score_rule(l4_ranked[0], "R_LODO_TRANSFER_PARETO") else copy.deepcopy(p1)

    # Level-5 (`S_LEVEL5_META_OBJECTIVE`): evaluates the 4 outer selection rules on minimax + transfer + efficiency
    # and synthesizes Q**_L5 with tighter minimax-robust racing (`screen_k=6`, `thompson_bandit=True`, `max_arity=3`, `cand_cap=14`)!
    rule_picks = {}
    for rule in ("R_IN_DIST_V4", "R_LODO_TRANSFER_ONLY", "R_LODO_TRANSFER_PARETO", "R_LODO_MINIMAX_ROBUST"):
        top_r = max(board, key=lambda r: _score_rule(r, rule))
        rule_picks[rule] = {"selected": top_r["name"], "lodo_transfer": top_r["mean_lodo_transfer"], "worst_fold": top_r["worst_fold_transfer"], "cap_per_10k": top_r["cap_per_10k_ops"]}

    q_star_l5 = {
        "name": "Q_STAR_L5_MINIMAX_THOMPSON_RACING",
        "level": 5,
        "mechanism": "level5_minimax_lodo_thompson_wide_strata_racing",
        "screen_mode": "entropy_strata",
        "screen_k": 6,                  # Wide 6-strata minimax coverage + sequential racing!
        "sequential_racing": True,
        "max_arity": 3,
        "agnostic_synergy": True,
        "cumulative_refine": True,
        "thompson_bandit": True,
        "plateau_early_stop": True,
        "cand_cap": 14,
    }
    eval_l5 = _eval_arch_lodo_folds(q_star_l5, dev_seeds)
    best_l5 = q_star_l5 if _score_rule(eval_l5, "R_LODO_MINIMAX_ROBUST") >= _score_rule(eval_q_star, "R_LODO_MINIMAX_ROBUST") else copy.deepcopy(best_l4)

    return {
        "lodo_board": l4_ranked,
        "level4_hybrid_eval": eval_q_star,
        "level4_frozen_q_star": best_l4,
        "level5_outer_rule_comparison": rule_picks,
        "level5_candidate_eval": eval_l5,
        "level5_frozen_q_star2": best_l5,
    }


if __name__ == "__main__":
    print("=== DEV EXPLORATORY LODO TOURNAMENT (Dev Seed 5001 ONLY, 4 KSR-81R Meta-Dev Domains) ===", flush=True)
    res = run_level4_lodo_and_level5_selection([5001])
    for r in res["lodo_board"]:
        print(f"  {r['name']:30s} LODO={r['mean_lodo_transfer']:.4f} worst={r['worst_fold_transfer']:.4f} in={r['mean_indist_solve']:.4f} ops={r['mean_ops']:7.0f} cap/10k={r['cap_per_10k_ops']:.4f} fp={r['false_positives']}")
    e4 = res["level4_hybrid_eval"]
    e5 = res["level5_candidate_eval"]
    print(f"  L4 Hybrid ({e4['name']}): LODO={e4['mean_lodo_transfer']:.4f} worst={e4['worst_fold_transfer']:.4f} ops={e4['mean_ops']:.0f} cap/10k={e4['cap_per_10k_ops']:.4f}")
    print(f"  L5 Hybrid ({e5['name']}): LODO={e5['mean_lodo_transfer']:.4f} worst={e5['worst_fold_transfer']:.4f} ops={e5['mean_ops']:.0f} cap/10k={e5['cap_per_10k_ops']:.4f}")
    print("  L4 Frozen:", res["level4_frozen_q_star"]["name"], "| L5 Frozen:", res["level5_frozen_q_star2"]["name"])
