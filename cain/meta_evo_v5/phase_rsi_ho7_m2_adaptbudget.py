"""HO7-M2 repair: adaptive per-task budget 600 (M2_AB600) vs compute-matched CM.

The frozen HO7-M2 result: M2 - CM = +0.4182 but ops ratio 1.1206x, above the
1.10x gate. The adaptive-budget primitive (validated on HO5-E4) is applied here.

Dev grid (seeds 7101-7108, meta 5200):

    tb 850 : solve 0.7768, ops 1.2753x
    tb 720 : solve 0.8244, ops 1.1196x
    tb 650 : solve 0.8631, ops 1.0334x
    tb 600 : solve 0.8542, ops 0.9904x
    tb 500 : solve 0.8036, ops 0.9917x
    tb 450 : solve 0.7351, ops 0.9889x

Selection rule (preregistered): the smallest task budget within 0.02 of the best
dev solve and at or below 1.00x dev ops -> 600.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import multiprocessing as mp
import pathlib
import statistics as st
import time

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.lodo_meta_evolver_v5 import V5_BASE_ARCHITECTURES
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = pathlib.Path(os.environ.get("CAIN_EVIDENCE_OUT", str(REPO / "CAIN42_RSI_HO7_2026-12-12")))
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N, META, TB = 48, 5200, 600
M2 = V5_BASE_ARCHITECTURES["L4_M2_CURRICULUM_RACING"]
Q = V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"]


def job(arg):
    label, seed = arg
    try:
        if label == "M2_AB600":
            return run_budgeted((label, seed, M2, META, TB))
        r = run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC", seed, Q, Q))
        r["arm"] = "COMPUTE_MATCHED"
        return r
    except Exception as exc:
        return {"arm": label, "seed": seed, "error": f"{type(exc).__name__}: {exc}"}


def paired(a, b):
    d = [x - y for x, y in zip(a, b)]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    return {"n": len(d), "mean": round(m, 6),
            "sd": round(sd, 6),
            "ci95": [round(m - 2.010 * se, 6), round(m + 2.010 * se, 6)],
            "wins": sum(1 for x in d if x > 0),
            "losses": sum(1 for x in d if x < 0)}


def run(tag: str, rng_base: int, out_stem: str, verdict_pass: str):
    if os.environ.get("CAIN_REUSE_FROZEN_SEEDS") == "1":
        frz = pathlib.Path(os.environ.get("CAIN_FROZEN_DIR", str(REPO / "CAIN42_RSI_HO7_2026-12-12")))
        frozen = json.loads((frz / "RSI_HO7_M2_AB600_PREREGISTRATION.json").read_text())
        dr, seeds = frozen["randomness_beacon"], list(frozen["seeds"])
    else:
        dr = get_drand_beacon()
        b = bytes.fromhex(dr["randomness"])
        seeds, i = [], 0
        while len(seeds) < N:
            s = int.from_bytes(
                hashlib.sha256(b + tag.encode() + i.to_bytes(4, "big")).digest()[:4],
                "big") % 90000 + rng_base
            if s not in seeds:
                seeds.append(s)
            i += 1

    pre = {
        "schema": "cain42.rsi_ho7.m2_adaptbudget.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "study": "HO7-M2 compute-gate repair via adaptive per-task budget",
        "hypothesis": (
            "M2_AB600 beats the universal compute-matched nonrecursive control by "
            ">= 0.03 at <= 1.10x measured ops with zero false positives."
        ),
        "architecture": M2, "meta_budget": META, "task_budget": TB,
        "dev_selection_rule": "smallest tb within 0.02 of best dev solve and <=1.00x dev ops",
        "n_seeds": N, "randomness_beacon": dr, "seeds": seeds,
        "primary": {"contrast": "M2_AB600 - COMPUTE_MATCHED", "sesoi": 0.03,
                    "max_ops_ratio": 1.10, "require_zero_fp": True},
    }
    stem_part = f"_{out_stem}" if out_stem else ""
    pp = OUT / f"RSI_HO7_M2_AB600{stem_part}_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(job, [(l, s) for l in ("M2_AB600", "COMPUTE_MATCHED")
                              for s in seeds], chunksize=1)
    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    v = lambda a, k: [by[a][s][k] for s in seeds]
    p1 = paired(v("M2_AB600", "unseen_5dom_solve"), v("COMPUTE_MATCHED", "unseen_5dom_solve"))
    ops_ratio = (st.fmean(v("M2_AB600", "full_ops")) /
                 st.fmean(v("COMPUTE_MATCHED", "full_ops")))
    fp = sum(v("M2_AB600", "false_positives"))
    passed = bool(p1["mean"] >= 0.03 and p1["ci95"][0] > 0 and ops_ratio <= 1.10 and fp == 0)

    res = {
        "schema": "cain42.rsi_ho7.m2_adaptbudget.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa, "n_seeds": N,
        "meta_budget": META, "task_budget": TB,
        "arms": {
            a: {"n": len(rs),
                "unseen_mean": round(st.fmean(r["unseen_5dom_solve"] for r in rs.values()), 6),
                "meta_ops": round(st.fmean(r["meta_ops"] for r in rs.values()), 1),
                "eval_ops": round(st.fmean(r["eval_ops"] for r in rs.values()), 1),
                "full_ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                "levers": round(st.fmean(r["levers_discovered"] for r in rs.values()), 2),
                "fp": sum(r["false_positives"] for r in rs.values())}
            for a, rs in by.items()
        },
        "P1_vs_CM": p1,
        "ops_ratio_vs_CM": round(ops_ratio, 4),
        "fp": fp,
        "verdict": verdict_pass if passed else verdict_pass.replace("PASS", "FAIL").replace("REPLICATED", "NOT_REPLICATED"),
        "raw_rows": rows,
    }
    (OUT / f"RSI_HO7_M2_AB600{stem_part}_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ("arms", "P1_vs_CM", "ops_ratio_vs_CM", "fp", "verdict")}, indent=1))
    return passed


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "rep":
        run("ho7m2ab600_rep", 3500000, "REPLICATION", "HO7_M2_AB600_REPLICATED")
    else:
        run("ho7m2ab600", 3400000, "", "HO7_M2_AB600_BEATS_CM_PASS")
