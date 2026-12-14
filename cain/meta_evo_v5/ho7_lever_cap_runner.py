"""HO7 lever-cap pilot: prune active levers after meta training and re-evaluate.

The HO7 compute gap was concentrated in evaluation ops, not meta ops. This
pilot tests whether keeping only the top-K active levers preserves capability
while reducing evaluation cost.
"""
from __future__ import annotations
import copy, random, time
from typing import Any
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.domains_8_v4 import (UNSEEN_5_DOMAINS,
    build_task_with_hidden_split, list_domain_specs)
from cain.meta_evo_v4.empty_lib_engine_v4 import M0_EL_WEAK, attempt_empty_library_discovery_v4
from cain.meta_evo_v5.lodo_meta_evolver_v5 import draw_probes_v5, run_v5_meta_step
from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate


def run_cap(args: tuple[int, dict[str, Any], int, int]) -> dict[str, Any]:
    seed, arch, meta_budget, cap_k = args
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(f"cap{cap_k}")
    gate = GovernanceGate()
    task_budget, n_gens = 850, 3
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate: dict[str, list[float]] = {}
    meta_ops = total_fps = 0
    order: list[str] = []
    for gen in range(1, n_gens + 1):
        probes = draw_probes_v5(seed, gen, UNSEEN_5_DOMAINS, n_probes=8,
                                tag="ho7_cap_meta")
        rec = run_v5_meta_step(copy.deepcopy(arch), cur_m, probes, task_budget,
                               meta_budget, seed, gen,
                               random.Random(f"ho7c|{cap_k}|{seed}|g{gen}"),
                               gate=gate, evaluator=ev, blind_id=bid,
                               bayes_state=bstate)
        meta_ops += rec["meta_ops"]
        total_fps += rec["false_positives"]
        for lv in rec.get("adopted_levers", []):
            if lv not in order:
                order.append(lv)
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]
    active = [l for l, v in cur_m.items() if v]
    # Keep the most recently adopted active levers first.
    ranked = [l for l in reversed(order) if l in active]
    ranked += [l for l in active if l not in ranked]
    keep = set(ranked[:cap_k]) if cap_k >= 0 else set(active)
    cur_m = {l: (l in keep) for l in cur_m}

    eval_ops = tot_s = tot_n = 0
    per_dom: dict[str, float] = {}
    for dom in UNSEEN_5_DOMAINS:
        ds = dn = 0
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7_cap_final")
            r = attempt_empty_library_discovery_v4(
                inst, cur_m, task_budget,
                random.Random(f"ho7c|fe|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            eval_ops += r["total_ops"]
            total_fps += r["false_positives"]
            dn += 1; tot_n += 1
            if r["solved"]:
                ds += 1; tot_s += 1
        per_dom[dom] = round(ds / max(1, dn), 6)
    full_ops = meta_ops + eval_ops
    sr = tot_s / max(1, tot_n)
    return {"cap_k": cap_k, "seed": seed, "unseen_5dom_solve": round(sr, 6),
            "full_ops": full_ops, "meta_ops": meta_ops, "eval_ops": eval_ops,
            "levers": len(keep), "false_positives": total_fps,
            "per_domain": per_dom, "wall_seconds": round(time.perf_counter() - t0, 3)}
