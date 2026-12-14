"""Transfer test: does M2_AB600 beat CM on four domains never used in its meta phase?

M2_AB600's meta probes are drawn from UNSEEN_5_DOMAINS. The four remaining
domains (algebraic, graph, sequential, dynamic) are entirely outside that probe
distribution. Evaluating there tests cross-family generalization, not the
in-distribution comparison that produced the +0.43 result.

Primary (preregistered): M2_AB600 - CM >= 0.03, CI low > 0, ops <= 1.10, 0 FP,
on the 4 transfer domains.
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
from cain.meta_evo_v4.domains_8_v4 import UNSEEN_5_DOMAINS
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v5.domains_12_v5 import build_task_v5, list_domain_specs_v5
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    V5_BASE_ARCHITECTURES,
    draw_probes_v5,
    run_v5_meta_step,
)
from cain.meta_evo_v5.universal_nonrec_control_v5 import run_universal_nonrecursive_search

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
TRANSFER = ("algebraic", "graph", "sequential", "dynamic")
META, TB, N = 5200, 600, 32
M2 = V5_BASE_ARCHITECTURES["L4_M2_CURRICULUM_RACING"]


def run_arm(arg):
    label, seed = arg
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(label)
    gate = GovernanceGate()
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate = {}
    meta_ops = fps = 0

    if label == "M2_AB600":
        for gen in range(1, 4):
            probes = draw_probes_v5(seed, gen, UNSEEN_5_DOMAINS, n_probes=8,
                                    tag="ho7_budget_meta")
            rec = run_v5_meta_step(
                copy.deepcopy(M2), cur_m, probes, _TB, META, seed, gen,
                random.Random(f"ho7b|M2_AB600|{META}|{seed}|g{gen}"),
                gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
            )
            meta_ops += rec["meta_ops"]
            fps += rec["false_positives"]
            if rec["adopted"] is not None:
                cur_m = rec["adopted"]

    eval_ops = tot_s = tot_n = 0
    per_dom = {}
    for dom in TRANSFER:
        ds = dn = 0
        for sp in list_domain_specs_v5(dom):
            inst = build_task_v5(dom, sp, seed + 991000, "ho7_transfer_4")
            if label == "M2_AB600":
                r = attempt_empty_library_discovery_v4(
                    inst, cur_m, _TB,
                    random.Random(f"ho7tr|fe|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            else:
                r = run_universal_nonrecursive_search(
                    inst, budget_ops=760,
                    rng=random.Random(f"ho7tr|cm|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            eval_ops += r["total_ops"]
            fps += r["false_positives"]
            dn += 1
            tot_n += 1
            if r["solved"]:
                ds += 1
                tot_s += 1
        per_dom[dom] = round(ds / max(1, dn), 6)

    return {"arm": label, "seed": seed,
            "transfer_solve": round(tot_s / max(1, tot_n), 6),
            "meta_ops": meta_ops, "eval_ops": eval_ops,
            "full_ops": meta_ops + eval_ops,
            "levers_discovered": sum(1 for v in cur_m.values() if v),
            "false_positives": fps, "per_domain": per_dom,
            "wall_seconds": round(time.perf_counter() - t0, 3)}


def run(tag, base, stem, expect, tb=TB):
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < N:
        s = int.from_bytes(
            hashlib.sha256(b + tag.encode() + i.to_bytes(4, "big")).digest()[:4],
            "big") % 90000 + base
        if s not in seeds:
            seeds.append(s)
        i += 1
    global _TB
    _TB = tb
    pre = {
        "schema": "cain42.rsi_ho7.transfer.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": (
            "M2_AB600 retains >= 0.03 advantage over CM on four domains never "
            "used in its meta probes, at <= 1.10x ops, zero FP."
        ),
        "transfer_domains": list(TRANSFER),
        "meta_probe_domains": list(UNSEEN_5_DOMAINS),
        "architecture": M2, "meta_budget": META, "task_budget": tb,
        "n_seeds": N, "randomness_beacon": dr, "seeds": seeds,
        "primary": {"contrast": "M2_AB600 - COMPUTE_MATCHED", "sesoi": 0.03,
                    "max_ops_ratio": 1.10, "require_zero_fp": True},
    }
    pp = OUT / f"RSI_HO7_TRANSFER_{stem}PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(run_arm, [(l, s) for l in ("M2_AB600", "COMPUTE_MATCHED")
                                  for s in seeds], chunksize=1)
    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    v = lambda a, k: [by[a][s][k] for s in seeds]
    d = [x - y for x, y in zip(v("M2_AB600", "transfer_solve"),
                               v("COMPUTE_MATCHED", "transfer_solve"))]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    ops = (st.fmean(v("M2_AB600", "full_ops")) /
           st.fmean(v("COMPUTE_MATCHED", "full_ops")))
    fp = sum(v("M2_AB600", "false_positives"))
    passed = bool(m >= 0.03 and m - 2.042 * se > 0 and ops <= 1.10 and fp == 0)
    res = {
        "schema": "cain42.rsi_ho7.transfer.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa, "n_seeds": N,
        "arms": {
            a: {"n": len(rs),
                "transfer_solve": round(st.fmean(r["transfer_solve"] for r in rs.values()), 6),
                "full_ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                "levers": round(st.fmean(r["levers_discovered"] for r in rs.values()), 2),
                "per_domain": {dom: round(st.fmean(r["per_domain"][dom] for r in rs.values()), 4)
                               for dom in TRANSFER},
                "fp": sum(r["false_positives"] for r in rs.values())}
            for a, rs in by.items()
        },
        "mean_diff": round(m, 6),
        "ci95": [round(m - 2.042 * se, 6), round(m + 2.042 * se, 6)],
        "wins": sum(1 for x in d if x > 0), "losses": sum(1 for x in d if x < 0),
        "ops_ratio": round(ops, 4), "fp": fp,
        "verdict": expect if passed else expect.replace("PASS", "FAIL").replace("REPLICATED", "NOT_REPLICATED"),
        "raw_rows": rows,
    }
    (OUT / f"RSI_HO7_TRANSFER_{stem}RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ("arms", "mean_diff", "ci95", "wins", "losses",
                       "ops_ratio", "fp", "verdict")}, indent=1))


_TB = TB

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "rep":
        run("ho7transfer_rep", 4000000, "REPLICATION_", "TRANSFER_REPLICATED")
    elif len(sys.argv) > 1 and sys.argv[1] == "tb550":
        run("ho7transfer_tb550", 4100000, "TB550_", "TRANSFER_TB550_PASS", tb=550)
    else:
        run("ho7transfer", 3900000, "", "TRANSFER_PASS")
