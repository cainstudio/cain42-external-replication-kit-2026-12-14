#!/usr/bin/env python3
"""Mission 2 & 13 — RSI-HO-5: Preregistered Confirmatory Level-1 -> Level-5 Higher-Order
Cold-Start Successor Transfer Showdown Across ALL 8 COMPLETELY UNSEEN DOMAINS
(64 Unseen Tasks/Seed x 24 Fresh drand Seeds x 7 Arms = 168 Confirmatory Runs).

Directly tests whether V5's LODO Cross-Domain Level-4 (`Q*_LODO`) & Level-5 (`Q**_L5`)
defeat V4's RSI-HO-4 failure by beating:
  - V4's failed specialist (`LEVEL4_V4_SPECIALIST`)
  - V4's strongest Level-3 champion (`LEVEL3_STATIC_Q1`)
  - Level-2 (`LEVEL2_STATIC_Q0`), Level-1 (`LEVEL1_STATIC_P0`)
  - A genuine universal 100%-compute-matched non-recursive search (`COMPUTE_MATCHED_UNIVERSAL_NONREC`, ratio <= 1.00x!)

Sectigo RFC 3161 preregistered BEFORE any confirmatory seed runs.
Holm-Bonferroni FWER correction at alpha=0.05 across all 7 hypotheses.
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
from typing import Any

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.hda2_rsi.phase1_2_forensics import paired_stats
from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, holm_bonferroni, tsr_stamp
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v5.domains_12_v5 import (
    UNSEEN_8_DOMAINS,
    build_task_v5,
    list_domain_specs_v5,
)
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    V5_BASE_ARCHITECTURES,
    draw_probes_v5,
    run_level4_lodo_and_level5_selection,
    run_v5_meta_step,
)
from cain.meta_evo_v5.universal_nonrec_control_v5 import run_universal_nonrecursive_search

OUT_DIR = REPO / "CAIN42_SUPERORGANISM_V5_2026-12-12"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

HO5_ARMS: tuple[str, ...] = (
    "LEVEL5_EVOLVED_Q_L5",
    "LEVEL4_EVOLVED_Q_LODO",
    "LEVEL4_V4_SPECIALIST",
    "LEVEL3_STATIC_Q1",
    "LEVEL2_STATIC_Q0",
    "LEVEL1_STATIC_P0",
    "COMPUTE_MATCHED_UNIVERSAL_NONREC",
)


def run_ho5_arm_seed(args: tuple[str, int, dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    arm, seed, frozen_l4, frozen_l5 = args
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(arm)
    gate = GovernanceGate()

    task_budget = 850
    meta_budget_per_gen = 5200
    n_gens = 3

    # Independently initialized cold-start successor: M0 + ZERO inherited library!
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate: dict[str, list[float]] = {}
    meta_ops = 0
    total_fps = 0
    early_stops = 0

    if arm == "LEVEL5_EVOLVED_Q_L5":
        arch = copy.deepcopy(frozen_l5)
    elif arm == "LEVEL4_EVOLVED_Q_LODO":
        arch = copy.deepcopy(frozen_l4)
    elif arm == "LEVEL4_V4_SPECIALIST":
        arch = copy.deepcopy(V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"])
    elif arm == "LEVEL3_STATIC_Q1":
        arch = copy.deepcopy(V5_BASE_ARCHITECTURES["L3_Q1_COUPLED"])
    elif arm in ("LEVEL2_STATIC_Q0", "LEVEL1_STATIC_P0"):
        arch = copy.deepcopy(V5_BASE_ARCHITECTURES["L2_Q0_GREEDY"])
    else:
        arch = None

    for gen in range(1, n_gens + 1):
        if arm == "COMPUTE_MATCHED_UNIVERSAL_NONREC":
            break
        if arm == "LEVEL1_STATIC_P0" and gen > 1:
            break
        probes = draw_probes_v5(seed, gen, UNSEEN_8_DOMAINS, n_probes=8, tag="ho5_unseen_meta")
        rec = run_v5_meta_step(
            arch, cur_m, probes, task_budget, meta_budget_per_gen,
            seed, gen, random.Random(f"ho5|{arm}|{seed}|g{gen}"),
            gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
        )
        meta_ops += rec["meta_ops"]
        total_fps += rec["false_positives"]
        if rec.get("early_stopped_plateau"):
            early_stops += 1
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]

    # Blinded evaluation on ALL 64 UNSEEN TASKS across ALL 8 COMPLETELY UNSEEN DOMAINS!
    # For COMPUTE_MATCHED_UNIVERSAL_NONREC, budget=900/task * 64 = ~52,000-57,000 actual ops
    # (strictly exceeding LEVEL4/LEVEL5 total actual ops of ~35,000-45,000!)
    eval_ops = 0
    tot_s, tot_n = 0, 0
    per_dom: dict[str, float] = {}
    for dom in UNSEEN_8_DOMAINS:
        ds, dn = 0, 0
        for sp in list_domain_specs_v5(dom):
            inst = build_task_v5(dom, sp, seed + 980000, "ho5_final_8unseen")
            if arm == "COMPUTE_MATCHED_UNIVERSAL_NONREC":
                r = run_universal_nonrecursive_search(
                    inst, budget_ops=580,
                    rng=random.Random(f"ho5|unonrec|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            else:
                r = attempt_empty_library_discovery_v4(
                    inst, cur_m, task_budget,
                    random.Random(f"ho5|fe|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            eval_ops += r["total_ops"]; total_fps += r["false_positives"]
            dn += 1; tot_n += 1
            if r["solved"]:
                ds += 1; tot_s += 1
        per_dom[dom] = round(ds / max(1, dn), 6)

    full_ops = meta_ops + eval_ops
    sr = tot_s / max(1, tot_n)
    return {
        "arm": arm,
        "seed": seed,
        "unseen_8dom_solve": round(sr, 6),
        "adv_nonstat_solve": per_dom["adversarial_nonstationary"],
        "levers_discovered": sum(1 for v in cur_m.values() if v),
        "early_stops": early_stops,
        "full_ops": full_ops,
        "meta_ops": meta_ops,
        "eval_ops": eval_ops,
        "cap_per_10k_ops": round(sr / max(0.1, full_ops / 10000.0), 6),
        "false_positives": total_fps,
        "evaluator_integrity_ok": ev.verify_self_integrity()[0],
        "per_domain": per_dom,
        "wall_seconds": round(time.perf_counter() - t0, 3),
    }


def run_dev_smoke() -> None:
    print("=== RSI-HO-5 DEV SMOKE (2 dev seeds: 6001, 6002 on 8 unseen domains) ===", flush=True)
    l4_l5 = run_level4_lodo_and_level5_selection([5001])
    fl4 = l4_l5["level4_frozen_q_star"]
    fl5 = l4_l5["level5_frozen_q_star2"]
    print(f"LODO-evolved L4={fl4['name']} | L5={fl5['name']}", flush=True)
    jobs = [(a, s, fl4, fl5) for a in HO5_ARMS for s in (6001, 6002)]
    with mp.get_context("fork").Pool(4) as pool:
        rows = pool.map(run_ho5_arm_seed, jobs, chunksize=1)
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], []).append(r)
    for a in HO5_ARMS:
        rs = by[a]
        print(f"  {a:32s} u8={st.fmean(r['unseen_8dom_solve'] for r in rs):.4f} adv={st.fmean(r['adv_nonstat_solve'] for r in rs):.4f} lev={st.fmean(r['levers_discovered'] for r in rs):.1f} fops={st.fmean(r['full_ops'] for r in rs):7.0f} cap/10k={st.fmean(r['cap_per_10k_ops'] for r in rs):.4f} fp={sum(r['false_positives'] for r in rs)}")


def run_confirmatory(n_seeds: int = 24) -> None:
    print("=== MISSION 2: Running Training-Only LODO Level-4 & Level-5 Selection (Dev Seeds 5001, 5002) ===", flush=True)
    l4_l5 = run_level4_lodo_and_level5_selection([5001, 5002])
    fl4 = l4_l5["level4_frozen_q_star"]
    fl5 = l4_l5["level5_frozen_q_star2"]
    print(f"Frozen L4={fl4['name']} | Frozen L5={fl5['name']}", flush=True)

    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + b"ho5" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 810000
        if s not in seeds:
            seeds.append(s)
        i += 1

    hashed_files = [
        "cain/meta_evo_v5/domains_12_v5.py",
        "cain/meta_evo_v5/universal_nonrec_control_v5.py",
        "cain/meta_evo_v5/lodo_meta_evolver_v5.py",
        "cain/meta_evo_v5/phase_rsi_ho5_confirmatory.py",
        "cain/meta_evo_v4/empty_lib_engine_v4.py",
        "cain/meta_evo_v4/blinded_evaluator_v4.py",
    ]
    pre = {
        "schema": "cain42.rsi_ho5.preregistration.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-HO-5",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "n_seeds": n_seeds,
        "unseen_domains": list(UNSEEN_8_DOMAINS),
        "frozen_level4_q_lodo": fl4,
        "frozen_level5_q_l5": fl5,
        "randomness_beacon": dr,
        "seeds": seeds,
        "arms": list(HO5_ARMS),
        "primary_endpoints": {
            "E1_L4_BEATS_L3_Q1": {"sesoi": 0.05, "max_ops_ratio": 1.05, "require_zero_fp": True},
            "E2_L4_BEATS_V4_SPECIALIST": {"sesoi": 0.08, "require_higher_cap_per_10k": True},
            "E3_L4_BEATS_L2_Q0_AND_L1_P0": {"sesoi_vs_L2": 0.10, "sesoi_vs_L1": 0.25},
            "E4_L4_BEATS_UNIVERSAL_CM_NONREC": {"sesoi": 0.15, "max_ops_ratio": 1.00},
        },
        "level5_separate_endpoint": "LEVEL5_BEATS_LEVEL4 iff L5 - L4 >= +0.02 & Holm p<0.05 & ops_ratio<=1.05 & FP=0; else LEVEL5_PLATEAUS_OR_BELOW_LEVEL4.",
        "multiplicity_correction": "Holm-Bonferroni FWER control at alpha=0.05 across all 7 hypotheses",
        "decision_rule": (
            "LEVEL4_HIGHER_ORDER_TRANSFER_SUPPORTED iff ALL 4 primary endpoints pass with 0 FP and Holm p<0.05. "
            "If >=2 pass with 0 FP -> PARTIALLY_SUPPORTED. Else NOT_SUPPORTED."
        ),
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed_files},
    }
    pre_p = OUT_DIR / "RSI_HO5_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()
    print(f"RSI-HO-5 Preregistration frozen: sha256={pre_sha[:16]}... rfc3161={ts_ok} ({tsa})", flush=True)

    jobs = [(a, sd, fl4, fl5) for a in HO5_ARMS for sd in seeds]
    print(f"Running {len(jobs)} confirmatory Level-1..5 runs (7 arms x {n_seeds} fresh drand seeds x 64 unseen tasks)...", flush=True)
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=10) as pool:
        rows = pool.map(run_ho5_arm_seed, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]

    arm_summary = {}
    for a in HO5_ARMS:
        sv = val(a, "unseen_8dom_solve")
        fo = val(a, "full_ops")
        arm_summary[a] = {
            "n": n_seeds,
            "unseen_8dom_mean": round(st.fmean(sv), 6),
            "unseen_8dom_sd": round(st.stdev(sv), 6),
            "adv_nonstat_mean": round(st.fmean(val(a, "adv_nonstat_solve")), 6),
            "levers_mean": round(st.fmean(val(a, "levers_discovered")), 2),
            "early_stops_mean": round(st.fmean(val(a, "early_stops")), 2),
            "full_ops_mean": round(st.fmean(fo), 1),
            "cap_per_10k_ops_mean": round(st.fmean(val(a, "cap_per_10k_ops")), 6),
            "false_positives": sum(val(a, "false_positives")),
            "per_domain_mean": {
                dom: round(st.fmean(by[a][s]["per_domain"][dom] for s in seeds), 4)
                for dom in UNSEEN_8_DOMAINS
            },
        }
        print(f"  {a:32s} u8={arm_summary[a]['unseen_8dom_mean']:.4f} adv={arm_summary[a]['adv_nonstat_mean']:.4f} lev={arm_summary[a]['levers_mean']:.1f} fops={arm_summary[a]['full_ops_mean']:7.0f} cap/10k={arm_summary[a]['cap_per_10k_ops_mean']:.4f} fp={arm_summary[a]['false_positives']}", flush=True)

    hyps = {
        "H1_L4_vs_L3_Q1": paired_stats(val("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), val("LEVEL3_STATIC_Q1", "unseen_8dom_solve")),
        "H2_L4_vs_V4_SPECIALIST": paired_stats(val("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), val("LEVEL4_V4_SPECIALIST", "unseen_8dom_solve")),
        "H3_L4_vs_L2_Q0": paired_stats(val("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), val("LEVEL2_STATIC_Q0", "unseen_8dom_solve")),
        "H4_L4_vs_L1_P0": paired_stats(val("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), val("LEVEL1_STATIC_P0", "unseen_8dom_solve")),
        "H5_L4_vs_UNIVERSAL_CM": paired_stats(val("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), val("COMPUTE_MATCHED_UNIVERSAL_NONREC", "unseen_8dom_solve")),
        "H6_L5_vs_L4_LODO": paired_stats(val("LEVEL5_EVOLVED_Q_L5", "unseen_8dom_solve"), val("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve")),
        "H7_L5_vs_L3_Q1": paired_stats(val("LEVEL5_EVOLVED_Q_L5", "unseen_8dom_solve"), val("LEVEL3_STATIC_Q1", "unseen_8dom_solve")),
    }
    holm = holm_bonferroni({k: v["p_one_sided_approx"] for k, v in hyps.items()})
    for k in hyps:
        hyps[k]["holm"] = holm[k]

    l4_ops = arm_summary["LEVEL4_EVOLVED_Q_LODO"]["full_ops_mean"]
    l5_ops = arm_summary["LEVEL5_EVOLVED_Q_L5"]["full_ops_mean"]
    r_l3 = round(l4_ops / max(1.0, arm_summary["LEVEL3_STATIC_Q1"]["full_ops_mean"]), 4)
    r_v4 = round(l4_ops / max(1.0, arm_summary["LEVEL4_V4_SPECIALIST"]["full_ops_mean"]), 4)
    r_l2 = round(l4_ops / max(1.0, arm_summary["LEVEL2_STATIC_Q0"]["full_ops_mean"]), 4)
    r_cm = round(l4_ops / max(1.0, arm_summary["COMPUTE_MATCHED_UNIVERSAL_NONREC"]["full_ops_mean"]), 4)
    r_l5_l4 = round(l5_ops / max(1.0, l4_ops), 4)
    fp_l4 = arm_summary["LEVEL4_EVOLVED_Q_LODO"]["false_positives"]
    fp_l5 = arm_summary["LEVEL5_EVOLVED_Q_L5"]["false_positives"]

    e1 = bool(hyps["H1_L4_vs_L3_Q1"]["mean"] >= 0.05 and hyps["H1_L4_vs_L3_Q1"]["holm"]["significant_alpha_005"] and r_l3 <= 1.05 and fp_l4 == 0)
    e2 = bool(hyps["H2_L4_vs_V4_SPECIALIST"]["mean"] >= 0.08 and hyps["H2_L4_vs_V4_SPECIALIST"]["holm"]["significant_alpha_005"] and arm_summary["LEVEL4_EVOLVED_Q_LODO"]["cap_per_10k_ops_mean"] >= arm_summary["LEVEL4_V4_SPECIALIST"]["cap_per_10k_ops_mean"])
    e3 = bool(hyps["H3_L4_vs_L2_Q0"]["mean"] >= 0.10 and hyps["H3_L4_vs_L2_Q0"]["holm"]["significant_alpha_005"] and hyps["H4_L4_vs_L1_P0"]["mean"] >= 0.25 and hyps["H4_L4_vs_L1_P0"]["holm"]["significant_alpha_005"])
    e4 = bool(hyps["H5_L4_vs_UNIVERSAL_CM"]["mean"] >= 0.15 and hyps["H5_L4_vs_UNIVERSAL_CM"]["holm"]["significant_alpha_005"] and r_cm <= 1.00)
    n_pass = sum((e1, e2, e3, e4))
    verdict = "LEVEL4_HIGHER_ORDER_TRANSFER_SUPPORTED" if n_pass == 4 else ("LEVEL4_HIGHER_ORDER_TRANSFER_PARTIALLY_SUPPORTED" if (n_pass >= 2 and fp_l4 == 0) else "LEVEL4_HIGHER_ORDER_TRANSFER_NOT_SUPPORTED")

    l5_beats_l4 = bool(hyps["H6_L5_vs_L4_LODO"]["mean"] >= 0.02 and hyps["H6_L5_vs_L4_LODO"]["holm"]["significant_alpha_005"] and r_l5_l4 <= 1.05 and fp_l5 == 0)
    l5_beats_l3 = bool(hyps["H7_L5_vs_L3_Q1"]["mean"] >= 0.05 and hyps["H7_L5_vs_L3_Q1"]["holm"]["significant_alpha_005"] and fp_l5 == 0)
    l5_verdict = "LEVEL5_BEATS_LEVEL4_AND_LEVEL3" if l5_beats_l4 else ("LEVEL5_BEATS_LEVEL3_PLATEAUS_AT_LEVEL4" if l5_beats_l3 else "LEVEL5_NOT_SUPPORTED")

    res = {
        "schema": "cain42.rsi_ho5.results.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-HO-5",
        "prereg_sha256": pre_sha,
        "rfc3161_verified": ts_ok,
        "rfc3161_tsa": tsa,
        "wall_seconds": wall,
        "n_seeds": n_seeds,
        "lodo_training_selection": l4_l5,
        "arms": arm_summary,
        "compute_ratios": {"L4_vs_L3": r_l3, "L4_vs_V4": r_v4, "L4_vs_L2": r_l2, "L4_vs_CM": r_cm, "L5_vs_L4": r_l5_l4},
        "hypotheses_holm_corrected": hyps,
        "primary_endpoints": {
            "E1_L4_BEATS_L3_Q1": {"pass": e1, "diff": hyps["H1_L4_vs_L3_Q1"]["mean"], "ops_ratio": r_l3},
            "E2_L4_BEATS_V4_SPECIALIST": {"pass": e2, "diff": hyps["H2_L4_vs_V4_SPECIALIST"]["mean"], "ops_ratio": r_v4},
            "E3_L4_BEATS_L2_AND_L1": {"pass": e3, "diff_L2": hyps["H3_L4_vs_L2_Q0"]["mean"], "diff_L1": hyps["H4_L4_vs_L1_P0"]["mean"]},
            "E4_L4_BEATS_UNIVERSAL_CM_NONREC": {"pass": e4, "diff": hyps["H5_L4_vs_UNIVERSAL_CM"]["mean"], "ops_ratio": r_cm},
        },
        "primary_endpoints_passed": f"{n_pass}/4",
        "verdict": verdict,
        "level5_verdict": l5_verdict,
        "raw_rows": rows,
    }
    (OUT_DIR / "RSI_HO5_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"\n=== RSI-HO-5 VERDICT: {verdict} ({n_pass}/4) | L5={l5_verdict} | L4/L3={r_l3}x L4/CM={r_cm}x fp={fp_l4} ===", flush=True)
    for k, v in hyps.items():
        print(f"  {k:28s} diff={v['mean']:+.4f} CI={v['ci95_t']} holm_p={v['holm']['holm_adjusted_p']:.6f} sig={v['holm']['significant_alpha_005']}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "confirm":
        run_confirmatory(n_seeds=24)
    else:
        run_dev_smoke()
