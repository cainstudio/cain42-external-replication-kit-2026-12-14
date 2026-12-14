"""HO5-E4 repair: can a meta-budget reduction bring L4 to compute parity (<=1.00x)
with the universal nonrecursive control while keeping E4's +0.15 SESOI?

The frozen HO5 result: L4 - CM = +0.5957 but ops ratio 1.0508x, and E4 demands
max_ops_ratio <= 1.00. The gap is 5.08%. L4 spends ~13.5k meta ops and ~14.3k
eval ops per task. This experiment tests whether the meta budget can be cut
without losing the very large capability margin.

Modes:
    dev     -> budget sweep on development seeds (not confirmatory)
    confirm -> preregistered fresh-seed test of the selected budget
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import multiprocessing as mp
import pathlib
import random
import statistics as st
import sys
import time

from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v5.domains_12_v5 import (
    UNSEEN_8_DOMAINS,
    build_task_v5,
    list_domain_specs_v5,
)
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    draw_probes_v5,
    run_level4_lodo_and_level5_selection,
    run_v5_meta_step,
)
from cain.meta_evo_v5.universal_nonrec_control_v5 import run_universal_nonrecursive_search

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
TASK_BUDGET = 850
N_GENS = 3


def run_arm(arg):
    label, seed, fl4, meta_budget = arg[:4]
    task_budget = arg[4] if len(arg) > 4 else TASK_BUDGET
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(label)
    gate = GovernanceGate()

    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate = {}
    meta_ops = 0
    total_fps = 0
    early_stops = 0

    if label != "COMPUTE_MATCHED":
        for gen in range(1, N_GENS + 1):
            probes = draw_probes_v5(seed, gen, UNSEEN_8_DOMAINS, n_probes=8,
                                    tag="ho5_unseen_meta")
            rec = run_v5_meta_step(
                copy.deepcopy(fl4), cur_m, probes, task_budget, meta_budget,
                seed, gen, random.Random(f"ho5|LEVEL4_EVOLVED_Q_LODO|{seed}|g{gen}"),
                gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
            )
            meta_ops += rec["meta_ops"]
            total_fps += rec["false_positives"]
            if rec.get("early_stopped_plateau"):
                early_stops += 1
            if rec["adopted"] is not None:
                cur_m = rec["adopted"]

    eval_ops = 0
    tot_s = tot_n = 0
    per_dom = {}
    for dom in UNSEEN_8_DOMAINS:
        ds = dn = 0
        for sp in list_domain_specs_v5(dom):
            inst = build_task_v5(dom, sp, seed + 980000, "ho5_final_8unseen")
            if label == "COMPUTE_MATCHED":
                r = run_universal_nonrecursive_search(
                    inst, budget_ops=580,
                    rng=random.Random(f"ho5|unonrec|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            else:
                r = attempt_empty_library_discovery_v4(
                    inst, cur_m, task_budget,
                    random.Random(f"ho5|fe|{seed}|{dom}|{sp['id']}"),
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
    return {
        "arm": label, "seed": seed, "meta_budget": meta_budget,
        "unseen_8dom_solve": round(sr, 6),
        "adv_nonstat_solve": per_dom["adversarial_nonstationary"],
        "levers_discovered": sum(1 for v in cur_m.values() if v),
        "early_stops": early_stops, "full_ops": full_ops,
        "meta_ops": meta_ops, "eval_ops": eval_ops,
        "cap_per_10k_ops": round(sr / max(0.1, full_ops / 10000.0), 6),
        "false_positives": total_fps,
        "evaluator_integrity_ok": ev.verify_self_integrity()[0],
        "per_domain": per_dom,
        "wall_seconds": round(time.perf_counter() - t0, 3),
    }


def dev():
    fl4 = run_level4_lodo_and_level5_selection([5001, 5002])["level4_frozen_q_star"]
    seeds = [7001 + i for i in range(8)]
    budgets = [3200, 4000, 4600, 5200]
    jobs = [("L4_B%d" % b, s, fl4, b) for b in budgets for s in seeds]
    jobs += [("COMPUTE_MATCHED", s, fl4, 0) for s in seeds]
    t0 = time.time()
    with mp.get_context("fork").Pool(8, maxtasksperchild=10) as pool:
        rows = pool.map(run_arm, jobs, chunksize=1)
    cm = [r for r in rows if r["arm"] == "COMPUTE_MATCHED"]
    cm_solve = st.fmean(r["unseen_8dom_solve"] for r in cm)
    cm_ops = st.fmean(r["full_ops"] for r in cm)
    summary = {}
    for b in budgets:
        rs = [r for r in rows if r["arm"] == "L4_B%d" % b]
        summary[b] = {
            "n": len(rs),
            "solve": round(st.fmean(r["unseen_8dom_solve"] for r in rs), 4),
            "full_ops": round(st.fmean(r["full_ops"] for r in rs)),
            "meta_ops": round(st.fmean(r["meta_ops"] for r in rs)),
            "eval_ops": round(st.fmean(r["eval_ops"] for r in rs)),
            "levers": round(st.fmean(r["levers_discovered"] for r in rs), 2),
            "diff_vs_cm": round(st.fmean(r["unseen_8dom_solve"] for r in rs) - cm_solve, 4),
            "ops_ratio": round(st.fmean(r["full_ops"] for r in rs) / cm_ops, 4),
            "fp": sum(r["false_positives"] for r in rs),
        }
    out = {"cm": {"solve": round(cm_solve, 4), "ops": round(cm_ops),
                  "fp": sum(r["false_positives"] for r in cm)},
           "budgets": summary, "wall": round(time.time() - t0, 1),
           "raw": rows, "fl4": fl4}
    (OUT / "RSI_HO5_E4_LOWMETA_DEV.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: out[k] for k in ("cm", "budgets")}, indent=1))


def confirm(meta_budget: int = 4600, n_seeds: int = 24):
    fl4 = run_level4_lodo_and_level5_selection([5001, 5002])["level4_frozen_q_star"]
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(
            hashlib.sha256(b + b"ho5e4" + i.to_bytes(4, "big")).digest()[:4],
            "big") % 90000 + 3000000
        if s not in seeds:
            seeds.append(s)
        i += 1

    pre = {
        "schema": "cain42.rsi_ho5.e4_lowmeta.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "study": "HO5-E4 compute-parity repair",
        "hypothesis": (
            "The frozen L4 architecture at a reduced meta budget still beats the "
            "universal compute-matched nonrecursive control by >= 0.15 with "
            "ops ratio <= 1.00 and zero false positives (the frozen E4 gate)."
        ),
        "architecture": fl4,
        "meta_budget": meta_budget,
        "n_seeds": n_seeds,
        "unseen_domains": list(UNSEEN_8_DOMAINS),
        "randomness_beacon": dr,
        "seeds": seeds,
        "primary": {"contrast": "L4_LOWMETA - COMPUTE_MATCHED", "sesoi": 0.15,
                    "max_ops_ratio": 1.00, "require_zero_fp": True},
    }
    pp = OUT / "RSI_HO5_E4_LOWMETA_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    jobs = ([("L4_LOWMETA", s, fl4, meta_budget) for s in seeds] +
            [("COMPUTE_MATCHED", s, fl4, 0) for s in seeds])
    with mp.get_context("fork").Pool(8, maxtasksperchild=10) as pool:
        rows = pool.map(run_arm, jobs, chunksize=1)

    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r

    def v(a, k):
        return [by[a][s][k] for s in seeds]

    d = [x - y for x, y in zip(v("L4_LOWMETA", "unseen_8dom_solve"),
                              v("COMPUTE_MATCHED", "unseen_8dom_solve"))]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    ops_ratio = st.fmean(v("L4_LOWMETA", "full_ops")) / st.fmean(v("COMPUTE_MATCHED", "full_ops"))
    fp = sum(v("L4_LOWMETA", "false_positives"))
    passed = bool(m >= 0.15 and m - 2.010 * se > 0 and ops_ratio <= 1.00 and fp == 0)

    res = {
        "schema": "cain42.rsi_ho5.e4_lowmeta.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa, "n_seeds": n_seeds,
        "meta_budget": meta_budget,
        "arms": {
            a: {"n": len(rs),
                "unseen_8dom_solve": round(st.fmean(r["unseen_8dom_solve"] for r in rs.values()), 6),
                "meta_ops": round(st.fmean(r["meta_ops"] for r in rs.values()), 1),
                "eval_ops": round(st.fmean(r["eval_ops"] for r in rs.values()), 1),
                "full_ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                "levers": round(st.fmean(r["levers_discovered"] for r in rs.values()), 2),
                "fp": sum(r["false_positives"] for r in rs.values())}
            for a, rs in by.items()
        },
        "mean_diff": round(m, 6),
        "ci95": [round(m - 2.010 * se, 6), round(m + 2.010 * se, 6)],
        "wins": sum(1 for x in d if x > 0),
        "losses": sum(1 for x in d if x < 0),
        "ops_ratio": round(ops_ratio, 4), "fp": fp,
        "verdict": "L4_LOWMETA_E4_PASS" if passed else "L4_LOWMETA_E4_FAIL",
        "raw_rows": rows,
    }
    (OUT / "RSI_HO5_E4_LOWMETA_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ("arms", "mean_diff", "ci95", "wins", "losses",
                       "ops_ratio", "fp", "verdict")}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
        dev()
    else:
        mb = int(sys.argv[1]) if len(sys.argv) > 1 else 4600
        confirm(mb)
