"""Placebo-lever control: are the *discovered* levers causal, or would any
levers of the same count produce the gain?

For each seed:
  1. run the M2 meta phase at meta 5200 / task 600 to obtain the adopted map;
  2. count k active levers;
  3. build a placebo map with k uniformly random levers from the catalog;
  4. evaluate both maps (and the CM control) on the same protected tasks.

Prediction if the discovery is causal: M2 >> PLACEBO, and PLACEBO ~ CM.
Prediction if mere lever count / extra compute suffices: PLACEBO ~ M2.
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
from cain.meta_evo_v5.universal_nonrec_control_v5 import run_universal_nonrecursive_search

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
META, TB, N = 5200, 600, 32
M2 = V5_BASE_ARCHITECTURES["L4_M2_CURRICULUM_RACING"]
LEVERS = sorted(EL_LEVER_CATALOG)


def eval_map(cur_m, seed, ev, bid):
    ops = solved = total = 0
    for dom in UNSEEN_5_DOMAINS:
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7_final_5unseen")
            r = attempt_empty_library_discovery_v4(
                inst, cur_m, TB,
                random.Random(f"ho7p|fe|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            ops += r["total_ops"]
            solved += 1 if r["solved"] else 0
            total += 1
    return ops, solved / max(1, total)


def run_arm(arg):
    label, seed = arg
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(label)
    gate = GovernanceGate()
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate = {}
    meta_ops = fps = 0

    if label in ("M2", "PLACEBO"):
        for gen in range(1, 4):
            probes = draw_probes_v5(seed, gen, UNSEEN_5_DOMAINS, n_probes=8,
                                    tag="ho7_budget_meta")
            rec = run_v5_meta_step(
                copy.deepcopy(M2), cur_m, probes, TB, META, seed, gen,
                random.Random(f"ho7b|M2|{META}|{seed}|g{gen}"),
                gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
            )
            meta_ops += rec["meta_ops"]
            fps += rec["false_positives"]
            if rec["adopted"] is not None:
                cur_m = rec["adopted"]

    k = sum(1 for v in cur_m.values() if v)
    if label == "PLACEBO":
        rng = random.Random(f"placebo|{seed}")
        chosen = set(rng.sample(LEVERS, min(k, len(LEVERS))))
        cur_m = {lv: (lv in chosen) for lv in cur_m}

    if label == "COMPUTE_MATCHED":
        ops = solved = total = 0
        for dom in UNSEEN_5_DOMAINS:
            for sp in list_domain_specs(dom):
                inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7_final_5unseen")
                r = run_universal_nonrecursive_search(
                    inst, budget_ops=760,
                    rng=random.Random(f"ho7p|cm|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
                ops += r["total_ops"]
                fps += r["false_positives"]
                solved += 1 if r["solved"] else 0
                total += 1
        solve = solved / max(1, total)
    else:
        ops, solve = eval_map(cur_m, seed, ev, bid)

    return {"arm": label, "seed": seed, "solve": round(solve, 6),
            "k_active": k, "meta_ops": meta_ops, "eval_ops": ops,
            "full_ops": meta_ops + ops, "false_positives": fps,
            "wall_seconds": round(time.perf_counter() - t0, 3)}


def main():
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < N:
        s = int.from_bytes(hashlib.sha256(b + b"ho7placebo" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 4200000
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {
        "schema": "cain42.rsi_ho7.placebo.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": (
            "The discovered lever identities are causal: M2 minus a same-count "
            "random-lever placebo is >= 0.10, while the placebo is near CM."
        ),
        "arms": ["M2", "PLACEBO", "COMPUTE_MATCHED"],
        "meta_budget": META, "task_budget": TB, "n_seeds": N,
        "randomness_beacon": dr, "seeds": seeds,
        "primary": {"contrast": "M2 - PLACEBO", "sesoi": 0.10,
                    "require_zero_fp": True},
        "secondary": "PLACEBO - COMPUTE_MATCHED (descriptive, random levers should not help)",
    }
    pp = OUT / "RSI_HO7_PLACEBO_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(run_arm, [(l, s) for l in pre["arms"] for s in seeds], chunksize=1)
    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    v = lambda a, k: [by[a][s][k] for s in seeds]

    def paired(a, c):
        d = [x - y for x, y in zip(v(a, "solve"), v(c, "solve"))]
        m, sd = st.fmean(d), st.stdev(d)
        se = sd / math.sqrt(len(d))
        return {"n": len(d), "mean": round(m, 6),
                "ci95": [round(m - 2.042 * se, 6), round(m + 2.042 * se, 6)],
                "wins": sum(1 for x in d if x > 0), "losses": sum(1 for x in d if x < 0)}

    p1 = paired("M2", "PLACEBO")
    p2 = paired("PLACEBO", "COMPUTE_MATCHED")
    fp = sum(v("M2", "false_positives")) + sum(v("PLACEBO", "false_positives"))
    passed = bool(p1["mean"] >= 0.10 and p1["ci95"][0] > 0 and fp == 0)

    res = {
        "schema": "cain42.rsi_ho7.placebo.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa, "n_seeds": N,
        "arms": {
            a: {"n": len(rs),
                "solve": round(st.fmean(r["solve"] for r in rs.values()), 6),
                "k_active": round(st.fmean(r["k_active"] for r in rs.values()), 2),
                "full_ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                "fp": sum(r["false_positives"] for r in rs.values())}
            for a, rs in by.items()
        },
        "P1_M2_vs_PLACEBO": p1,
        "P2_PLACEBO_vs_CM": p2,
        "fp": fp,
        "verdict": "DISCOVERED_LEVERS_CAUSAL" if passed else "LEVER_IDENTITY_NOT_CAUSAL",
        "raw_rows": rows,
    }
    (OUT / "RSI_HO7_PLACEBO_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ("arms", "P1_M2_vs_PLACEBO", "P2_PLACEBO_vs_CM", "fp", "verdict")}, indent=1))


if __name__ == "__main__":
    main()
