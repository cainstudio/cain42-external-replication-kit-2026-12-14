"""Annealed per-generation compute budget: a new efficiency primitive.

Fixed adaptive budgets (600) beat 850, but they apply the same cap to every
generation. Hypothesis: exploration early wants a larger cap, exploitation late
wants a smaller one. Annealing (850 -> 720 -> 600 for meta generations 1..3,
final eval at 600) should preserve or improve capability at no extra ops.

This module provides a tunable runner and is used first on M2 development seeds.
"""
from __future__ import annotations

import copy
import random
import time
from typing import Any

from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.domains_8_v4 import (
    UNSEEN_5_DOMAINS,
    build_task_with_hidden_split,
    list_domain_specs,
)
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v5.lodo_meta_evolver_v5 import draw_probes_v5, run_v5_meta_step


def run_annealed(args: tuple) -> dict[str, Any]:
    arm, seed, arch, meta_budget, schedule = args
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(arm)
    gate = GovernanceGate()
    n_gens = len(schedule)
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate: dict[str, list[float]] = {}
    meta_ops = total_fps = 0
    per_gen_tb = []

    for gen in range(1, n_gens + 1):
        tb = int(schedule[gen - 1])
        per_gen_tb.append(tb)
        probes = draw_probes_v5(seed, gen, UNSEEN_5_DOMAINS, n_probes=8,
                                tag="ho7_budget_meta")
        rec = run_v5_meta_step(
            copy.deepcopy(arch), cur_m, probes, tb, meta_budget,
            seed, gen, random.Random(f"ho7a|{arm}|{meta_budget}|{seed}|g{gen}"),
            gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
        )
        meta_ops += rec["meta_ops"]
        total_fps += rec["false_positives"]
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]

    final_tb = int(schedule[-1])
    eval_ops = tot_s = tot_n = 0
    per_dom: dict[str, float] = {}
    for dom in UNSEEN_5_DOMAINS:
        ds = dn = 0
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7_final_5unseen")
            r = attempt_empty_library_discovery_v4(
                inst, cur_m, final_tb,
                random.Random(f"ho7a|fe|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            eval_ops += r["total_ops"]
            total_fps += r["false_positives"]
            dn += 1
            tot_n += 1
            if r["solved"]:
                ds += 1
                tot_s += 1
        per_dom[dom] = round(ds / max(1, dn), 6)

    full_ops = meta_ops + eval_ops
    sr = tot_s / max(1, tot_n)
    return {"arm": arm, "seed": seed, "schedule": list(schedule),
            "meta_budget": meta_budget,
            "unseen_5dom_solve": round(sr, 6), "full_ops": full_ops,
            "meta_ops": meta_ops, "eval_ops": eval_ops,
            "false_positives": total_fps, "per_domain": per_dom,
            "levers_discovered": sum(1 for v in cur_m.values() if v),
            "wall_seconds": round(time.perf_counter() - t0, 3)}
