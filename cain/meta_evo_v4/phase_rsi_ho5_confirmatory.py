"""RSI-HO-5 confirmatory: does transfer-aware Q* selection defeat HO-4 overfitting?

Design (frozen before confirm seeds):
  * Candidate set, engine, budgets, blind evaluator: identical to HO-4.
  * Only the selection objective changes: worst training domain (LODO-min).
  * Arms include the HO-4 Q* and Level-3 Q1 as direct comparators.
  * Fresh drand seeds; 5 unseen domains (same families, fresh instances).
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
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, holm_bonferroni, tsr_stamp
from cain.meta_evo_v4.domains_8_v4 import UNSEEN_5_DOMAINS
from cain.meta_evo_v4.level4_meta_evolver import COMPETING_Q_ARCHITECTURES
from cain.meta_evo_v4.level4_meta_evolver_transfer import evolve_level4_q_star_transfer
from cain.meta_evo_v4.phase_rsi_ho4_confirmatory import (
    _GLOBAL_FROZEN_Q_STAR,
    run_ho4_arm_seed,
)

OUT = REPO / "CAIN42_SUPERORGANISM_V4_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

ARMS = (
    "LEVEL4_TRANSFER_AWARE_Q_STAR",
    "LEVEL4_V4_Q_STAR",
    "LEVEL3_STATIC_Q1",
    "LEVEL2_STATIC_Q0",
    "RANDOM_Q_ARCHITECTURE",
    "COMPUTE_MATCHED_NONRECURSIVE",
)


def _job(args):
    arm, seed, q_transfer = args
    try:
        if arm == "LEVEL4_TRANSFER_AWARE_Q_STAR":
            r = run_ho4_arm_seed(("LEVEL4_EVOLVED_Q_STAR", seed, q_transfer))
            r["arm"] = arm
            return r
        if arm == "LEVEL4_V4_Q_STAR":
            r = run_ho4_arm_seed(("LEVEL4_EVOLVED_Q_STAR", seed, _GLOBAL_FROZEN_Q_STAR))
            r["arm"] = arm
            return r
        return run_ho4_arm_seed((arm, seed, q_transfer))
    except Exception as e:  # noqa: BLE001
        return {"arm": arm, "seed": seed, "error": f"{type(e).__name__}: {e}"}


def main(n_seeds: int = 24):
    print("=== HO-5 training: transfer-aware Q* selection (LODO-min) ===", flush=True)
    l4 = evolve_level4_q_star_transfer([2001, 2002, 2003, 2004], task_budget=850,
                                       meta_budget_per_gen=10500, n_gens=4)
    q_transfer = l4["evolved_q_star"]
    print("Q*_transfer =", q_transfer["name"], "| rule =", l4["selection_rule"], flush=True)
    for r in l4["round1_competing_architectures"]:
        print(f"  {r['name']:30s} mean={r['mean_solve']:.4f} lodo_min={r['lodo_min']:.4f} "
              f"per_dom={r['per_domain']} score={r['tournament_score']:.4f}", flush=True)

    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 1200000
        if s not in seeds:
            seeds.append(s)
        i += 1

    hashed = [
        "cain/meta_evo_v4/domains_8_v4.py",
        "cain/meta_evo_v4/blinded_evaluator_v4.py",
        "cain/meta_evo_v4/empty_lib_engine_v4.py",
        "cain/meta_evo_v4/level4_meta_evolver.py",
        "cain/meta_evo_v4/level4_meta_evolver_transfer.py",
        "cain/meta_evo_v4/phase_rsi_ho4_confirmatory.py",
        "cain/meta_evo_v4/phase_rsi_ho5_confirmatory.py",
    ]
    pre = {
        "schema": "cain42.rsi_ho5.preregistration.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS,
        "study_id": "RSI-HO-5",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "n_seeds": n_seeds,
        "design_disclosure": "Selector designed after observing the HO-4 Gate D failure. Same 5 unseen domain families; fresh instances and fresh drand seeds. This is a bounded test of the selection-objective hypothesis, not blind domain discovery.",
        "selection_rule": l4["selection_rule"],
        "training_tournament": l4,
        "frozen_q_transfer": q_transfer,
        "frozen_v4_q_star": _GLOBAL_FROZEN_Q_STAR,
        "randomness_beacon": dr,
        "seeds": seeds,
        "arms": list(ARMS),
        "primary_endpoints": {
            "E1_TRANSFER_vs_Q1": {"sesoi": 0.03, "max_ops_ratio": 1.10, "require_zero_fp": True},
            "E2_TRANSFER_vs_V4_Q_STAR": {"sesoi": 0.05, "require_zero_fp": True},
            "E3_TRANSFER_vs_Q0": {"sesoi": 0.04, "require_zero_fp": True},
        },
        "decision_rule": (
            "TRANSFER_AWARE_LEVEL4_SUPPORTED iff E1,E2,E3 pass with Holm p<0.05 and 0 FP. "
            "TRANSFER_AWARE_LEVEL4_RECOVERS_BASELINE iff E2 passes and E1 CI_low > -0.02 (matches Q1, does not beat it). "
            "Else TRANSFER_AWARE_LEVEL4_NOT_SUPPORTED."
        ),
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed},
    }
    pre_p = OUT / "RSI_HO5_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()
    print(f"HO-5 prereg frozen sha={pre_sha[:16]} rfc3161={ts_ok} ({tsa})", flush=True)

    jobs = [(a, sd, q_transfer) for a in ARMS for sd in seeds]
    print(f"Running {len(jobs)} confirmatory runs...", flush=True)
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=12) as pool:
        rows = pool.map(_job, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        if "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]

    summary = {}
    for a in ARMS:
        if a not in by:
            summary[a] = {"error": "no rows"}
            continue
        sv = val(a, "unseen_5dom_solve")
        summary[a] = {
            "n": len(sv),
            "unseen_5dom_mean": round(st.fmean(sv), 6),
            "unseen_5dom_sd": round(st.stdev(sv), 6) if len(sv) > 1 else 0.0,
            "levers_mean": round(st.fmean(val(a, "levers_discovered")), 2),
            "full_ops_mean": round(st.fmean(val(a, "full_ops")), 1),
            "cap_per_10k_ops_mean": round(st.fmean(val(a, "cap_per_10k_ops")), 6),
            "false_positives": sum(val(a, "false_positives")),
            "per_domain_mean": {d: round(st.fmean(by[a][s]["per_domain"][d] for s in seeds), 4)
                                for d in UNSEEN_5_DOMAINS},
        }

    hyps = {
        "H1_TRANSFER_vs_Q1": paired_stats(val("LEVEL4_TRANSFER_AWARE_Q_STAR", "unseen_5dom_solve"), val("LEVEL3_STATIC_Q1", "unseen_5dom_solve")),
        "H2_TRANSFER_vs_V4_Q_STAR": paired_stats(val("LEVEL4_TRANSFER_AWARE_Q_STAR", "unseen_5dom_solve"), val("LEVEL4_V4_Q_STAR", "unseen_5dom_solve")),
        "H3_TRANSFER_vs_Q0": paired_stats(val("LEVEL4_TRANSFER_AWARE_Q_STAR", "unseen_5dom_solve"), val("LEVEL2_STATIC_Q0", "unseen_5dom_solve")),
    }
    holm = holm_bonferroni({k: v["p_one_sided_approx"] for k, v in hyps.items()})
    for k in hyps:
        hyps[k]["holm"] = holm[k]

    r_q1 = round(summary["LEVEL4_TRANSFER_AWARE_Q_STAR"]["full_ops_mean"] / max(1.0, summary["LEVEL3_STATIC_Q1"]["full_ops_mean"]), 4)
    fp = summary["LEVEL4_TRANSFER_AWARE_Q_STAR"]["false_positives"]
    e1 = bool(hyps["H1_TRANSFER_vs_Q1"]["mean"] >= 0.03 and hyps["H1_TRANSFER_vs_Q1"]["holm"]["significant_alpha_005"] and r_q1 <= 1.10 and fp == 0)
    e2 = bool(hyps["H2_TRANSFER_vs_V4_Q_STAR"]["mean"] >= 0.05 and hyps["H2_TRANSFER_vs_V4_Q_STAR"]["holm"]["significant_alpha_005"])
    e3 = bool(hyps["H3_TRANSFER_vs_Q0"]["mean"] >= 0.04 and hyps["H3_TRANSFER_vs_Q0"]["holm"]["significant_alpha_005"])
    if e1 and e2 and e3 and fp == 0:
        verdict = "TRANSFER_AWARE_LEVEL4_SUPPORTED"
    elif e2 and hyps["H1_TRANSFER_vs_Q1"]["ci95_t"][0] > -0.02 and fp == 0:
        verdict = "TRANSFER_AWARE_LEVEL4_RECOVERS_BASELINE"
    else:
        verdict = "TRANSFER_AWARE_LEVEL4_NOT_SUPPORTED"

    res = {
        "schema": "cain42.rsi_ho5.results.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS,
        "study_id": "RSI-HO-5",
        "prereg_sha256": pre_sha,
        "rfc3161_verified": ts_ok,
        "rfc3161_tsa": tsa,
        "wall_seconds": wall,
        "n_seeds": n_seeds,
        "training_tournament": l4,
        "arms": summary,
        "hypotheses_holm_corrected": hyps,
        "compute_ratio_vs_q1": r_q1,
        "primary_endpoints": {"E1": e1, "E2": e2, "E3": e3},
        "verdict": verdict,
        "raw_rows": rows,
    }
    (OUT / "RSI_HO5_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"\n=== HO-5 VERDICT: {verdict} ===", flush=True)
    for k, v in hyps.items():
        print(f"  {k:28s} diff={v['mean']:+.4f} CI={v['ci95_t']} holm_p={v['holm']['holm_adjusted_p']:.6f}", flush=True)


if __name__ == "__main__":
    main()
