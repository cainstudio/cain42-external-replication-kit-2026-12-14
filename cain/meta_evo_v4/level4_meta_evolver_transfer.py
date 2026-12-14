"""RSI-HO-5: transfer-aware Level-4 successor selection.

HO-4 selected Q* by mean training solve (plus an ops bonus) and produced a
training specialist (Q* 0.6260 vs Q1 0.7173 on unseen domains).  This module
keeps the same candidate set, engine, budget and blind evaluator, and changes
only the *selection objective*: candidates are ranked by their WORST training
domain solve rate (a leave-one-domain-out proxy) with the same ops bonus.

Everything else (Q0..Q4 genomes, recombination, validation board, GovernanceGate,
IndependentBlindedEvaluatorV4) is reused unchanged from HO-4.
"""
from __future__ import annotations

import copy
import statistics as st
from typing import Any

from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.empty_lib_engine_v4 import M0_EL_WEAK
from cain.meta_evo_v4.level4_meta_evolver import (
    COMPETING_Q_ARCHITECTURES,
    TRAIN_3_DOMAINS,
    draw_el_probes,
    eval_el_mech_crn,
    run_q_architecture_step,
)


def _per_domain(per_task: list[dict[str, Any]]) -> dict[str, float]:
    by: dict[str, list[int]] = {}
    for t in per_task:
        by.setdefault(t["domain"], []).append(1 if t["solved"] else 0)
    return {d: (sum(v) / len(v) if v else 0.0) for d, v in by.items()}


def evolve_level4_q_star_transfer(
    train_seeds: list[int],
    task_budget: int = 850,
    meta_budget_per_gen: int = 10500,
    n_gens: int = 4,
    mode: str = "level4_recombine",
) -> dict[str, Any]:
    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    t_seeds = train_seeds[:max(2, len(train_seeds) // 2)]
    v_seeds = train_seeds[max(2, len(train_seeds) // 2):] or train_seeds

    def _eval_arch_on_seeds(arch: dict[str, Any], seeds_list: list[int]) -> dict[str, Any]:
        bid = ev.blind_arm_id(arch["name"])
        solves, ops_list, levs, fps = [], [], [], 0
        dom_solves: dict[str, list[float]] = {d: [] for d in TRAIN_3_DOMAINS}
        for sd in seeds_list:
            cur_m = copy.deepcopy(M0_EL_WEAK)
            fstats: dict[str, list[float]] = {}
            tot_ops = 0
            for g in range(1, n_gens + 1):
                probes = draw_el_probes(sd, g, TRAIN_3_DOMAINS, n_probes=8, tag="ho5_train")
                rec = run_q_architecture_step(
                    arch, cur_m, probes, task_budget, meta_budget_per_gen,
                    sd, g, __import__("random").Random(f"ho5|{arch['name']}|{sd}|g{g}"),
                    gate=gate, evaluator=ev, blind_id=bid, fam_stats=fstats,
                )
                tot_ops += rec["meta_ops"]
                fps += rec["false_positives"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]
            eval_probes = draw_el_probes(sd + 555, 99, TRAIN_3_DOMAINS, n_probes=12, tag="ho5_val_probe")
            er = eval_el_mech_crn(cur_m, eval_probes, task_budget, sd + 555, "ho5_eval", ev, bid)
            solves.append(er["solve_rate"])
            ops_list.append(tot_ops + er["total_ops"])
            levs.append(sum(1 for v in cur_m.values() if v))
            fps += er["false_positives"]
            pdm = _per_domain(er["per_task"])
            for d in TRAIN_3_DOMAINS:
                dom_solves[d].append(pdm.get(d, 0.0))
        mean_s = st.fmean(solves)
        mean_ops = st.fmean(ops_list)
        dom_mean = {d: round(st.fmean(v), 6) for d, v in dom_solves.items()}
        lodo_min = min(dom_mean.values()) if dom_mean else 0.0
        robust_score = lodo_min + 0.04 * (lodo_min / max(0.5, mean_ops / 10000.0))
        return {
            "name": arch["name"],
            "blind_id": bid,
            "mean_solve": round(mean_s, 6),
            "lodo_min": round(lodo_min, 6),
            "per_domain": dom_mean,
            "mean_ops": round(mean_ops, 1),
            "mean_levers": round(st.fmean(levs), 2),
            "false_positives": fps,
            "tournament_score": round(robust_score, 6),
            "selection_rule": "lodo_min + 0.04*(lodo_min/(ops/10k))",
        }

    r1_results = [_eval_arch_on_seeds(arch, t_seeds) for arch in COMPETING_Q_ARCHITECTURES.values()]
    r1_results.sort(key=lambda d: d["tournament_score"], reverse=True)
    parent1 = COMPETING_Q_ARCHITECTURES[r1_results[0]["name"]]
    parent2 = COMPETING_Q_ARCHITECTURES[r1_results[1]["name"]]

    q_hyb_a = {
        "name": "Q_STAR_TRANSFER_A",
        "screen_k": 2, "max_arity": 3, "failure_targeting": True,
        "synergy_pairing": True, "cumulative_refine": True,
        "ucb_exploration": parent1.get("ucb_exploration", False) or parent2.get("ucb_exploration", False),
        "interleaved_screen": True, "adaptive_cand_cap": 14,
    }
    q_hyb_b = {
        "name": "Q_STAR_TRANSFER_B",
        "screen_k": 3, "max_arity": 3, "failure_targeting": True,
        "synergy_pairing": True, "cumulative_refine": True,
        "ucb_exploration": True, "interleaved_screen": True, "adaptive_cand_cap": 12,
    }
    if mode == "level5_adaptive_temp":
        q_hyb_a["name"] = "Q_L5_TRANSFER_ARITY4"
        q_hyb_a["max_arity"] = 4
        q_hyb_a["adaptive_cand_cap"] = 16

    v_inc = _eval_arch_on_seeds(parent1, v_seeds)
    v_ha = _eval_arch_on_seeds(q_hyb_a, v_seeds)
    v_hb = _eval_arch_on_seeds(q_hyb_b, v_seeds)
    val_board = sorted([v_inc, v_ha, v_hb], key=lambda d: d["tournament_score"], reverse=True)
    winner_name = val_board[0]["name"]
    cand_map = {parent1["name"]: parent1, q_hyb_a["name"]: q_hyb_a, q_hyb_b["name"]: q_hyb_b}
    winner_arch = cand_map[winner_name]

    return {
        "mode": mode,
        "selection_rule": "worst-training-domain solve (LODO-min) + ops bonus",
        "round1_competing_architectures": r1_results,
        "top2_parents": [parent1["name"], parent2["name"]],
        "round2_validation_board": val_board,
        "promoted_new_hybrid": winner_name != parent1["name"],
        "evolved_q_star": winner_arch,
        "evaluator_integrity_ok": ev.verify_self_integrity()[0],
    }


if __name__ == "__main__":
    res = evolve_level4_q_star_transfer([2001, 2002, 2003, 2004])
    for r in res["round1_competing_architectures"]:
        print(f"  {r['name']:28s} mean={r['mean_solve']:.4f} lodo_min={r['lodo_min']:.4f} "
              f"per_dom={r['per_domain']} ops={r['mean_ops']:.0f} score={r['tournament_score']:.4f}")
    print("WINNER", res["evolved_q_star"]["name"], "hybrid", res["promoted_new_hybrid"])
