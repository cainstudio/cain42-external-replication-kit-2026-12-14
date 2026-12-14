"""Finish RSI-HO-7 proxy OOS: deterministic oracle board + CM confirmation.

The main preregistration (RSI_HO7_PROXY_OOS_PREREGISTRATION.json) is frozen and
hashes the original runner.  This companion script does not modify it; it
recomputes the deterministic oracle board on the same frozen dev seeds, then
freezes a separate confirm preregistration with fresh drand seeds and tests the
proxy's Top-1 against CM.
"""
from __future__ import annotations

import hashlib
import json
import multiprocessing as mp
import pathlib
import statistics as st
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.hda2_rsi.phase1_2_forensics import paired_stats
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp
from cain.meta_evo_v5.ho7_coldstart_pilot import run_one
from cain.meta_evo_v5.phase_rsi_ho7_cm_confirm import _run as run_cm_arm
from cain.meta_evo_v5.phase_rsi_ho7_proxy_oos import NEW_ARCHS, ORACLE_SEEDS, proxy_key, spearman

OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
MAIN_PRE = OUT / "RSI_HO7_PROXY_OOS_PREREGISTRATION.json"


def cm_job(a):
    arm, seed, arch, gens = a
    return run_cm_arm(arm, seed, arch, gens)


def main():
    main_pre = json.loads(MAIN_PRE.read_text())
    proxy_order = main_pre["proxy_order"]
    proxy_top = main_pre["proxy_top1"]
    t0 = time.perf_counter()

    board = {}
    for name, arch in NEW_ARCHS.items():
        rs = [run_one(name, arch, sd) for sd in ORACLE_SEEDS]
        board[name] = {"final_mean": round(st.fmean(r["final"] for r in rs), 4),
                       "gain_mean": round(st.fmean(r["gain"] for r in rs), 4),
                       "levers_mean": round(st.fmean(r["levers"] for r in rs), 2),
                       "meta_ops_mean": round(st.fmean(r["meta_ops"] for r in rs), 0)}
    oracle_order = [n for n, _ in sorted(board.items(), key=lambda kv: kv[1]["final_mean"], reverse=True)]
    oracle_top = oracle_order[0]
    rho = spearman([proxy_order.index(n) for n in NEW_ARCHS],
                   [oracle_order.index(n) for n in NEW_ARCHS])
    top1_match = proxy_top == oracle_top
    top3 = oracle_top in proxy_order[:3]
    print("Oracle order:", oracle_order, "| top1_match", top1_match, "| rho", round(rho, 3), flush=True)

    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < 24:
        s = int.from_bytes(hashlib.sha256(b + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 1350000
        if s not in seeds:
            seeds.append(s)
        i += 1
    cpre = {
        "schema": "cain42.rsi_ho7.proxy_oos.confirm_preregistration.v1",
        "organization": "FIRME AI CORPORATION", "status_line": STATUS,
        "study_id": "RSI-HO-7-PROXY-OOS-CONFIRM",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "main_prereg_sha256": hashlib.sha256(MAIN_PRE.read_bytes()).hexdigest(),
        "proxy_top1": proxy_top, "proxy_architecture": NEW_ARCHS[proxy_top],
        "oracle_top1_after_selection": oracle_top,
        "note": "Oracle has already been observed; this confirm tests only whether the proxy's fixed pick beats CM, not whether Top-1 matched.",
        "n_seeds": 24, "randomness_beacon": dr, "seeds": seeds,
        "arms": ["PROXY_SELECTED_2GEN", "COMPUTE_MATCHED_UNIVERSAL_NONREC"],
        "primary": {"contrast": "PROXY_SELECTED_2GEN - COMPUTE_MATCHED_UNIVERSAL_NONREC",
                    "sesoi": 0.03, "max_ops_ratio": 1.10, "require_zero_fp": True},
        "decision_rule": "CONFIRM_PASS iff mean >= +0.03, CI low > 0, ops ratio <= 1.10, 0 FP.",
    }
    cpre_p = OUT / "RSI_HO7_PROXY_OOS_CONFIRM_PREREGISTRATION.json"
    cpre_p.write_text(json.dumps(cpre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(cpre_p)
    cpre_sha = hashlib.sha256(cpre_p.read_bytes()).hexdigest()

    jobs = [("PROXY_SELECTED_2GEN", sd, NEW_ARCHS[proxy_top], 2) for sd in seeds] + \
           [("COMPUTE_MATCHED_UNIVERSAL_NONREC", sd, None, 0) for sd in seeds]
    with mp.get_context("fork").Pool(4, maxtasksperchild=12) as pool:
        rows = pool.map(cm_job, jobs, chunksize=1)
    by = {}
    for r in rows:
        if "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]
    summary = {a: {"n": len(val(a, "unseen_5dom_solve")),
                   "unseen_5dom_mean": round(st.fmean(val(a, "unseen_5dom_solve")), 6),
                   "full_ops_mean": round(st.fmean(val(a, "full_ops")), 1),
                   "false_positives": sum(val(a, "false_positives"))} for a in by}
    h1 = paired_stats(val("PROXY_SELECTED_2GEN", "unseen_5dom_solve"),
                      val("COMPUTE_MATCHED_UNIVERSAL_NONREC", "unseen_5dom_solve"))
    ratio = summary["PROXY_SELECTED_2GEN"]["full_ops_mean"] / summary["COMPUTE_MATCHED_UNIVERSAL_NONREC"]["full_ops_mean"]
    fp = summary["PROXY_SELECTED_2GEN"]["false_positives"]
    confirm_pass = bool(h1["mean"] >= 0.03 and h1["ci95_t"][0] > 0 and ratio <= 1.10 and fp == 0)
    passed = bool(top1_match and confirm_pass)
    verdict = "PROXY_OOS_VALIDATED" if passed else "PROXY_OOS_NOT_SUPPORTED"

    res = {"schema": "cain42.rsi_ho7.proxy_oos.results.v1", "organization": "FIRME AI CORPORATION",
           "status_line": STATUS, "study_id": "RSI-HO-7-PROXY-OOS",
           "main_prereg_sha256": cpre["main_prereg_sha256"],
           "confirm_prereg_sha256": cpre_sha, "rfc3161_verified": ts_ok, "rfc3161_tsa": tsa,
           "wall_seconds": round(time.perf_counter() - t0, 2),
           "proxy_order": proxy_order, "proxy_top1": proxy_top,
           "oracle_order": oracle_order, "oracle_top1": oracle_top,
           "top1_match": top1_match, "oracle_in_proxy_top3": top3,
           "spearman_proxy_vs_oracle": round(rho, 4), "oracle_board": board,
           "confirm_arms": summary, "confirm_h1": h1,
           "confirm_ops_ratio": round(ratio, 4), "confirm_fp": fp,
           "confirm_pass": confirm_pass, "verdict": verdict, "raw_rows": rows}
    (OUT / "RSI_HO7_PROXY_OOS_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    print("\n=== VERDICT:", verdict, "===")
    for n, v in board.items():
        print(f"  {n:28s} cold={v['final_mean']:.4f} gain={v['gain_mean']:+.4f} levers={v['levers_mean']:.2f}")
    print("confirm:", summary.get("PROXY_SELECTED_2GEN"), "vs CM", summary.get("COMPUTE_MATCHED_UNIVERSAL_NONREC"))
    print("H1", h1, "ratio", round(ratio, 4), "fp", fp)


if __name__ == "__main__":
    main()
