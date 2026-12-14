"""Confirm L4 with adaptive task budget 720 (L4_AB720) against the frozen E4 gate.

Frozen HO5 result: L4 at task_budget 850 vs CM = +0.5957 but 1.0508x ops, so E4
(SESOI 0.15, max_ops_ratio 1.00) failed on compute.

Dev grid (seeds 7001-7008, not confirmatory), meta budget 5200:

    task_budget 850 : solve 0.8438, ops ratio 1.0125
    task_budget 780 : solve 0.8613, ops ratio 0.9795
    task_budget 720 : solve 0.8574, ops ratio 0.9505
    task_budget 650 : solve 0.8691, ops ratio 0.9430

Hypothesis: a tighter per-task budget is a genuine efficiency primitive for an
architecture with strong levers -- it truncates wasteful search without cutting
solve rate. Primary confirm uses 720 (midpoint of the safe range) on fresh seeds.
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
from cain.meta_evo_v5.lodo_meta_evolver_v5 import run_level4_lodo_and_level5_selection
from cain.meta_evo_v5.phase_rsi_ho5_e4_lowmeta import run_arm

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = pathlib.Path(os.environ.get("CAIN_EVIDENCE_OUT", str(REPO / "CAIN42_RSI_HO7_2026-12-12")))
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
META = 5200
TB = 720
N = 32


def main():
    fl4 = run_level4_lodo_and_level5_selection([5001, 5002])["level4_frozen_q_star"]
    if os.environ.get("CAIN_REUSE_FROZEN_SEEDS") == "1":
        frz = pathlib.Path(os.environ.get("CAIN_FROZEN_DIR", str(REPO / "CAIN42_RSI_HO7_2026-12-12")))
        frozen = json.loads((frz / "RSI_HO5_E4_ADAPTBUDGET_PREREGISTRATION.json").read_text())
        dr, seeds = frozen["randomness_beacon"], list(frozen["seeds"])
    else:
        dr = get_drand_beacon()
        b = bytes.fromhex(dr["randomness"])
        seeds, i = [], 0
        while len(seeds) < N:
            s = int.from_bytes(
                hashlib.sha256(b + b"ho5e4ab" + i.to_bytes(4, "big")).digest()[:4],
                "big") % 90000 + 3100000
            if s not in seeds:
                seeds.append(s)
            i += 1

    pre = {
        "schema": "cain42.rsi_ho5.e4_adaptbudget.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "study": "HO5-E4 repair via adaptive per-task budget",
        "hypothesis": (
            "L4_AB720 (frozen L4 architecture, meta budget 5200, task budget 720) "
            "beats the universal compute-matched nonrecursive control by >= 0.15 "
            "at ops ratio <= 1.00 with zero false positives (frozen E4 gate)."
        ),
        "architecture": fl4,
        "meta_budget": META,
        "task_budget": TB,
        "dev_grid": {
            "850": {"solve": 0.8438, "ops_ratio": 1.0125},
            "780": {"solve": 0.8613, "ops_ratio": 0.9795},
            "720": {"solve": 0.8574, "ops_ratio": 0.9505},
            "650": {"solve": 0.8691, "ops_ratio": 0.9430},
        },
        "n_seeds": N,
        "randomness_beacon": dr,
        "seeds": seeds,
        "primary": {"contrast": "L4_AB720 - COMPUTE_MATCHED", "sesoi": 0.15,
                    "max_ops_ratio": 1.00, "require_zero_fp": True},
    }
    pp = OUT / "RSI_HO5_E4_ADAPTBUDGET_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    jobs = ([("L4_AB720", s, fl4, META, TB) for s in seeds] +
            [("COMPUTE_MATCHED", s, fl4, 0, 850) for s in seeds])
    with mp.get_context("fork").Pool(8, maxtasksperchild=10) as pool:
        rows = pool.map(run_arm, jobs, chunksize=1)

    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r

    def v(a, k):
        return [by[a][s][k] for s in seeds]

    d = [x - y for x, y in zip(v("L4_AB720", "unseen_8dom_solve"),
                              v("COMPUTE_MATCHED", "unseen_8dom_solve"))]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    ops_ratio = (st.fmean(v("L4_AB720", "full_ops")) /
                 st.fmean(v("COMPUTE_MATCHED", "full_ops")))
    fp = sum(v("L4_AB720", "false_positives"))
    passed = bool(m >= 0.15 and m - 2.042 * se > 0 and ops_ratio <= 1.00 and fp == 0)

    res = {
        "schema": "cain42.rsi_ho5.e4_adaptbudget.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa, "n_seeds": N,
        "meta_budget": META, "task_budget": TB,
        "arms": {
            a: {"n": len(rs),
                "unseen_8dom_solve": round(st.fmean(r["unseen_8dom_solve"] for r in rs.values()), 6),
                "adv_nonstat": round(st.fmean(r["adv_nonstat_solve"] for r in rs.values()), 6),
                "meta_ops": round(st.fmean(r["meta_ops"] for r in rs.values()), 1),
                "eval_ops": round(st.fmean(r["eval_ops"] for r in rs.values()), 1),
                "full_ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                "levers": round(st.fmean(r["levers_discovered"] for r in rs.values()), 2),
                "cap_per_10k": round(st.fmean(r["cap_per_10k_ops"] for r in rs.values()), 6),
                "fp": sum(r["false_positives"] for r in rs.values())}
            for a, rs in by.items()
        },
        "mean_diff": round(m, 6),
        "ci95": [round(m - 2.042 * se, 6), round(m + 2.042 * se, 6)],
        "wins": sum(1 for x in d if x > 0),
        "losses": sum(1 for x in d if x < 0),
        "ops_ratio": round(ops_ratio, 4),
        "fp": fp,
        "verdict": "L4_AB720_E4_PASS" if passed else "L4_AB720_E4_FAIL",
        "raw_rows": rows,
    }
    (OUT / "RSI_HO5_E4_ADAPTBUDGET_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ("arms", "mean_diff", "ci95", "wins", "losses",
                       "ops_ratio", "fp", "verdict")}, indent=1))


if __name__ == "__main__":
    main()
