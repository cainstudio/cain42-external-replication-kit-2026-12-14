"""Measurement study: does enlarging the per-evaluation task suite reduce
selection variance enough to make cheap selection reliable?

For a fixed architecture pool and fresh seeds, evaluate each arm with
M independent instance draws per domain (M in {1,2,4}), so the number of tasks
per run is 42*M. Measure:
  - within-arm across-seed SD of solve,
  - paired-difference SD between arms,
  - total evaluation ops.
Then fit the scaling exponent and compute the cost to reach a target precision.

Usage: python3 ho7_variance_study.py <M>
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import pathlib
import statistics as st
import sys
import time

from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.lodo_meta_evolver_v5 import V5_BASE_ARCHITECTURES

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
META, TB = 2400, 600
N_SEEDS = 8
SEEDS = [999801 + i for i in range(N_SEEDS)]

POOL = {
    "V_A": {"name": "V_A", "level": 4, "mechanism": "ho7_variance",
            "screen_mode": "full_batch", "screen_k": 2, "sequential_racing": False,
            "max_arity": 3, "agnostic_synergy": False, "cumulative_refine": True,
            "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
    "V_F": {"name": "V_F", "level": 4, "mechanism": "ho7_variance",
            "screen_mode": "full_batch", "screen_k": 3, "sequential_racing": False,
            "max_arity": 2, "agnostic_synergy": False, "cumulative_refine": True,
            "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
    "V_K": {"name": "V_K", "level": 4, "mechanism": "ho7_variance",
            "screen_mode": "full_batch", "screen_k": 2, "sequential_racing": False,
            "max_arity": 2, "agnostic_synergy": False, "cumulative_refine": True,
            "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
    "V_B": {"name": "V_B", "level": 4, "mechanism": "ho7_variance",
            "screen_mode": "full_batch", "screen_k": 2, "sequential_racing": False,
            "max_arity": 2, "agnostic_synergy": True, "cumulative_refine": True,
            "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
}


def job(arg):
    name, seed, mult = arg
    # run_budgeted evaluates 42 tasks; a wrapper multiplies instance draws by
    # re-running with shifted instance seeds and averaging is not possible
    # without editing the runner, so we call a local expanded evaluator here.
    from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
    from cain.meta_evo_v4.domains_8_v4 import (UNSEEN_5_DOMAINS,
        build_task_with_hidden_split, list_domain_specs)
    from cain.meta_evo_v4.empty_lib_engine_v4 import M0_EL_WEAK, attempt_empty_library_discovery_v4
    from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
    from cain.meta_evo_v5.lodo_meta_evolver_v5 import draw_probes_v5, run_v5_meta_step
    import copy, random, time as _t

    t0 = _t.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(f"var{mult}")
    gate = GovernanceGate()
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate = {}
    meta_ops = fps = 0
    arch = POOL[name]
    for gen in range(1, 4):
        probes = draw_probes_v5(seed, gen, UNSEEN_5_DOMAINS, n_probes=8,
                                tag="ho7_budget_meta")
        rec = run_v5_meta_step(copy.deepcopy(arch), cur_m, probes, TB, META,
                               seed, gen, random.Random(f"ho7v|{name}|{seed}|g{gen}"),
                               gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate)
        meta_ops += rec["meta_ops"]
        fps += rec["false_positives"]
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]

    eval_ops = solved = total = 0
    for dom in UNSEEN_5_DOMAINS:
        specs = list_domain_specs(dom)
        for j in range(mult):
            for sp in specs:
                inst = build_task_with_hidden_split(dom, sp, seed + 991000 + j * 7919,
                                                    f"ho7var_{mult}")
                r = attempt_empty_library_discovery_v4(
                    inst, cur_m, TB,
                    random.Random(f"ho7v|fe|{seed}|{mult}|{dom}|{sp['id']}|{j}"),
                    evaluator=ev, blind_id=bid)
                eval_ops += r["total_ops"]
                fps += r["false_positives"]
                solved += 1 if r["solved"] else 0
                total += 1
    return {"arm": name, "seed": seed, "mult": mult,
            "solve": round(solved / max(1, total), 6),
            "tasks": total, "eval_ops": eval_ops,
            "full_ops": meta_ops + eval_ops, "false_positives": fps,
            "levers": sum(1 for v in cur_m.values() if v),
            "wall_seconds": round(_t.perf_counter() - t0, 3)}


def main(mult):
    t0 = time.time()
    jobs = [(n, s, mult) for n in POOL for s in SEEDS]
    with mp.get_context("fork").Pool(8, maxtasksperchild=10) as pool:
        rows = pool.map(job, jobs, chunksize=1)
    by = {}
    for r in rows:
        by.setdefault(r["arm"], []).append(r)
    sds = {n: st.stdev([x["solve"] for x in rs]) for n, rs in by.items()}
    means = {n: st.fmean([x["solve"] for x in rs]) for n, rs in by.items()}
    pairs = {}
    names = sorted(POOL)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            ra = {x["seed"]: x["solve"] for x in by[a]}
            rb = {x["seed"]: x["solve"] for x in by[b]}
            d = [ra[s] - rb[s] for s in SEEDS]
            pairs[f"{a}-{b}"] = round(st.stdev(d), 4)
    out = {"mult": mult, "tasks_per_run": rows[0]["tasks"],
           "seeds": SEEDS,
           "within_arm_sd": {n: round(v, 4) for n, v in sds.items()},
           "means": {n: round(v, 4) for n, v in means.items()},
           "paired_sd": pairs,
           "mean_full_ops": round(st.fmean(r["full_ops"] for r in rows), 1),
           "mean_eval_ops": round(st.fmean(r["eval_ops"] for r in rows), 1),
           "fp": sum(r["false_positives"] for r in rows),
           "wall_seconds": round(time.time() - t0, 1),
           "raw": rows}
    (OUT / f"RSI_HO7_VARIANCE_M{mult}.json").write_text(json.dumps(out, indent=2) + "\n")
    pooled = math.sqrt(st.fmean([v * v for v in sds.values()]))
    print(json.dumps({"mult": mult, "tasks_per_run": out["tasks_per_run"],
                      "pooled_within_sd": round(pooled, 4),
                      "within_sd": out["within_arm_sd"],
                      "paired_sd": pairs,
                      "mean_full_ops": out["mean_full_ops"]}, indent=1))


if __name__ == "__main__":
    main(int(sys.argv[1]))
