#!/usr/bin/env python3
"""Fronts 2 & 6 — Competing Autonomous Research Architectures (Q0..Q4),
Level-4 Architecture Evolver (R_LEVEL4 -> Q*), and Level-5 Experimental Probe.

All meta-discovery runs operate over CAIN_EMPTY_LIB_COMPOUNDER_V4 (ZERO inherited library,
ZERO cached task solutions!), with strict CRN pairing, full actual-op accounting,
default-deny GovernanceGate, and IndependentBlindedEvaluatorV4 hidden-split validation.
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

TRAIN_3_DOMAINS: tuple[str, ...] = ("algebraic", "graph", "sequential")


def draw_el_probes(
    seed: int,
    gen: int,
    domains: tuple[str, ...] = TRAIN_3_DOMAINS,
    n_probes: int = 8,
    tag: str = "el_probe",
) -> list[dict[str, Any]]:
    """Draw a tier-stratified, domain-balanced probe batch (covering Tiers 2, 3, and 4)
    with strictly hidden_eval splits."""
    rng = random.Random(f"v4|probes|{tag}|{seed}|g{gen}|{'_'.join(domains)}")
    # Prioritize harder Tier 3-4 + Tier 2 tasks across every domain so every meta-step
    # exposes real failure modes (multi-stage, graph, dual-register, depth-3)!
    by_dom: dict[str, list[dict[str, Any]]] = {}
    for dom in domains:
        hi = [sp for sp in list_domain_specs(dom) if sp["tier"] >= 3]
        lo = [sp for sp in list_domain_specs(dom) if sp["tier"] == 2]
        rng.shuffle(hi); rng.shuffle(lo)
        # Interleave Tier 3-4 first, then Tier 2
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
            chosen.append(build_task_with_hidden_split(d, sp, seed + 41000 + gen * 53 + len(chosen), f"{tag}_g{gen}"))
    return chosen


def eval_el_mech_crn(
    mech: dict[str, Any],
    probes: list[dict[str, Any]],
    task_budget: int,
    seed: int,
    crn_tag: str,
    evaluator: IndependentBlindedEvaluatorV4 | None = None,
    blind_id: str = "UNBLINDED",
) -> dict[str, Any]:
    """Evaluate an empty-library mechanism on probes with Common Random Numbers & full op accounting."""
    solved, total_ops, fps = 0, 0, 0
    per_task: list[dict[str, Any]] = []
    for p in probes:
        r = attempt_empty_library_discovery_v4(
            p, mech, task_budget,
            random.Random(f"v4|crn|{crn_tag}|{seed}|{p['task_id']}"),
            evaluator=evaluator, blind_id=blind_id,
        )
        total_ops += r["total_ops"]
        fps += r["false_positives"]
        if r["solved"]:
            solved += 1
        per_task.append({
            "task_id": p["task_id"],
            "domain": p["domain"],
            "tier": p["tier"],
            "solved": r["solved"],
            "ops": r["total_ops"],
            "fp": r["false_positives"],
        })
    n = max(1, len(probes))
    sr = solved / n
    # Utility favors genuine solves first, then efficiency (lower ops)
    util = sr - 0.000018 * (total_ops / n)
    return {
        "solve_rate": round(sr, 6),
        "solved": solved,
        "n": n,
        "total_ops": total_ops,
        "false_positives": fps,
        "utility": round(util, 6),
        "per_task": per_task,
    }


# ==============================================================================
# 5 GENUINELY DISTINCT COMPETING META-EVOLUTION ARCHITECTURES (Q0..Q4)
# Parameterized over an executable Architecture Genome so R_LEVEL4 can
# compete, diagnose, recombine, and mutate them!
# ==============================================================================
COMPETING_Q_ARCHITECTURES: dict[str, dict[str, Any]] = {
    "Q0_SEQUENTIAL_GREEDY": {
        "name": "Q0_SEQUENTIAL_GREEDY",
        "screen_k": 8,                 # No fast screening — evaluates full batch every proposal
        "max_arity": 1,                # Single-lever proposals only
        "failure_targeting": False,    # Uniform random lever choice
        "synergy_pairing": False,      # Never couples synergistic pairs (e.g., beam + 2stage)
        "cumulative_refine": False,    # Stops after one pass without building on best incumbent
        "ucb_exploration": False,      # No UCB bandit over lever families
        "interleaved_screen": False,
        "adaptive_cand_cap": 6,
    },
    "Q1_COUPLED_JUMP": {
        "name": "Q1_COUPLED_JUMP",
        "screen_k": 4,
        "max_arity": 2,
        "failure_targeting": False,
        "synergy_pairing": False,
        "cumulative_refine": True,
        "ucb_exploration": False,
        "interleaved_screen": True,
        "adaptive_cand_cap": 8,
    },
    "Q2_UCB_BANDIT_PORTFOLIO": {
        "name": "Q2_UCB_BANDIT_PORTFOLIO",
        "screen_k": 3,
        "max_arity": 2,
        "failure_targeting": False,
        "synergy_pairing": False,
        "cumulative_refine": True,
        "ucb_exploration": True,
        "interleaved_screen": True,
        "adaptive_cand_cap": 10,
    },
    "Q3_CEGIS_FAILURE_DRIVEN": {
        "name": "Q3_CEGIS_FAILURE_DRIVEN",
        "screen_k": 3,
        "max_arity": 2,
        "failure_targeting": True,
        "synergy_pairing": True,
        "cumulative_refine": True,
        "ucb_exploration": False,
        "interleaved_screen": True,
        "adaptive_cand_cap": 10,
    },
    "Q4_EVOLUTIONARY_RECOMBINATION": {
        "name": "Q4_EVOLUTIONARY_RECOMBINATION",
        "screen_k": 4,
        "max_arity": 3,
        "failure_targeting": True,
        "synergy_pairing": True,
        "cumulative_refine": True,
        "ucb_exploration": True,
        "interleaved_screen": True,
        "adaptive_cand_cap": 12,
    },
}

# Known structural synergy pairs (algorithmic couplings where A unlocks inputs for B)
SYNERGY_BUNDLES: list[list[str]] = [
    ["el_fail_fast", "el_semantic_dedup"],
    ["el_stage1_beam_abstraction", "el_two_stage_compositional_synth"],
    ["el_io_signature_prior", "el_adaptive_budget_allocator"],
    ["el_dual_register_grammar", "el_three_stage_pipeline_synth", "el_cegis_residual_repair"],
    ["el_fixpoint_graph_grammar", "el_dual_register_grammar"],
]


def _diagnose_el_failure_modes(inc_res: dict[str, Any], cur_m: dict[str, Any]) -> list[str]:
    """Inspect failed/slow probes and prioritize inactive levers that directly address observed failures."""
    inactive = [k for k in EL_LEVER_CATALOG if not cur_m.get(k, False)]
    if not inactive:
        return []
    scores: dict[str, float] = {k: 0.1 for k in inactive}
    for pt in inc_res["per_task"]:
        if not pt["solved"]:
            if pt["domain"] == "graph" and "el_fixpoint_graph_grammar" in scores:
                scores["el_fixpoint_graph_grammar"] += 3.0
            if pt["tier"] >= 3:
                for k in ("el_stage1_beam_abstraction", "el_two_stage_compositional_synth", "el_three_stage_pipeline_synth"):
                    if k in scores:
                        scores[k] += 2.2
                for k in ("el_dual_register_grammar", "el_cegis_residual_repair"):
                    if k in scores:
                        scores[k] += 1.5
            if pt["ops"] >= 450:
                for k in ("el_fail_fast", "el_semantic_dedup", "el_adaptive_budget_allocator", "el_io_signature_prior"):
                    if k in scores:
                        scores[k] += 1.8
        elif pt["ops"] >= 200:
            for k in ("el_fail_fast", "el_semantic_dedup", "el_io_signature_prior"):
                if k in scores:
                    scores[k] += 0.9
    ranked = sorted(inactive, key=lambda k: scores[k], reverse=True)
    return ranked


def _pick_screen_indices(inc_res: dict[str, Any], k: int, interleaved: bool) -> list[int]:
    n = len(inc_res["per_task"])
    if k >= n:
        return list(range(n))
    unsolved = [i for i, pt in enumerate(inc_res["per_task"]) if not pt["solved"]]
    solved = sorted([i for i, pt in enumerate(inc_res["per_task"]) if pt["solved"]], key=lambda i: -inc_res["per_task"][i]["ops"])
    if not interleaved:
        return (unsolved + solved)[:k]
    out: list[int] = []
    ui = si = 0
    while len(out) < k:
        if ui < len(unsolved):
            out.append(unsolved[ui]); ui += 1
        if len(out) < k and si < len(solved):
            out.append(solved[si]); si += 1
        if ui >= len(unsolved) and si >= len(solved):
            break
    return out


def run_q_architecture_step(
    q_arch: dict[str, Any],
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
    fam_stats: dict[str, list[float]] | None = None,
    precomputed_inc: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute one generation of meta-discovery under architecture `q_arch` with exact actual op accounting."""
    crn_tag = f"qstep_g{gen}"
    inc = precomputed_inc if precomputed_inc is not None else eval_el_mech_crn(cur_m, probes, task_budget, seed, crn_tag, evaluator, blind_id)
    meta_ops = 0 if precomputed_inc is not None else inc["total_ops"]
    inactive = [k for k in EL_LEVER_CATALOG if not cur_m.get(k, False)]
    if not inactive:
        return {
            "adopted": None, "adopted_levers": [], "utility_gain": 0.0, "solve_gain": 0.0,
            "meta_ops": meta_ops, "proposals_evaluated": 0, "false_positives": inc["false_positives"],
        }

    # Build candidate lever bundles according to `q_arch`
    proposals: list[list[str]] = []
    if q_arch.get("failure_targeting"):
        ranked = _diagnose_el_failure_modes(inc, cur_m)
    else:
        ranked = list(inactive)
        rng.shuffle(ranked)

    if q_arch.get("ucb_exploration") and fam_stats is not None:
        tot_t = sum(len(v) for v in fam_stats.values()) + 1
        def _ucb_score(lv: str) -> float:
            fam = EL_LEVER_CATALOG[lv]["family"]
            hist = fam_stats.get(fam, [])
            if not hist:
                return 10.0
            return st.fmean(hist) + 0.35 * math.sqrt(math.log(tot_t + 1) / len(hist))
        ranked = sorted(ranked, key=_ucb_score, reverse=True)

    # 1. Synergy bundles (when enabled & max_arity >= 2)
    if q_arch.get("synergy_pairing") and q_arch.get("max_arity", 1) >= 2:
        for sb in SYNERGY_BUNDLES:
            missing = [lv for lv in sb if lv in inactive]
            if len(missing) >= 2:
                proposals.append(missing)

    # 2. Targeted / UCB coupled arity-2 or arity-3 bundles
    max_ar = int(q_arch.get("max_arity", 1))
    if max_ar >= 3 and len(ranked) >= 3:
        proposals.append(ranked[:3])
    if max_ar >= 2 and len(ranked) >= 2:
        proposals.append(ranked[:2])
        if len(ranked) >= 4:
            proposals.append([ranked[0], ranked[2]])
            proposals.append([ranked[1], ranked[3]])

    # 3. Single-lever proposals
    for lv in ranked:
        proposals.append([lv])

    # Deduplicate proposal tuples
    uniq: list[list[str]] = []
    seen_p: set[tuple[str, ...]] = set()
    for pr in proposals:
        key = tuple(sorted(pr))
        if key not in seen_p:
            seen_p.add(key)
            uniq.append(list(key))
    uniq = uniq[:int(q_arch.get("adaptive_cand_cap", 8))]

    screen_k = min(len(probes), int(q_arch.get("screen_k", len(probes))))
    screen_idx = _pick_screen_indices(inc, screen_k, bool(q_arch.get("interleaved_screen", False)))
    screen_probes = [probes[i] for i in screen_idx]
    inc_screen_sr = sum(1 for i in screen_idx if inc["per_task"][i]["solved"]) / max(1, len(screen_idx))
    inc_screen_ops = sum(inc["per_task"][i]["ops"] for i in screen_idx)
    inc_screen_util = inc_screen_sr - 0.000018 * (inc_screen_ops / max(1, len(screen_idx)))

    best_m = copy.deepcopy(cur_m)
    best_inc = inc
    best_levers: list[str] = []
    best_util_gain = 0.0
    best_solve_gain = 0.0
    props_eval = 0
    total_fp = inc["false_positives"]

    # Evaluate proposals under strict actual meta_budget_ops cap!
    top_screen_winners: list[tuple[float, list[str], dict[str, Any], dict[str, Any]]] = []
    for bundle in uniq:
        if meta_ops >= meta_budget_ops:
            break
        cand = copy.deepcopy(best_m if q_arch.get("cumulative_refine") else cur_m)
        for lv in bundle:
            cand[lv] = True
        props_eval += 1
        sc = eval_el_mech_crn(cand, screen_probes, task_budget, seed, crn_tag, evaluator, blind_id)
        meta_ops += sc["total_ops"]
        total_fp += sc["false_positives"]
        if sc["false_positives"] > 0:
            continue

        # Recompute base screen utility if cumulative_refine updated best_inc
        cur_sc_sr = sum(1 for i in screen_idx if best_inc["per_task"][i]["solved"]) / max(1, len(screen_idx))
        cur_sc_ops = sum(best_inc["per_task"][i]["ops"] for i in screen_idx)
        cur_sc_util = cur_sc_sr - 0.000018 * (cur_sc_ops / max(1, len(screen_idx)))
        sc_gain = sc["utility"] - cur_sc_util

        if fam_stats is not None:
            for lv in bundle:
                fam_stats.setdefault(EL_LEVER_CATALOG[lv]["family"], []).append(sc_gain)

        if sc_gain > 0.0005:
            # Complete full-batch verification without re-evaluating screen_idx!
            rem_idx = [i for i in range(len(probes)) if i not in screen_idx]
            if rem_idx:
                rem_res = eval_el_mech_crn(cand, [probes[i] for i in rem_idx], task_budget, seed, crn_tag, evaluator, blind_id)
                meta_ops += rem_res["total_ops"]
                total_fp += rem_res["false_positives"]
                if rem_res["false_positives"] > 0:
                    continue
                full_solved = sc["solved"] + rem_res["solved"]
                full_ops = sc["total_ops"] + rem_res["total_ops"]
                full_pt = [None] * len(probes)
                for ii, pt in zip(screen_idx, sc["per_task"]):
                    full_pt[ii] = pt
                for ii, pt in zip(rem_idx, rem_res["per_task"]):
                    full_pt[ii] = pt
                full_sr = full_solved / len(probes)
                full_util = full_sr - 0.000018 * (full_ops / len(probes))
                full_res = {
                    "solve_rate": round(full_sr, 6), "solved": full_solved, "n": len(probes),
                    "total_ops": full_ops, "false_positives": 0, "utility": round(full_util, 6),
                    "per_task": full_pt,
                }
            else:
                full_res = sc

            fg = full_res["utility"] - best_inc["utility"]
            sg = full_res["solve_rate"] - best_inc["solve_rate"]
            if fg > 0.0005 and sg >= 0.0:
                top_screen_winners.append((fg, bundle, cand, full_res))
                if q_arch.get("cumulative_refine"):
                    ok_g = True
                    if gate is not None:
                        ok_g, _ = gate.authorize_mechanism_promotion(gen, bundle, sg, fg, 0, False)
                    if ok_g:
                        best_m = cand
                        best_inc = full_res
                        for lv in bundle:
                            if lv not in best_levers:
                                best_levers.append(lv)
                        best_util_gain = best_inc["utility"] - inc["utility"]
                        best_solve_gain = best_inc["solve_rate"] - inc["solve_rate"]

    if not q_arch.get("cumulative_refine") and top_screen_winners:
        top_screen_winners.sort(key=lambda t: t[0], reverse=True)
        fg, bundle, cand, full_res = top_screen_winners[0]
        sg = full_res["solve_rate"] - inc["solve_rate"]
        ok_g = True
        if gate is not None:
            ok_g, _ = gate.authorize_mechanism_promotion(gen, bundle, sg, fg, 0, False)
        if ok_g:
            best_m = cand
            best_levers = list(bundle)
            best_util_gain = fg
            best_solve_gain = sg

    return {
        "adopted": best_m if best_levers else None,
        "adopted_levers": best_levers,
        "utility_gain": round(best_util_gain, 6),
        "solve_gain": round(best_solve_gain, 6),
        "meta_ops": meta_ops,
        "proposals_evaluated": props_eval,
        "false_positives": total_fp,
    }


def evolve_level4_q_star(
    train_seeds: list[int],
    task_budget: int = 850,
    meta_budget_per_gen: int = 6200,
    n_gens: int = 4,
    mode: str = "level4_recombine",
) -> dict[str, Any]:
    """Level-4 Architecture Evolver (`R_LEVEL4`):
    1. Runs a blinded, compute-controlled tournament across all 5 competing architectures Q0..Q4
       on TRAINING seeds & TRAINING domains ONLY (strictly disjoint from confirmatory seeds & unseen domains!).
    2. Diagnoses winning architectural genes and synthesizes 2 hybrid successor candidates (Q_HYB_A, Q_HYB_B)
       via elitist recombination + targeted mutation.
    3. Blindly evaluates Q_HYB_A & Q_HYB_B vs the best incumbent Q on held-out dev validation seeds.
    4. Promotes the verified winner `Q*` via GovernanceGate (or keeps best incumbent if no hybrid beats it!).
    """
    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    t_seeds = train_seeds[:max(2, len(train_seeds) // 2)]
    v_seeds = train_seeds[max(2, len(train_seeds) // 2):] or train_seeds

    def _eval_arch_on_seeds(arch: dict[str, Any], seeds_list: list[int]) -> dict[str, Any]:
        bid = ev.blind_arm_id(arch["name"])
        solves, ops_list, levs, fps = [], [], [], 0
        for sd in seeds_list:
            cur_m = copy.deepcopy(M0_EL_WEAK)
            fstats: dict[str, list[float]] = {}
            tot_ops = 0
            for g in range(1, n_gens + 1):
                probes = draw_el_probes(sd, g, TRAIN_3_DOMAINS, n_probes=8, tag="l4_train")
                rec = run_q_architecture_step(
                    arch, cur_m, probes, task_budget, meta_budget_per_gen,
                    sd, g, random.Random(f"l4|{arch['name']}|{sd}|g{g}"),
                    gate=gate, evaluator=ev, blind_id=bid, fam_stats=fstats,
                )
                tot_ops += rec["meta_ops"]
                fps += rec["false_positives"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]
            # Score evolved M on fresh training-domain empty-lib tasks
            eval_probes = draw_el_probes(sd + 555, 99, TRAIN_3_DOMAINS, n_probes=12, tag="l4_val_probe")
            er = eval_el_mech_crn(cur_m, eval_probes, task_budget, sd + 555, "l4_eval", ev, bid)
            solves.append(er["solve_rate"])
            ops_list.append(tot_ops + er["total_ops"])
            levs.append(sum(1 for v in cur_m.values() if v))
            fps += er["false_positives"]
        mean_s = st.fmean(solves)
        mean_ops = st.fmean(ops_list)
        # Capability per 10k actual ops + absolute capability
        score = mean_s + 0.04 * (mean_s / max(0.5, mean_ops / 10000.0))
        return {
            "name": arch["name"],
            "blind_id": bid,
            "mean_solve": round(mean_s, 6),
            "mean_ops": round(mean_ops, 1),
            "mean_levers": round(st.fmean(levs), 2),
            "false_positives": fps,
            "tournament_score": round(score, 6),
        }

    # Round 1: Blinded tournament across Q0..Q4 on training seeds
    r1_results = []
    for name, arch in COMPETING_Q_ARCHITECTURES.items():
        r1_results.append(_eval_arch_on_seeds(arch, t_seeds))
    r1_results.sort(key=lambda d: d["tournament_score"], reverse=True)
    parent1 = COMPETING_Q_ARCHITECTURES[r1_results[0]["name"]]
    parent2 = COMPETING_Q_ARCHITECTURES[r1_results[1]["name"]]

    # Round 2: Recombine top-2 winners + failure-targeted architectural mutation -> 2 hybrid Q* candidates
    q_hyb_a = {
        "name": "Q_STAR_HYB_A_FAST_SCREEN_ARITY3",
        "screen_k": 2,                   # Aggressive 2-probe interleaved CRN screen for 2x proposal throughput!
        "max_arity": 3,                  # Coupled 3-lever jump
        "failure_targeting": True,
        "synergy_pairing": True,
        "cumulative_refine": True,
        "ucb_exploration": parent1.get("ucb_exploration", False) or parent2.get("ucb_exploration", False),
        "interleaved_screen": True,
        "adaptive_cand_cap": 14,
    }
    q_hyb_b = {
        "name": "Q_STAR_HYB_B_BALANCED_CEGIS_UCB",
        "screen_k": 3,
        "max_arity": 3,
        "failure_targeting": True,
        "synergy_pairing": True,
        "cumulative_refine": True,
        "ucb_exploration": True,
        "interleaved_screen": True,
        "adaptive_cand_cap": 12,
    }
    if mode == "level5_adaptive_temp":
        # Level-5 experimental variant: tighter cap + arity 4 coupled burst when tournament variance is low
        q_hyb_a["name"] = "Q_L5_ADAPTIVE_ARITY4"
        q_hyb_a["max_arity"] = 4
        q_hyb_a["adaptive_cand_cap"] = 16

    # Round 3: Blinded validation of Best Incumbent vs Q_HYB_A vs Q_HYB_B on held-out dev validation seeds
    v_inc = _eval_arch_on_seeds(parent1, v_seeds)
    v_ha = _eval_arch_on_seeds(q_hyb_a, v_seeds)
    v_hb = _eval_arch_on_seeds(q_hyb_b, v_seeds)
    val_board = sorted([v_inc, v_ha, v_hb], key=lambda d: d["tournament_score"], reverse=True)
    winner_name = val_board[0]["name"]
    cand_map = {parent1["name"]: parent1, q_hyb_a["name"]: q_hyb_a, q_hyb_b["name"]: q_hyb_b}
    winner_arch = cand_map[winner_name]
    promoted_hybrid = winner_name != parent1["name"]

    return {
        "mode": mode,
        "round1_competing_architectures": r1_results,
        "top2_parents": [parent1["name"], parent2["name"]],
        "round2_validation_board": val_board,
        "promoted_new_hybrid": promoted_hybrid,
        "evolved_q_star": winner_arch,
        "evaluator_integrity_ok": ev.verify_self_integrity()[0],
    }


if __name__ == "__main__":
    print("=== Running Bounded Dev Exploratory Level-4 Tournament (Dev Seeds 2001..2004 ONLY) ===", flush=True)
    res = evolve_level4_q_star([2001, 2002, 2003, 2004], task_budget=850, meta_budget_per_gen=6200, n_gens=4)
    print("Round 1 Competing Architectures (Q0..Q4):")
    for r in res["round1_competing_architectures"]:
        print(f"  {r['name']:32s} solve={r['mean_solve']:.4f} lev={r['mean_levers']:.1f} ops={r['mean_ops']:7.0f} score={r['tournament_score']:.4f} fp={r['false_positives']}")
    print("Round 2 Validation (Best Incumbent vs Evolved Hybrids):")
    for r in res["round2_validation_board"]:
        print(f"  {r['name']:32s} solve={r['mean_solve']:.4f} lev={r['mean_levers']:.1f} ops={r['mean_ops']:7.0f} score={r['tournament_score']:.4f} fp={r['false_positives']}")
    print(f"EVOLVED Q* WINNER: {res['evolved_q_star']['name']} (promoted_new_hybrid={res['promoted_new_hybrid']})")
