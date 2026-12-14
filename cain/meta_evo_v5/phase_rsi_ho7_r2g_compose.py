"""Compose the two validated efficiency primitives on R2_G:
meta budget 5200 -> 2400 and task budget 850 -> 720.

Dev grid (seeds 7301-7308, meta 2400):

    tb 550 : solve 0.4167, ops 0.5971x
    tb 600 : solve 0.6042, ops 0.7085x
    tb 650 : solve 0.5030, ops 0.6561x
    tb 720 : solve 0.7173, ops 0.6789x
    tb 850 : solve 0.5298, ops 0.6959x

Selection rule (preregistered): the largest dev solve among configurations at
<= 0.75x dev ops -> 720. The dev ranking is noisy; this is disclosed.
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
from cain.meta_evo_v5.lodo_meta_evolver_v5 import V5_BASE_ARCHITECTURES
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N, META, TB = 48, 2400, 720
BOARD_COST = 2187715.0
R2G = {"name": "R2_G", "level": 4, "mechanism": "ho7_round2",
       "screen_mode": "full_batch", "screen_k": 2, "sequential_racing": False,
       "max_arity": 3, "agnostic_synergy": False, "cumulative_refine": True,
       "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6}
Q = V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"]


def job(arg):
    label, seed = arg
    try:
        if label == "R2G_COMP":
            return run_budgeted((label, seed, R2G, META, TB))
        r = run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC", seed, Q, Q))
        r["arm"] = "COMPUTE_MATCHED"
        return r
    except Exception as exc:
        return {"arm": label, "seed": seed, "error": f"{type(exc).__name__}: {exc}"}


def run(tag, base, stem, expect):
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

    pre = {
        "schema": "cain42.rsi_ho7.r2g_compose.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": (
            "Composing meta-budget 2400 with task-budget 720 preserves a >= 0.03 "
            "advantage over the compute-matched nonrecursive control at <= 1.10x "
            "ops with zero false positives, improving the selection break-even."
        ),
        "architecture": R2G, "meta_budget": META, "task_budget": TB,
        "dev_grid": {"550": [0.4167, 0.5971], "600": [0.6042, 0.7085],
                     "650": [0.5030, 0.6561], "720": [0.7173, 0.6789],
                     "850": [0.5298, 0.6959]},
        "selection_rule": "largest dev solve among configs at <=0.75x dev ops",
        "n_seeds": N, "randomness_beacon": dr, "seeds": seeds,
        "primary": {"contrast": "R2G_COMP - COMPUTE_MATCHED", "sesoi": 0.03,
                    "max_ops_ratio": 1.10, "require_zero_fp": True},
    }
    pp = OUT / f"RSI_HO7_R2G_COMPOSE_{stem}PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(job, [(l, s) for l in ("R2G_COMP", "COMPUTE_MATCHED")
                              for s in seeds], chunksize=1)
    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    v = lambda a, k: [by[a][s][k] for s in seeds]
    d = [x - y for x, y in zip(v("R2G_COMP", "unseen_5dom_solve"),
                               v("COMPUTE_MATCHED", "unseen_5dom_solve"))]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    ops = (st.fmean(v("R2G_COMP", "full_ops")) /
           st.fmean(v("COMPUTE_MATCHED", "full_ops")))
    fp = sum(v("R2G_COMP", "false_positives"))
    cm_ops = st.fmean(v("COMPUTE_MATCHED", "full_ops"))
    per_task = st.fmean(v("R2G_COMP", "full_ops"))
    den = 1.10 * cm_ops - per_task
    be = math.ceil(BOARD_COST / den) if den > 0 else None
    passed = bool(m >= 0.03 and m - 2.010 * se > 0 and ops <= 1.10 and fp == 0)

    res = {
        "schema": "cain42.rsi_ho7.r2g_compose.results.v1",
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
        "mean_diff": round(m, 6),
        "ci95": [round(m - 2.010 * se, 6), round(m + 2.010 * se, 6)],
        "wins": sum(1 for x in d if x > 0), "losses": sum(1 for x in d if x < 0),
        "ops_ratio": round(ops, 4), "fp": fp,
        "break_even_N": be,
        "verdict": expect if passed else expect.replace("PASS", "NOT_SUPPORTED")
                                    .replace("REPLICATED", "NOT_REPLICATED"),
        "raw_rows": rows,
    }
    (OUT / f"RSI_HO7_R2G_COMPOSE_{stem}RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ("arms", "mean_diff", "ci95", "wins", "losses",
                       "ops_ratio", "fp", "break_even_N", "verdict")}, indent=1))


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "rep":
        run("ho7r2gcomp_rep", 3700000, "REPLICATION_", "R2G_COMP_REPLICATED")
    else:
        run("ho7r2gcomp", 3500000, "", "R2G_COMP_PASS")
