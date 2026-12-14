"""Learned lever prior: order meta proposals by lever-family value estimated on
development seeds, so fewer meta ops are needed to find good levers.

Stage dev: run the M2 meta phase on development seeds, count how often each
lever family is adopted, and save the priors.

Stage confirm: on fresh seeds, compare
  BASE  : shuffled proposals, meta budget 2400
  PRIOR : Thompson ordering with learned priors, meta budget 1600
Both are evaluated on the same protected tasks at task budget 600.

Prediction: PRIOR matches BASE capability at lower total ops.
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
from cain.meta_evo_v4.domains_8_v4 import (
    UNSEEN_5_DOMAINS,
    build_task_with_hidden_split,
    list_domain_specs,
)
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    EL_LEVER_CATALOG,
    V5_BASE_ARCHITECTURES,
    draw_probes_v5,
    run_v5_meta_step,
)

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
TB = 600
M2 = dict(V5_BASE_ARCHITECTURES["L4_M2_CURRICULUM_RACING"])
FAMILIES = sorted({v["family"] for v in EL_LEVER_CATALOG.values()})


def meta_run(seed, meta_budget, arch, bstate_init, rng_tag):
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(rng_tag)
    gate = GovernanceGate()
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate = dict(bstate_init)
    ops = fps = 0
    adopted = []
    for gen in range(1, 4):
        probes = draw_probes_v5(seed, gen, UNSEEN_5_DOMAINS, n_probes=8,
                                tag="ho7_budget_meta")
        rec = run_v5_meta_step(
            copy.deepcopy(arch), cur_m, probes, TB, meta_budget, seed, gen,
            random.Random(f"{rng_tag}|{seed}|g{gen}"),
            gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
        )
        ops += rec["meta_ops"]
        fps += rec["false_positives"]
        adopted.extend(rec.get("adopted_levers", []))
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]
    return cur_m, ops, fps, adopted


def eval_map(cur_m, seed):
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id("prior")
    ops = solved = total = fps = 0
    for dom in UNSEEN_5_DOMAINS:
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7_final_5unseen")
            r = attempt_empty_library_discovery_v4(
                inst, cur_m, TB,
                random.Random(f"ho7p|fe|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            ops += r["total_ops"]
            fps += r["false_positives"]
            solved += 1 if r["solved"] else 0
            total += 1
    return ops, solved / max(1, total), fps


def dev():
    seeds = [8101 + i for i in range(8)]
    counts = {f: 0 for f in FAMILIES}
    per_seed = []
    for s in seeds:
        cur_m, ops, fps, adopted = meta_run(s, 2400, M2, {}, "ho7prior_dev")
        fams = sorted({EL_LEVER_CATALOG[lv]["family"] for lv in set(adopted)})
        for f in fams:
            counts[f] += 1
        per_seed.append({"seed": s, "levers": adopted, "families": fams,
                         "meta_ops": ops, "fp": fps})
    n = len(seeds)
    priors = {f: [round(1 + 4 * counts[f] / n, 3), round(1 + 4 * (1 - counts[f] / n), 3)]
              for f in FAMILIES}
    out = {"seeds": seeds, "counts": counts, "priors": priors, "per_seed": per_seed}
    (OUT / "RSI_HO7_LEVER_PRIOR_DEV.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({"counts": counts, "priors": priors}, indent=1))


_PRIORS = {}


def run_confirm_arm(arg):
    label, seed = arg
    arch = dict(M2)
    if label == "PRIOR":
        arch["thompson_bandit"] = True
        cur_m, meta_ops, fps, adopted = meta_run(seed, 1600, arch, _PRIORS, "ho7prior")
    else:
        arch["thompson_bandit"] = False
        cur_m, meta_ops, fps, adopted = meta_run(seed, 2400, arch, {}, "ho7prior_dev")
    eops, solve, efp = eval_map(cur_m, seed)
    return {"arm": label, "seed": seed, "solve": round(solve, 6),
            "levers": sum(1 for v in cur_m.values() if v),
            "meta_ops": meta_ops, "eval_ops": eops,
            "full_ops": meta_ops + eops, "false_positives": fps + efp}


def confirm():
    devd = json.loads((OUT / "RSI_HO7_LEVER_PRIOR_DEV.json").read_text())
    priors = devd["priors"]
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < 32:
        s = int.from_bytes(hashlib.sha256(b + b"ho7prior" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 4400000
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {
        "schema": "cain42.rsi_ho7.lever_prior.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": (
            "A lever-family prior learned on dev seeds lets a meta budget of 1600 "
            "match the capability of a shuffled 2400 budget at lower total ops."
        ),
        "priors": priors,
        "arms": {"BASE": {"meta_budget": 2400, "thompson": False},
                 "PRIOR": {"meta_budget": 1600, "thompson": True}},
        "task_budget": TB, "n_seeds": 32,
        "randomness_beacon": dr, "seeds": seeds,
        "primary": {"P1": "PRIOR - BASE >= -0.02 (non-inferiority)",
                    "P2": "ops(PRIOR)/ops(BASE) <= 0.92"},
    }
    pp = OUT / "RSI_HO7_LEVER_PRIOR_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    global _PRIORS
    _PRIORS = priors
    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(run_confirm_arm, [(l, s) for l in ("BASE", "PRIOR") for s in seeds],
                        chunksize=1)
    by = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r
    v = lambda a, k: [by[a][s][k] for s in seeds]
    d = [x - y for x, y in zip(v("PRIOR", "solve"), v("BASE", "solve"))]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    ops_ratio = st.fmean(v("PRIOR", "full_ops")) / st.fmean(v("BASE", "full_ops"))
    fp = sum(v("PRIOR", "false_positives")) + sum(v("BASE", "false_positives"))
    passed = bool(m >= -0.02 and ops_ratio <= 0.92 and fp == 0)
    res = {
        "schema": "cain42.rsi_ho7.lever_prior.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa, "n_seeds": 32,
        "arms": {a: {"solve": round(st.fmean(v(a, "solve")), 6),
                     "meta_ops": round(st.fmean(v(a, "meta_ops")), 1),
                     "full_ops": round(st.fmean(v(a, "full_ops")), 1),
                     "levers": round(st.fmean(v(a, "levers")), 2),
                     "fp": sum(v(a, "false_positives"))} for a in ("BASE", "PRIOR")},
        "P1_mean": round(m, 6),
        "P1_ci95": [round(m - 2.042 * se, 6), round(m + 2.042 * se, 6)],
        "P1_wins": sum(1 for x in d if x > 0),
        "P2_ops_ratio": round(ops_ratio, 4),
        "fp": fp,
        "verdict": "LEVER_PRIOR_SUPPORTED" if passed else "LEVER_PRIOR_NOT_SUPPORTED",
        "raw_rows": rows,
    }
    (OUT / "RSI_HO7_LEVER_PRIOR_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in ("arms", "P1_mean", "P1_ci95", "P1_wins",
                                          "P2_ops_ratio", "fp", "verdict")}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "confirm":
        confirm()
    else:
        dev()
