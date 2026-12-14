"""Confirm R2_G at meta budget 2400 (R2_G_2400) vs CM on 48 fresh drand seeds.

Rationale (from the dev budget sweep, seeds 999901-999908):
  R2_G at 5200 : solve 0.5685, 26,329 ops (1.02x CM)
  R2_G at 4000 : solve 0.5208, 21,565 ops (0.83x CM)
  R2_G at 2400 : solve 0.4524, 16,135 ops (0.62x CM)

Hypothesis: the meta budget can be cut by 54% with the capability advantage
over the compute-matched control preserved (still >= SESOI 0.03), cutting the
amortization break-even N of board-based selection by roughly 3x.

Predeclared primary endpoint:
  R2_G_2400 - COMPUTE_MATCHED >= 0.03, CI95 lower bound > 0,
  measured ops ratio <= 1.10, zero false positives.
Secondary:
  same-seed tradeoff vs R2_G_5200.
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
CM_REF_DEV = 25852.1
BOARD_COST = 2187715.0  # round-2 board that selected R2_G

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
        if label == "R2_G_5200":
            return run_budgeted((label, seed, R2G, 5200))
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
            hashlib.sha256(b + b"ho7lowmeta" + i.to_bytes(4, "big")).digest()[:4],
            "big") % 90000 + 2300000
        if s not in seeds:
            seeds.append(s)
        i += 1

    pre = {
        "schema": "cain42.rsi_ho7.r2g_lowmeta.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": (
            "R2_G at meta budget 2400 retains a >= 0.03 advantage over the "
            "compute-matched nonrecursive control at <= 1.10x measured ops, "
            "cutting the board amortization break-even by ~3x."
        ),
        "architecture": R2G,
        "meta_budget": 2400,
        "dev_reference": {
            "seeds": "999901-999908",
            "2400": {"solve": 0.4524, "ops": 16135},
            "4000": {"solve": 0.5208, "ops": 21565},
            "5200": {"solve": 0.5685, "ops": 26329},
        },
        "n_seeds": 48,
        "randomness_beacon": dr,
        "seeds": seeds,
        "primary": {
            "contrast": "R2_G_2400 - COMPUTE_MATCHED",
            "sesoi": 0.03, "max_ops_ratio": 1.10, "require_zero_fp": True,
        },
        "secondary": "R2_G_2400 vs R2_G_5200 on the same seeds (descriptive).",
    }
    pp = OUT / "RSI_HO7_R2G_LOWMETA_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    labels = ["R2_G_2400", "R2_G_5200", "COMPUTE_MATCHED"]
    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(job, [(l, s) for l in labels for s in seeds], chunksize=1)

    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r

    def v(arm, key="unseen_5dom_solve"):
        return [by[arm][s][key] for s in seeds]

    def contrast(a, c):
        d = [x - y for x, y in zip(v(a), v(c))]
        m, sd = st.fmean(d), st.stdev(d)
        se = sd / math.sqrt(len(d))
        return {"n": len(d), "mean": round(m, 6),
                "ci95": [round(m - 2.010 * se, 6), round(m + 2.010 * se, 6)],
                "wins": sum(1 for x in d if x > 0),
                "losses": sum(1 for x in d if x < 0)}

    p1 = contrast("R2_G_2400", "COMPUTE_MATCHED")
    p2 = contrast("R2_G_5200", "COMPUTE_MATCHED")
    p3 = contrast("R2_G_2400", "R2_G_5200")

    ops_2400 = st.fmean(v("R2_G_2400", "full_ops"))
    ops_5200 = st.fmean(v("R2_G_5200", "full_ops"))
    ops_cm = st.fmean(v("COMPUTE_MATCHED", "full_ops"))
    fp = sum(by["R2_G_2400"][s]["false_positives"] for s in seeds)

    def lifecycle(per_task):
        den = 1.10 * ops_cm - per_task
        be = math.ceil(BOARD_COST / den) if den > 0 else None
        return {"ratio_N100": round((BOARD_COST + 100 * per_task) / (100 * ops_cm), 4),
                "break_even_N": be}

    passed = bool(p1["mean"] >= 0.03 and p1["ci95"][0] > 0 and
                  ops_2400 / ops_cm <= 1.10 and fp == 0)

    res = {
        "schema": "cain42.rsi_ho7.r2g_lowmeta.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok,
        "tsa": tsa,
        "n_seeds": 48,
        "arms": {
            a: {"n": len(rs),
                "solve": round(st.fmean(r["unseen_5dom_solve"] for r in rs.values()), 6),
                "meta_ops": round(st.fmean(r["meta_ops"] for r in rs.values()), 1),
                "eval_ops": round(st.fmean(r["eval_ops"] for r in rs.values()), 1),
                "full_ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                "levers": round(st.fmean(r["levers_discovered"] for r in rs.values()), 2),
                "fp": sum(r["false_positives"] for r in rs.values())}
            for a, rs in by.items()
        },
        "P1_2400_vs_CM": p1,
        "P2_5200_vs_CM": p2,
        "P3_2400_vs_5200": p3,
        "ops_ratio_2400_vs_CM": round(ops_2400 / ops_cm, 4),
        "ops_ratio_5200_vs_CM": round(ops_5200 / ops_cm, 4),
        "fp": fp,
        "lifecycle_2400": lifecycle(ops_2400),
        "lifecycle_5200": lifecycle(ops_5200),
        "verdict": "R2G_2400_SUPPORTED" if passed else "R2G_2400_NOT_SUPPORTED",
        "raw_rows": rows,
    }
    (OUT / "RSI_HO7_R2G_LOWMETA_RESULTS.json").write_text(
        json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ["arms", "P1_2400_vs_CM", "P2_5200_vs_CM", "P3_2400_vs_5200",
                       "ops_ratio_2400_vs_CM", "ops_ratio_5200_vs_CM", "fp",
                       "lifecycle_2400", "lifecycle_5200", "verdict"]}, indent=1))


if __name__ == "__main__":
    main()
