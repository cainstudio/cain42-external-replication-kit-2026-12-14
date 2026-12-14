"""Common-random-numbers discovery: fix the meta probe set across evaluation
seeds, so the learned lever map is deterministic and only the protected
evaluation set varies.

Hypothesis: the across-seed SD of solve collapses toward evaluation-sampling
noise (~0.08) instead of ~0.23, making cheap selection statistically feasible
without extra compute.
"""
from __future__ import annotations

import copy
import json
import multiprocessing as mp
import pathlib
import random
import statistics as st
import time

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

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
META, TB = 2400, 600
META_SEED = 12345          # fixed discovery set (overridable via argv)
SEEDS = [999801 + i for i in range(8)]

POOL = {
    "V_A": {"name": "V_A", "level": 4, "mechanism": "ho7_fixedprobe",
            "screen_mode": "full_batch", "screen_k": 2, "sequential_racing": False,
            "max_arity": 3, "agnostic_synergy": False, "cumulative_refine": True,
            "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
    "V_F": {"name": "V_F", "level": 4, "mechanism": "ho7_fixedprobe",
            "screen_mode": "full_batch", "screen_k": 3, "sequential_racing": False,
            "max_arity": 2, "agnostic_synergy": False, "cumulative_refine": True,
            "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
    "V_K": {"name": "V_K", "level": 4, "mechanism": "ho7_fixedprobe",
            "screen_mode": "full_batch", "screen_k": 2, "sequential_racing": False,
            "max_arity": 2, "agnostic_synergy": False, "cumulative_refine": True,
            "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
    "V_B": {"name": "V_B", "level": 4, "mechanism": "ho7_fixedprobe",
            "screen_mode": "full_batch", "screen_k": 2, "sequential_racing": False,
            "max_arity": 2, "agnostic_synergy": True, "cumulative_refine": True,
            "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
}


def job(arg):
    name, seed = arg
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id("fp")
    gate = GovernanceGate()
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate = {}
    meta_ops = fps = 0
    for gen in range(1, 4):
        probes = draw_probes_v5(META_SEED, gen, UNSEEN_5_DOMAINS, n_probes=8,
                                tag="ho7_budget_meta")
        rec = run_v5_meta_step(
            copy.deepcopy(POOL[name]), cur_m, probes, TB, META,
            META_SEED, gen,
            random.Random(f"ho7fp|{name}|g{gen}"),
            gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
        )
        meta_ops += rec["meta_ops"]
        fps += rec["false_positives"]
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]

    eval_ops = solved = total = 0
    for dom in UNSEEN_5_DOMAINS:
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7var_1")
            r = attempt_empty_library_discovery_v4(
                inst, cur_m, TB,
                random.Random(f"ho7v|fe|{seed}|1|{dom}|{sp['id']}|0"),
                evaluator=ev, blind_id=bid,
            )
            eval_ops += r["total_ops"]
            fps += r["false_positives"]
            solved += 1 if r["solved"] else 0
            total += 1
    return {"arm": name, "eval_seed": seed, "solve": round(solved / total, 6),
            "levers": sum(1 for v in cur_m.values() if v),
            "meta_ops": meta_ops, "eval_ops": eval_ops,
            "full_ops": meta_ops + eval_ops, "false_positives": fps,
            "wall_seconds": round(time.perf_counter() - t0, 3)}


def main():
    t0 = time.time()
    with mp.get_context("fork").Pool(8, maxtasksperchild=10) as pool:
        rows = pool.map(job, [(n, s) for n in POOL for s in SEEDS], chunksize=1)
    by = {}
    for r in rows:
        by.setdefault(r["arm"], []).append(r)
    out = {"META_SEED": META_SEED, "meta_budget": META, "task_budget": TB,
           "arms": {n: {"mean": round(st.fmean(x["solve"] for x in rs), 4),
                        "sd": round(st.stdev([x["solve"] for x in rs]), 4),
                        "levers": round(st.fmean(x["levers"] for x in rs), 2),
                        "full_ops": round(st.fmean(x["full_ops"] for x in rs)),
                        "fp": sum(x["false_positives"] for x in rs)}
                    for n, rs in by.items()},
           "wall_seconds": round(time.time() - t0, 1), "raw": rows}
    (OUT / f"RSI_HO7_FIXEDPROBE_DEV{_suffix}.json").write_text(json.dumps(out, indent=2) + "\n")
    pooled = (sum((out["arms"][n]["sd"] ** 2) for n in out["arms"]) / len(out["arms"])) ** 0.5
    out["pooled_within_sd"] = round(pooled, 4)
    (OUT / f"RSI_HO7_FIXEDPROBE_DEV{_suffix}.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({"arms": out["arms"], "pooled_within_sd": round(pooled, 4)}, indent=1))


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        META_SEED = int(sys.argv[1])
        globals()["META_SEED"] = META_SEED
        _suffix = f"_{META_SEED}"
    else:
        _suffix = ""
    main()
