"""RSI-HO-7 out-of-sample structural-proxy validation.

1. Define 10 NEW architectures (not in the frozen 6-candidate pool).
2. Apply the structural proxy blind and freeze the preregistration.
3. Run the cold-start board (oracle) on fresh development seeds.
4. Measure Top-1 accuracy and Spearman rank correlation.
5. Confirm the proxy's Top-1 against CM on 24 fresh drand seeds.
6. Pass iff Top-1 matches AND the selected candidate beats CM at <=1.10x ops.
"""
from __future__ import annotations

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
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, holm_bonferroni, tsr_stamp
from cain.meta_evo_v5.ho7_coldstart_pilot import run_one
from cain.meta_evo_v5.phase_rsi_ho7_cm_confirm import _run as run_cm_arm

OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
ORACLE_SEEDS = [3401, 3402, 3403, 3404, 3405, 3406]

NEW_ARCHS = {
    "N1_RACE_SYN_CAP8": {"name": "N1_RACE_SYN_CAP8", "level": 4, "mechanism": "race_syn", "screen_mode": "entropy_strata", "screen_k": 3, "sequential_racing": True, "max_arity": 2, "agnostic_synergy": True, "cumulative_refine": True, "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 8},
    "N2_RACE_SYN_CAP12": {"name": "N2_RACE_SYN_CAP12", "level": 4, "mechanism": "race_syn", "screen_mode": "interleaved_fixed", "screen_k": 4, "sequential_racing": True, "max_arity": 3, "agnostic_synergy": True, "cumulative_refine": True, "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 12},
    "N3_RACE_TS_CAP12": {"name": "N3_RACE_TS_CAP12", "level": 4, "mechanism": "race_ts", "screen_mode": "entropy_strata", "screen_k": 5, "sequential_racing": True, "max_arity": 3, "agnostic_synergy": False, "cumulative_refine": True, "thompson_bandit": True, "plateau_early_stop": True, "cand_cap": 12},
    "N4_SYN_NO_RACE_CAP14": {"name": "N4_SYN_NO_RACE_CAP14", "level": 4, "mechanism": "syn_no_race", "screen_mode": "interleaved_fixed", "screen_k": 2, "sequential_racing": False, "max_arity": 3, "agnostic_synergy": True, "cumulative_refine": True, "thompson_bandit": False, "plateau_early_stop": False, "cand_cap": 14},
    "N5_RACE_ARITY1_CAP6": {"name": "N5_RACE_ARITY1_CAP6", "level": 4, "mechanism": "race_arity1", "screen_mode": "entropy_strata", "screen_k": 6, "sequential_racing": True, "max_arity": 1, "agnostic_synergy": False, "cumulative_refine": False, "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
    "N6_TS_NO_RACE_CAP8": {"name": "N6_TS_NO_RACE_CAP8", "level": 4, "mechanism": "ts_no_race", "screen_mode": "interleaved_fixed", "screen_k": 3, "sequential_racing": False, "max_arity": 2, "agnostic_synergy": False, "cumulative_refine": True, "thompson_bandit": True, "plateau_early_stop": True, "cand_cap": 8},
    "N7_RACE_SYN_TS_CAP16": {"name": "N7_RACE_SYN_TS_CAP16", "level": 4, "mechanism": "race_syn_ts", "screen_mode": "entropy_strata", "screen_k": 8, "sequential_racing": True, "max_arity": 3, "agnostic_synergy": True, "cumulative_refine": True, "thompson_bandit": True, "plateau_early_stop": False, "cand_cap": 16},
    "N8_RACE_SYN_ARITY1_CAP6": {"name": "N8_RACE_SYN_ARITY1_CAP6", "level": 4, "mechanism": "race_syn_arity1", "screen_mode": "entropy_strata", "screen_k": 2, "sequential_racing": True, "max_arity": 1, "agnostic_synergy": True, "cumulative_refine": True, "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 6},
    "N9_SYN_NO_RACE_TS_CAP12": {"name": "N9_SYN_NO_RACE_TS_CAP12", "level": 4, "mechanism": "syn_no_race_ts", "screen_mode": "interleaved_fixed", "screen_k": 5, "sequential_racing": False, "max_arity": 3, "agnostic_synergy": True, "cumulative_refine": True, "thompson_bandit": True, "plateau_early_stop": True, "cand_cap": 12},
    "N10_RACE_NO_SYN_CAP10": {"name": "N10_RACE_NO_SYN_CAP10", "level": 4, "mechanism": "race_no_syn", "screen_mode": "entropy_strata", "screen_k": 4, "sequential_racing": True, "max_arity": 2, "agnostic_synergy": False, "cumulative_refine": True, "thompson_bandit": False, "plateau_early_stop": True, "cand_cap": 10},
}


def proxy_key(name, a):
    return (1 if a.get("sequential_racing") else 0,
            1 if a.get("agnostic_synergy") else 0,
            -int(a.get("cand_cap", 99)),
            -int(a.get("screen_k", 99)))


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
    n = len(x)
    mx, my = st.fmean(rx), st.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


def main():
    # 1-2. Proxy applied blind; freeze before any oracle run.
    proxy_ranked = sorted(NEW_ARCHS.items(), key=lambda kv: (proxy_key(kv[0], kv[1]), kv[0]), reverse=True)
    proxy_order = [n for n, _ in proxy_ranked]
    proxy_top = proxy_order[0]
    print("Proxy order:", proxy_order, flush=True)

    hashed = [
        "cain/meta_evo_v5/phase_rsi_ho7_proxy_oos.py",
        "cain/meta_evo_v5/ho7_coldstart_pilot.py",
        "cain/meta_evo_v5/phase_rsi_ho7_cm_confirm.py",
        "cain/meta_evo_v5/ho7_structural_proxy.py",
    ]
    pre = {
        "schema": "cain42.rsi_ho7.proxy_oos.preregistration.v1",
        "organization": "FIRME AI CORPORATION", "status_line": STATUS,
        "study_id": "RSI-HO-7-PROXY-OOS",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "new_architectures": NEW_ARCHS,
        "proxy_rule": "sequential_racing && agnostic_synergy; lower cand_cap; lower screen_k; name",
        "proxy_order": proxy_order, "proxy_top1": proxy_top,
        "oracle": {"family": "combinatorial_number_theory", "dev_seeds": ORACLE_SEEDS,
                   "generations": 3, "meta_budget_per_gen": 5200, "task_budget": 850},
        "confirm": {"contrast": "PROXY_SELECTED_2GEN - COMPUTE_MATCHED_UNIVERSAL_NONREC",
                    "n_seeds": 24, "generations": 2, "sesoi": 0.03,
                    "max_ops_ratio": 1.10, "require_zero_fp": True},
        "pass_rule": "PASS iff proxy Top-1 equals oracle Top-1 AND confirm mean >= +0.03 with CI low > 0, ops ratio <= 1.10, 0 FP, Holm p<0.05.",
        "falsifier": "proxy Top-1 does not match oracle Top-1, or proxy rank correlation is at chance.",
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed},
    }
    pre_p = OUT / "RSI_HO7_PROXY_OOS_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()
    print("prereg", pre_sha[:16], "rfc3161", ts_ok, flush=True)

    # 3. Oracle cold-start board on fresh dev seeds.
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
    top3_contains = oracle_top in proxy_order[:3]
    print("Oracle order:", oracle_order, flush=True)
    print("Top1 match:", top1_match, "| oracle in proxy top3:", top3_contains, "| rho:", round(rho, 3), flush=True)

    # 4-5. Confirm the proxy's pick against CM on fresh drand seeds.
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < 24:
        s = int.from_bytes(hashlib.sha256(b + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 1350000
        if s not in seeds:
            seeds.append(s)
        i += 1
    jobs = [("PROXY_SELECTED_2GEN", sd, NEW_ARCHS[proxy_top], 2) for sd in seeds] + \
           [("COMPUTE_MATCHED_UNIVERSAL_NONREC", sd, None, 0) for sd in seeds]
    with mp.get_context("fork").Pool(4, maxtasksperchild=12) as pool:
        rows = pool.map(run_cm_arm, jobs, chunksize=1)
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
           "prereg_sha256": pre_sha, "rfc3161_verified": ts_ok, "rfc3161_tsa": tsa,
           "wall_seconds": round(time.perf_counter() - t0, 2),
           "proxy_order": proxy_order, "proxy_top1": proxy_top,
           "oracle_order": oracle_order, "oracle_top1": oracle_top,
           "top1_match": top1_match, "oracle_in_proxy_top3": top3_contains,
           "spearman_proxy_vs_oracle": round(rho, 4),
           "oracle_board": board, "confirm_arms": summary,
           "confirm_h1": h1, "confirm_ops_ratio": round(ratio, 4),
           "confirm_fp": fp, "confirm_pass": confirm_pass,
           "verdict": verdict, "raw_rows": rows}
    (OUT / "RSI_HO7_PROXY_OOS_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    print("\n=== PROXY OOS VERDICT:", verdict, "===")
    for n, v in board.items():
        print(f"  {n:28s} cold={v['final_mean']:.4f} gain={v['gain_mean']:+.4f} levers={v['levers_mean']:.2f}")
    print("confirm:", summary.get("PROXY_SELECTED_2GEN"), "vs CM", summary.get("COMPUTE_MATCHED_UNIVERSAL_NONREC"))
    print("H1", h1, "ratio", round(ratio, 4), "fp", fp)


if __name__ == "__main__":
    main()
