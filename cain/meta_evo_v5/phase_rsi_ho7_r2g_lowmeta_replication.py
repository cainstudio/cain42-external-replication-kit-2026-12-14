"""Internal replication of the R2_G_2400 result on a second, disjoint seed family.

This is not external replication. It is an independent seed draw from a fresh
drand round with a different derivation tag, preregistered separately, used to
falsify the first result.
"""
from __future__ import annotations

import hashlib
import json
import math
import multiprocessing as mp
import pathlib
import statistics as st
import time

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

R2G = {
    "name": "R2_G", "level": 4, "mechanism": "ho7_round2",
    "screen_mode": "full_batch", "screen_k": 2, "sequential_racing": False,
    "max_arity": 3, "agnostic_synergy": False, "cumulative_refine": True,
    "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6,
}


def job(arg):
    label, seed = arg
    try:
        if label == "R2_G_2400":
            return run_budgeted((label, seed, R2G, 2400))
        r = run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC", seed, R2G, R2G))
        r["arm"] = "COMPUTE_MATCHED"
        return r
    except Exception as exc:
        return {"arm": label, "seed": seed, "error": f"{type(exc).__name__}: {exc}"}


def main():
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < 48:
        s = int.from_bytes(
            hashlib.sha256(b + b"ho7lowmeta_rep" + i.to_bytes(4, "big")).digest()[:4],
            "big") % 90000 + 2400000
        if s not in seeds:
            seeds.append(s)
        i += 1

    pre = {
        "schema": "cain42.rsi_ho7.r2g_lowmeta_replication.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": (
            "Internal replication: R2_G at meta budget 2400 still beats the "
            "compute-matched control by >= 0.03 at <= 1.10x ops on a second, "
            "disjoint seed family."
        ),
        "architecture": R2G,
        "meta_budget": 2400,
        "n_seeds": 48,
        "randomness_beacon": dr,
        "seeds": seeds,
        "primary": {"contrast": "R2_G_2400 - COMPUTE_MATCHED",
                    "sesoi": 0.03, "max_ops_ratio": 1.10, "require_zero_fp": True},
    }
    pp = OUT / "RSI_HO7_R2G_LOWMETA_REPLICATION_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(job, [(l, s) for l in ["R2_G_2400", "COMPUTE_MATCHED"]
                              for s in seeds], chunksize=1)

    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r

    def v(arm, key="unseen_5dom_solve"):
        return [by[arm][s][key] for s in seeds]

    d = [x - y for x, y in zip(v("R2_G_2400"), v("COMPUTE_MATCHED"))]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    ops_sel = st.fmean(v("R2_G_2400", "full_ops"))
    ops_cm = st.fmean(v("COMPUTE_MATCHED", "full_ops"))
    fp = sum(by["R2_G_2400"][s]["false_positives"] for s in seeds)
    passed = bool(m >= 0.03 and m - 2.010 * se > 0 and ops_sel / ops_cm <= 1.10 and fp == 0)

    res = {
        "schema": "cain42.rsi_ho7.r2g_lowmeta_replication.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa, "n_seeds": 48,
        "arms": {
            a: {"n": len(rs),
                "solve": round(st.fmean(r["unseen_5dom_solve"] for r in rs.values()), 6),
                "full_ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                "fp": sum(r["false_positives"] for r in rs.values())}
            for a, rs in by.items()
        },
        "mean_diff": round(m, 6),
        "ci95": [round(m - 2.010 * se, 6), round(m + 2.010 * se, 6)],
        "wins": sum(1 for x in d if x > 0), "losses": sum(1 for x in d if x < 0),
        "ops_ratio": round(ops_sel / ops_cm, 4), "fp": fp,
        "verdict": "R2G_2400_REPLICATED" if passed else "R2G_2400_NOT_REPLICATED",
        "raw_rows": rows,
    }
    (OUT / "RSI_HO7_R2G_LOWMETA_REPLICATION_RESULTS.json").write_text(
        json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ["arms", "mean_diff", "ci95", "wins", "losses",
                       "ops_ratio", "fp", "verdict"]}, indent=1))


if __name__ == "__main__":
    main()
