"""RSI-HO-7 tie-aware out-of-sample proxy validation (next evolution cycle).

The prior OOS test failed strict Top-1 only because the oracle maximum was a
six-way tie.  This cycle uses a FRESH 10-architecture pool and a higher-
resolution oracle (12 dev seeds x 16 cnt tasks) and preregisters a tie-aware
criterion: the proxy pick must lie in the oracle's maximum-score tier, and its
confirmed capability must beat CM at <=1.10x ops.
"""
from __future__ import annotations

import copy
import hashlib
import json
import multiprocessing as mp
import pathlib
import random
import statistics as st
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.hda2_rsi.phase1_2_forensics import paired_stats
from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.empty_lib_engine_v4 import M0_EL_WEAK
from cain.meta_evo_v5.lodo_meta_evolver_v5 import run_v5_meta_step
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import build_cnt_validation_tasks, eval_mech_v5_crn
from cain.meta_evo_v5.phase_rsi_ho7_cm_confirm import _run as run_cm_arm

OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
ORACLE_SEEDS = [3501, 3502, 3503, 3504, 3505, 3506, 3507, 3508, 3509, 3510, 3511, 3512]


def arch(name, sk, mode, race, arity, syn, ts=False, plateau=True, cap=10, refine=True):
    return {"name": name, "level": 4, "mechanism": name.lower(), "screen_mode": mode,
            "screen_k": sk, "sequential_racing": race, "max_arity": arity,
            "agnostic_synergy": syn, "cumulative_refine": refine,
            "thompson_bandit": ts, "plateau_early_stop": plateau, "cand_cap": cap}


POOL = {
    "P1_RS_C8_A2_S3": arch("P1_RS_C8_A2_S3", 3, "entropy_strata", True, 2, True, cap=8),
    "P2_RS_C10_A2_S4": arch("P2_RS_C10_A2_S4", 4, "entropy_strata", True, 2, True, cap=10),
    "P3_RS_C12_A2_S4": arch("P3_RS_C12_A2_S4", 4, "interleaved_fixed", True, 2, True, cap=12),
    "P4_RS_C8_A3_S3": arch("P4_RS_C8_A3_S3", 3, "entropy_strata", True, 3, True, cap=8),
    "P5_RS_C14_A3_S6": arch("P5_RS_C14_A3_S6", 6, "entropy_strata", True, 3, True, cap=14),
    "P6_S_C14_A3_S2": arch("P6_S_C14_A3_S2", 2, "interleaved_fixed", False, 3, True, cap=14),
    "P7_R_C10_A2_S4": arch("P7_R_C10_A2_S4", 4, "entropy_strata", True, 2, False, cap=10),
    "P8_N_C8_A2_S3": arch("P8_N_C8_A2_S3", 3, "interleaved_fixed", False, 2, False, cap=8),
    "P9_RS_TS_C12_A3_S5": arch("P9_RS_TS_C12_A3_S5", 5, "entropy_strata", True, 3, True, ts=True, cap=12),
    "P10_RS_C6_A1_S2": arch("P10_RS_C6_A1_S2", 2, "entropy_strata", True, 1, True, cap=6),
}


def proxy_key(name, a):
    return (1 if a["sequential_racing"] else 0, 1 if a["agnostic_synergy"] else 0,
            -int(a["cand_cap"]), -int(a["screen_k"]))


def oracle_one(name, a, sd):
    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    bid = ev.blind_arm_id(f"TA_{name}")
    cur = copy.deepcopy(M0_EL_WEAK)
    bs = {}
    meta = fp = 0
    for g in range(1, 4):
        probes = build_cnt_validation_tasks(sd + g * 1000)
        rec = run_v5_meta_step(a, cur, probes, 850, 5200, sd, g,
                               random.Random(f"ta|{name}|{sd}|g{g}"),
                               gate=gate, evaluator=ev, blind_id=bid, bayes_state=bs)
        meta += rec["meta_ops"]; fp += rec["false_positives"]
        if rec["adopted"] is not None:
            cur = rec["adopted"]
    t1 = build_cnt_validation_tasks(sd + 424242)
    t2 = build_cnt_validation_tasks(sd + 424243)
    for t in t2:
        t["task_id"] = t["task_id"] + "_b"
    tasks = t1 + t2
    er = eval_mech_v5_crn(cur, tasks, 850, sd + 424242, "ta_eval", ev, bid)
    return {"name": name, "seed": sd, "final": er["solve_rate"], "meta_ops": meta,
            "fp": fp + er["false_positives"], "levers": sum(1 for v in cur.values() if v)}


def cm_job(a):
    arm, seed, ar, gens = a
    return run_cm_arm(arm, seed, ar, gens)


def spearman(x, y):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx, ry = ranks(x), ranks(y)
    mx, my = st.fmean(rx), st.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


def main():
    proxy_ranked = sorted(POOL.items(), key=lambda kv: (proxy_key(kv[0], kv[1]), kv[0]), reverse=True)
    proxy_order = [n for n, _ in proxy_ranked]
    proxy_top = proxy_order[0]
    print("proxy:", proxy_order, flush=True)

    hashed = ["cain/meta_evo_v5/phase_rsi_ho7_proxy_tieaware.py",
              "cain/meta_evo_v5/phase_rsi_ho6_confirmatory.py",
              "cain/meta_evo_v5/lodo_meta_evolver_v5.py"]
    pre = {"schema": "cain42.rsi_ho7.tieaware.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-HO-7-TIEAWARE",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "pool": POOL, "proxy_rule": "racing && synergy; lower cand_cap; lower screen_k; name",
           "proxy_order": proxy_order, "proxy_top1": proxy_top,
           "oracle": {"dev_seeds": ORACLE_SEEDS, "tasks_per_seed": 16, "generations": 3},
           "pass_rule": "TIE_AWARE_PASS iff proxy_top1 is in the oracle max-score tier (within 1e-9) AND the confirm beats CM with mean>=+0.03, CI low>0, ops<=1.10x, 0 FP.",
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed}}
    pre_p = OUT / "RSI_HO7_TIEAWARE_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()

    t0 = time.perf_counter()
    board = {}
    for name, a in POOL.items():
        rs = [oracle_one(name, a, sd) for sd in ORACLE_SEEDS]
        board[name] = {"final_mean": round(st.fmean(r["final"] for r in rs), 6),
                       "levers_mean": round(st.fmean(r["levers"] for r in rs), 2),
                       "meta_ops_mean": round(st.fmean(r["meta_ops"] for r in rs), 0)}
    oracle_order = [n for n, _ in sorted(board.items(), key=lambda kv: kv[1]["final_mean"], reverse=True)]
    top_score = max(v["final_mean"] for v in board.values())
    tier = {n for n, v in board.items() if abs(v["final_mean"] - top_score) <= 1e-9}
    in_tier = proxy_top in tier
    rho = spearman([proxy_order.index(n) for n in POOL], [oracle_order.index(n) for n in POOL])
    print("oracle:", oracle_order, "tier:", sorted(tier), "in_tier", in_tier, "rho", round(rho, 3), flush=True)

    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < 24:
        s = int.from_bytes(hashlib.sha256(b + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 1400000
        if s not in seeds:
            seeds.append(s)
        i += 1
    jobs = [("TIEAWARE_SELECTED_2GEN", sd, POOL[proxy_top], 2) for sd in seeds] + \
           [("COMPUTE_MATCHED_UNIVERSAL_NONREC", sd, None, 0) for sd in seeds]
    with mp.get_context("fork").Pool(4, maxtasksperchild=12) as pool:
        rows = pool.map(cm_job, jobs, chunksize=1)
    by = {}
    for r in rows:
        if "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]
    summ = {a: {"n": len(val(a, "unseen_5dom_solve")),
                "unseen_5dom_mean": round(st.fmean(val(a, "unseen_5dom_solve")), 6),
                "full_ops_mean": round(st.fmean(val(a, "full_ops")), 1),
                "false_positives": sum(val(a, "false_positives"))} for a in by}
    h1 = paired_stats(val("TIEAWARE_SELECTED_2GEN", "unseen_5dom_solve"),
                      val("COMPUTE_MATCHED_UNIVERSAL_NONREC", "unseen_5dom_solve"))
    ratio = summ["TIEAWARE_SELECTED_2GEN"]["full_ops_mean"] / summ["COMPUTE_MATCHED_UNIVERSAL_NONREC"]["full_ops_mean"]
    fp = summ["TIEAWARE_SELECTED_2GEN"]["false_positives"]
    confirm_pass = bool(h1["mean"] >= 0.03 and h1["ci95_t"][0] > 0 and ratio <= 1.10 and fp == 0)
    passed = bool(in_tier and confirm_pass)
    verdict = "TIE_AWARE_PROXY_VALIDATED" if passed else "TIE_AWARE_PROXY_NOT_SUPPORTED"
    res = {"schema": "cain42.rsi_ho7.tieaware.results.v1", "organization": "FIRME AI CORPORATION",
           "status_line": STATUS, "study_id": "RSI-HO-7-TIEAWARE",
           "prereg_sha256": pre_sha, "rfc3161_verified": ts_ok, "rfc3161_tsa": tsa,
           "wall_seconds": round(time.perf_counter() - t0, 2),
           "proxy_order": proxy_order, "proxy_top1": proxy_top,
           "oracle_order": oracle_order, "oracle_top_score": top_score,
           "oracle_max_tier": sorted(tier), "proxy_in_max_tier": in_tier,
           "spearman": round(rho, 4), "oracle_board": board,
           "confirm_arms": summ, "confirm_h1": h1,
           "confirm_ops_ratio": round(ratio, 4), "confirm_fp": fp,
           "confirm_pass": confirm_pass, "verdict": verdict, "raw_rows": rows}
    (OUT / "RSI_HO7_TIEAWARE_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    print("\n=== VERDICT:", verdict, "===")
    for n, v in sorted(board.items(), key=lambda kv: kv[1]["final_mean"], reverse=True):
        print(f"  {n:24s} {v['final_mean']:.4f} lev={v['levers_mean']:.2f} meta={v['meta_ops_mean']:.0f}")
    print("confirm", summ.get("TIEAWARE_SELECTED_2GEN"), "vs", summ.get("COMPUTE_MATCHED_UNIVERSAL_NONREC"))
    print("H1", h1, "ratio", round(ratio, 4))


if __name__ == "__main__":
    main()
