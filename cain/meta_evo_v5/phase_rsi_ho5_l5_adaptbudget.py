"""Does Level 5 beat Level 4 once the adaptive per-task budget is applied?

Frozen HO5 at task_budget 850: L5 - L4 = 0.0000 (plateau), so Level 5 was
declared not supported. The adaptive-budget result showed that a tighter search
cap changes the capability/cost regime for lever-rich architectures.

Hypothesis: with task_budget 720 the frozen L5 architecture extracts a real
advantage over the frozen L4 architecture at <= 1.05x ops (the frozen HO5
Level-5 endpoint), with zero false positives.

This is a new variant test; it does not rewrite the frozen L5 result.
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

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
META, TB, N = 5200, 720, 32


def run_level(arg):
    label, seed, arch, meta_budget, task_budget = arg
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(label)
    gate = GovernanceGate()
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate = {}
    meta_ops = total_fps = early_stops = 0

    for gen in range(1, 4):
        probes = draw_probes_v5(seed, gen, UNSEEN_8_DOMAINS, n_probes=8,
                                tag="ho5_unseen_meta")
        rec = run_v5_meta_step(
            copy.deepcopy(arch), cur_m, probes, task_budget, meta_budget,
            seed, gen, random.Random(f"ho5|{label}|{seed}|g{gen}"),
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
    return {"arm": label, "seed": seed, "unseen_8dom_solve": round(sr, 6),
            "levers_discovered": sum(1 for v in cur_m.values() if v),
            "early_stops": early_stops, "full_ops": full_ops,
            "meta_ops": meta_ops, "eval_ops": eval_ops,
            "false_positives": total_fps,
            "evaluator_integrity_ok": ev.verify_self_integrity()[0],
            "per_domain": per_dom,
            "wall_seconds": round(time.perf_counter() - t0, 3)}


def main():
    fl = run_level4_lodo_and_level5_selection([5001, 5002])
    fl4 = fl["level4_frozen_q_star"]
    fl5 = fl["level5_frozen_q_star2"]
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < N:
        s = int.from_bytes(
            hashlib.sha256(b + b"ho5l5ab" + i.to_bytes(4, "big")).digest()[:4],
            "big") % 90000 + 3300000
        if s not in seeds:
            seeds.append(s)
        i += 1

    pre = {
        "schema": "cain42.rsi_ho5.l5_adaptbudget.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": (
            "At task_budget 720 and meta_budget 5200, the frozen L5 architecture "
            "beats the frozen L4 architecture by >= 0.02 at <= 1.05x ops with 0 FP."
        ),
        "frozen_l4": fl4, "frozen_l5": fl5,
        "meta_budget": META, "task_budget": TB, "n_seeds": N,
        "randomness_beacon": dr, "seeds": seeds,
        "primary": {"contrast": "L5_AB720 - L4_AB720", "sesoi": 0.02,
                    "max_ops_ratio": 1.05, "require_zero_fp": True},
        "note": "Frozen HO5 L5-L4=0.0000 at task_budget 850 is preserved.",
    }
    pp = OUT / "RSI_HO5_L5_ADAPTBUDGET_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    jobs = ([("L5_AB720", s, fl5, META, TB) for s in seeds] +
            [("L4_AB720", s, fl4, META, TB) for s in seeds])
    with mp.get_context("fork").Pool(8, maxtasksperchild=10) as pool:
        rows = pool.map(run_level, jobs, chunksize=1)

    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r

    def v(a, k):
        return [by[a][s][k] for s in seeds]

    d = [x - y for x, y in zip(v("L5_AB720", "unseen_8dom_solve"),
                              v("L4_AB720", "unseen_8dom_solve"))]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    ops = (st.fmean(v("L5_AB720", "full_ops")) /
           st.fmean(v("L4_AB720", "full_ops")))
    fp = sum(v("L5_AB720", "false_positives"))
    passed = bool(m >= 0.02 and m - 2.042 * se > 0 and ops <= 1.05 and fp == 0)

    res = {
        "schema": "cain42.rsi_ho5.l5_adaptbudget.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa, "n_seeds": N,
        "meta_budget": META, "task_budget": TB,
        "arms": {
            a: {"n": len(rs),
                "unseen_8dom_solve": round(st.fmean(r["unseen_8dom_solve"] for r in rs.values()), 6),
                "levers": round(st.fmean(r["levers_discovered"] for r in rs.values()), 2),
                "full_ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                "fp": sum(r["false_positives"] for r in rs.values())}
            for a, rs in by.items()
        },
        "mean_diff": round(m, 6),
        "ci95": [round(m - 2.042 * se, 6), round(m + 2.042 * se, 6)],
        "wins": sum(1 for x in d if x > 0), "losses": sum(1 for x in d if x < 0),
        "ops_ratio": round(ops, 4), "fp": fp,
        "verdict": "L5_AB720_BEATS_L4" if passed else "L5_AB720_PLATEAUS_OR_BELOW",
        "raw_rows": rows,
    }
    (OUT / "RSI_HO5_L5_ADAPTBUDGET_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ("arms", "mean_diff", "ci95", "wins", "losses",
                       "ops_ratio", "fp", "verdict")}, indent=1))


if __name__ == "__main__":
    main()
