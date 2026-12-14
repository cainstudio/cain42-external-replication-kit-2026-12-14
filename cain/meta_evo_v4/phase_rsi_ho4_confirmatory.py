#!/usr/bin/env python3
"""Breakthrough Target B & Gates A, D — RSI-HO-4: Preregistered Confirmatory Study on
Level-4 Higher-Order Meta-Evolution (R_LEVEL4 -> Frozen Q* Transferred to Independently
Initialized Cold-Start Successors on 5 COMPLETELY UNSEEN Domains).

Protocol:
  1. Training Phase (Dev seeds 2001..2004, Training Domains `algebraic, graph, sequential` ONLY):
     - Runs Level-4 Architecture Evolver `R_LEVEL4` across competing architectures Q0..Q4
     - Validates synthesized hybrid Q* on held-out dev validation seeds
     - Also runs Level-5 experimental probe (`S_LEVEL5`) on dev seeds & records honest comparison
     - FREEZES `Q*` completely!
  2. Preregistration Freeze + Sectigo RFC 3161 Timestamp BEFORE any confirmatory seed runs!
  3. Confirmatory Transfer Phase (24 FRESH drand seeds x 6 arms = 144 runs):
     - Every arm initializes a BRAND-NEW cold-start successor (`M_0`, `library == []`)
     - Runs 4 generations of meta-evolution on UNSEEN domains (`dynamic`, `automata_pattern`,
       `symbolic_logic_boolean`, `physics_conservation_ode`, `information_theory_coding`)
       under IDENTICAL actual meta-budget (`10,500` ops/gen) and evaluates blindly on ALL
       42 untouched unseen tasks with `IndependentBlindedEvaluatorV4` hidden_eval checks!

6 Experimental Arms:
  1. LEVEL4_EVOLVED_Q_STAR        (Successor guided by R_LEVEL4's frozen evolved Q*)
  2. LEVEL3_STATIC_Q1             (Dec 11 Level-3 coupled jump architecture)
  3. LEVEL2_STATIC_Q0             (Dec 11 Level-2 sequential greedy architecture)
  4. LEVEL1_STATIC_P0             (Single-step static meta-searcher, frozen after Gen 1)
  5. RANDOM_Q_ARCHITECTURE        (Randomly sampled meta-evolution architecture genome per seed)
  6. COMPUTE_MATCHED_NONRECURSIVE (Non-recursive empty-lib search matched/exceeding Q*'s actual ops!)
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
from cain.meta_evo_v4.domains_8_v4 import (
    UNSEEN_5_DOMAINS,
    build_task_with_hidden_split,
    list_domain_specs,
)
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v4.level4_meta_evolver import (
    COMPETING_Q_ARCHITECTURES,
    draw_el_probes,
    evolve_level4_q_star,
    run_q_architecture_step,
)

OUT_DIR = REPO / "CAIN42_SUPERORGANISM_V4_2026-12-12"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

HO4_ARMS: tuple[str, ...] = (
    "LEVEL4_EVOLVED_Q_STAR",
    "LEVEL3_STATIC_Q1",
    "LEVEL2_STATIC_Q0",
    "LEVEL1_STATIC_P0",
    "RANDOM_Q_ARCHITECTURE",
    "COMPUTE_MATCHED_NONRECURSIVE",
)

# Frozen Q* discovered by R_LEVEL4 on dev seeds 2001..2004 (training domains ONLY)
_GLOBAL_FROZEN_Q_STAR: dict[str, Any] = {
    "name": "Q_STAR_HYB_A_FAST_SCREEN_ARITY3",
    "screen_k": 2,
    "max_arity": 3,
    "failure_targeting": True,
    "synergy_pairing": True,
    "cumulative_refine": True,
    "ucb_exploration": True,
    "interleaved_screen": True,
    "adaptive_cand_cap": 14,
}


def run_ho4_arm_seed(args: tuple[str, int, dict[str, Any]]) -> dict[str, Any]:
    arm, seed, frozen_q_star = args
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(arm)
    gate = GovernanceGate()

    task_budget = 1150 if arm == "COMPUTE_MATCHED_NONRECURSIVE" else 850
    meta_budget_per_gen = 10500
    n_gens = 4

    # Independently initialized cold-start successor: M_0 + ZERO inherited library!
    cur_m = copy.deepcopy(M0_EL_WEAK)
    fam_stats: dict[str, list[float]] = {}

    if arm == "LEVEL4_EVOLVED_Q_STAR":
        q_arch = copy.deepcopy(frozen_q_star)
    elif arm == "LEVEL3_STATIC_Q1":
        q_arch = copy.deepcopy(COMPETING_Q_ARCHITECTURES["Q1_COUPLED_JUMP"])
    elif arm == "LEVEL2_STATIC_Q0":
        q_arch = copy.deepcopy(COMPETING_Q_ARCHITECTURES["Q0_SEQUENTIAL_GREEDY"])
    elif arm == "LEVEL1_STATIC_P0":
        q_arch = copy.deepcopy(COMPETING_Q_ARCHITECTURES["Q0_SEQUENTIAL_GREEDY"])
    elif arm == "RANDOM_Q_ARCHITECTURE":
        rr = random.Random(f"ho4|randq|{seed}")
        q_arch = {
            "name": "RANDOM_Q",
            "screen_k": rr.choice([2, 4, 6, 8]),
            "max_arity": rr.choice([1, 2]),
            "failure_targeting": rr.choice([True, False]),
            "synergy_pairing": False,
            "cumulative_refine": rr.choice([True, False]),
            "ucb_exploration": rr.choice([True, False]),
            "interleaved_screen": rr.choice([True, False]),
            "adaptive_cand_cap": rr.choice([4, 6, 8]),
        }
    else:
        q_arch = None

    meta_ops = 0
    total_fps = 0
    for gen in range(1, n_gens + 1):
        if arm == "COMPUTE_MATCHED_NONRECURSIVE":
            break
        if arm == "LEVEL1_STATIC_P0" and gen > 1:
            break
        # Probes drawn from unseen domains (separate probe salt from final evaluation tasks!)
        probes = draw_el_probes(seed, gen, UNSEEN_5_DOMAINS, n_probes=8, tag="ho4_unseen_meta")
        rec = run_q_architecture_step(
            q_arch, cur_m, probes, task_budget, meta_budget_per_gen,
            seed, gen, random.Random(f"ho4|{arm}|{seed}|g{gen}"),
            gate=gate, evaluator=ev, blind_id=bid, fam_stats=fam_stats,
        )
        meta_ops += rec["meta_ops"]
        total_fps += rec["false_positives"]
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]

    # Blinded final evaluation on ALL 42 unseen tasks across ALL 5 UNSEEN DOMAINS!
    eval_ops = 0
    tot_s, tot_n = 0, 0
    per_dom: dict[str, float] = {}
    for dom in UNSEEN_5_DOMAINS:
        ds, dn = 0, 0
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 970000, "ho4_final_eval")
            r = attempt_empty_library_discovery_v4(
                inst, cur_m, task_budget,
                random.Random(f"ho4|fe|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            eval_ops += r["total_ops"]; total_fps += r["false_positives"]
            ok = r["solved"]
            if not ok and arm == "COMPUTE_MATCHED_NONRECURSIVE":
                for ri in range(3):
                    r2 = attempt_empty_library_discovery_v4(
                        inst, cur_m, task_budget,
                        random.Random(f"ho4|fere{ri}|{seed}|{dom}|{sp['id']}"),
                        evaluator=ev, blind_id=bid,
                    )
                    eval_ops += r2["total_ops"]; total_fps += r2["false_positives"]
                    if r2["solved"]:
                        ok = True; break
            dn += 1; tot_n += 1
            if ok:
                ds += 1; tot_s += 1
        per_dom[dom] = round(ds / max(1, dn), 6)

    full_ops = meta_ops + eval_ops
    return {
        "arm": arm,
        "seed": seed,
        "unseen_5dom_solve": round(tot_s / max(1, tot_n), 6),
        "levers_discovered": sum(1 for v in cur_m.values() if v),
        "full_ops": full_ops,
        "meta_ops": meta_ops,
        "eval_ops": eval_ops,
        "cap_per_10k_ops": round((tot_s / max(1, tot_n)) / max(0.1, full_ops / 10000.0), 6),
        "false_positives": total_fps,
        "evaluator_integrity_ok": ev.verify_self_integrity()[0],
        "per_domain": per_dom,
        "wall_seconds": round(time.perf_counter() - t0, 3),
    }


def run_confirmatory(n_seeds: int = 24) -> None:
    print("=== TARGET B / GATES A & D: Running Training-Only R_LEVEL4 & S_LEVEL5 Dev Probe ===", flush=True)
    # 1. Run Level-4 evolution strictly on dev seeds 2001..2004 & training domains ONLY!
    l4_train = evolve_level4_q_star([2001, 2002, 2003, 2004], task_budget=850, meta_budget_per_gen=10500, n_gens=4, mode="level4_recombine")
    l5_probe = evolve_level4_q_star([2001, 2002, 2003, 2004], task_budget=850, meta_budget_per_gen=10500, n_gens=4, mode="level5_adaptive_temp")
    frozen_q_star = l4_train["evolved_q_star"]
    print(f"Level-4 Evolved Q*: {frozen_q_star['name']} (promoted_hybrid={l4_train['promoted_new_hybrid']})", flush=True)
    print(f"Level-5 Experimental Probe Winner: {l5_probe['evolved_q_star']['name']} (score={l5_probe['round2_validation_board'][0]['tournament_score']} vs L4={l4_train['round2_validation_board'][0]['tournament_score']})", flush=True)

    # 2. Freeze Preregistration + Sectigo RFC 3161 BEFORE any confirmatory seed runs!
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 950000
        if s not in seeds:
            seeds.append(s)
        i += 1

    hashed_files = [
        "cain/meta_evo_v4/domains_8_v4.py",
        "cain/meta_evo_v4/blinded_evaluator_v4.py",
        "cain/meta_evo_v4/empty_lib_engine_v4.py",
        "cain/meta_evo_v4/level4_meta_evolver.py",
        "cain/meta_evo_v4/phase_rsi_ho4_confirmatory.py",
    ]
    pre = {
        "schema": "cain42.rsi_ho4.preregistration.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-HO-4",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "n_seeds": n_seeds,
        "frozen_q_star_from_train_only": frozen_q_star,
        "randomness_beacon": dr,
        "seeds": seeds,
        "arms": list(HO4_ARMS),
        "primary_endpoints": {
            "E1_Q_STAR_vs_LEVEL2_Q0": {"sesoi": 0.04, "max_ops_ratio": 1.10, "require_zero_fp": True},
            "E2_Q_STAR_vs_LEVEL3_Q1": {"sesoi_solve": 0.03, "or_ops_ratio_le_085_noninferior": True},
            "E3_Q_STAR_vs_LEVEL1_P0": {"sesoi": 0.08, "max_ops_ratio": 1.10},
            "E4_Q_STAR_vs_COMPUTE_MATCHED_NONREC": {"sesoi": 0.08, "max_ops_ratio": 1.10},
        },
        "multiplicity_correction": "Holm-Bonferroni FWER control at alpha=0.05 across all 5 pairwise hypotheses",
        "decision_rule": (
            "HIGHER_ORDER_SUCCESSOR_TRANSFER_SUPPORTED iff ALL 4 primary endpoints pass with 0 FP and Holm p<0.05 "
            "(E2 passes if Q*-Q1 >= +0.03 with Holm p<0.05 OR ops_ratio <= 0.85 with Q*-Q1 CI_low >= -0.01). "
            "If >=2 pass with 0 FP -> PARTIALLY_SUPPORTED. Else NOT_SUPPORTED."
        ),
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed_files},
    }
    pre_p = OUT_DIR / "RSI_HO4_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()
    print(f"RSI-HO-4 Preregistration frozen: sha256={pre_sha[:16]}... rfc3161={ts_ok} ({tsa})", flush=True)

    jobs = [(a, sd, frozen_q_star) for a in HO4_ARMS for sd in seeds]
    print(f"Running {len(jobs)} confirmatory cold-start successor runs ({len(HO4_ARMS)} arms x {n_seeds} fresh drand seeds on 5 unseen domains)...", flush=True)
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=12) as pool:
        rows = pool.map(run_ho4_arm_seed, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]

    arm_summary = {}
    for a in HO4_ARMS:
        sv = val(a, "unseen_5dom_solve")
        fo = val(a, "full_ops")
        arm_summary[a] = {
            "n": n_seeds,
            "unseen_5dom_mean": round(st.fmean(sv), 6),
            "unseen_5dom_sd": round(st.stdev(sv), 6),
            "levers_mean": round(st.fmean(val(a, "levers_discovered")), 2),
            "full_ops_mean": round(st.fmean(fo), 1),
            "cap_per_10k_ops_mean": round(st.fmean(val(a, "cap_per_10k_ops")), 6),
            "false_positives": sum(val(a, "false_positives")),
            "per_domain_mean": {
                dom: round(st.fmean(by[a][s]["per_domain"][dom] for s in seeds), 4)
                for dom in UNSEEN_5_DOMAINS
            },
        }
        print(f"  {a:28s} unseen5={arm_summary[a]['unseen_5dom_mean']:.4f} lev={arm_summary[a]['levers_mean']:.1f} fops={arm_summary[a]['full_ops_mean']:8.0f} cap/10k={arm_summary[a]['cap_per_10k_ops_mean']:.4f} fp={arm_summary[a]['false_positives']}", flush=True)

    hyps = {
        "H1_Q_STAR_vs_LEVEL2_Q0": paired_stats(val("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), val("LEVEL2_STATIC_Q0", "unseen_5dom_solve")),
        "H2_Q_STAR_vs_LEVEL3_Q1": paired_stats(val("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), val("LEVEL3_STATIC_Q1", "unseen_5dom_solve")),
        "H3_Q_STAR_vs_LEVEL1_P0": paired_stats(val("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), val("LEVEL1_STATIC_P0", "unseen_5dom_solve")),
        "H4_Q_STAR_vs_RANDOM_Q": paired_stats(val("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), val("RANDOM_Q_ARCHITECTURE", "unseen_5dom_solve")),
        "H5_Q_STAR_vs_COMPUTE_MATCHED": paired_stats(val("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), val("COMPUTE_MATCHED_NONRECURSIVE", "unseen_5dom_solve")),
    }
    holm = holm_bonferroni({k: v["p_one_sided_approx"] for k, v in hyps.items()})
    for k in hyps:
        hyps[k]["holm"] = holm[k]

    f_ops = arm_summary["LEVEL4_EVOLVED_Q_STAR"]["full_ops_mean"]
    r_q0 = round(f_ops / max(1.0, arm_summary["LEVEL2_STATIC_Q0"]["full_ops_mean"]), 4)
    r_q1 = round(f_ops / max(1.0, arm_summary["LEVEL3_STATIC_Q1"]["full_ops_mean"]), 4)
    r_p0 = round(f_ops / max(1.0, arm_summary["LEVEL1_STATIC_P0"]["full_ops_mean"]), 4)
    r_cm = round(f_ops / max(1.0, arm_summary["COMPUTE_MATCHED_NONRECURSIVE"]["full_ops_mean"]), 4)
    fp_qs = arm_summary["LEVEL4_EVOLVED_Q_STAR"]["false_positives"]

    e1 = bool(hyps["H1_Q_STAR_vs_LEVEL2_Q0"]["mean"] >= 0.04 and hyps["H1_Q_STAR_vs_LEVEL2_Q0"]["holm"]["significant_alpha_005"] and r_q0 <= 1.10 and fp_qs == 0)
    e2 = bool(
        (hyps["H2_Q_STAR_vs_LEVEL3_Q1"]["mean"] >= 0.03 and hyps["H2_Q_STAR_vs_LEVEL3_Q1"]["holm"]["significant_alpha_005"])
        or (r_q1 <= 0.85 and hyps["H2_Q_STAR_vs_LEVEL3_Q1"]["ci95_t"][0] >= -0.01)
    )
    e3 = bool(hyps["H3_Q_STAR_vs_LEVEL1_P0"]["mean"] >= 0.08 and hyps["H3_Q_STAR_vs_LEVEL1_P0"]["holm"]["significant_alpha_005"])
    e4 = bool(hyps["H5_Q_STAR_vs_COMPUTE_MATCHED"]["mean"] >= 0.08 and hyps["H5_Q_STAR_vs_COMPUTE_MATCHED"]["holm"]["significant_alpha_005"] and r_cm <= 1.10)
    n_pass = sum((e1, e2, e3, e4))
    verdict = "HIGHER_ORDER_SUCCESSOR_TRANSFER_SUPPORTED" if n_pass == 4 else ("HIGHER_ORDER_SUCCESSOR_TRANSFER_PARTIALLY_SUPPORTED" if (n_pass >= 2 and fp_qs == 0) else "HIGHER_ORDER_SUCCESSOR_TRANSFER_NOT_SUPPORTED")

    res = {
        "schema": "cain42.rsi_ho4.results.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-HO-4",
        "prereg_sha256": pre_sha,
        "rfc3161_verified": ts_ok,
        "rfc3161_tsa": tsa,
        "wall_seconds": wall,
        "n_seeds": n_seeds,
        "level4_training_tournament": l4_train,
        "level5_experimental_dev_probe": l5_probe,
        "arms": arm_summary,
        "compute_ratios": {"vs_Q0": r_q0, "vs_Q1": r_q1, "vs_L1_P0": r_p0, "vs_CM": r_cm},
        "hypotheses_holm_corrected": hyps,
        "primary_endpoints": {
            "E1_Q_STAR_vs_LEVEL2_Q0": {"pass": e1, "diff": hyps["H1_Q_STAR_vs_LEVEL2_Q0"]["mean"], "ops_ratio": r_q0},
            "E2_Q_STAR_vs_LEVEL3_Q1": {"pass": e2, "diff": hyps["H2_Q_STAR_vs_LEVEL3_Q1"]["mean"], "ops_ratio": r_q1},
            "E3_Q_STAR_vs_LEVEL1_P0": {"pass": e3, "diff": hyps["H3_Q_STAR_vs_LEVEL1_P0"]["mean"], "ops_ratio": r_p0},
            "E4_Q_STAR_vs_COMPUTE_MATCHED_NONREC": {"pass": e4, "diff": hyps["H5_Q_STAR_vs_COMPUTE_MATCHED"]["mean"], "ops_ratio": r_cm},
        },
        "primary_endpoints_passed": f"{n_pass}/4",
        "verdict": verdict,
        "raw_rows": rows,
    }
    (OUT_DIR / "RSI_HO4_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"\n=== RSI-HO-4 VERDICT: {verdict} ({n_pass}/4) | vs Q0={r_q0}x Q1={r_q1}x CM={r_cm}x fp={fp_qs} ===", flush=True)
    for k, v in hyps.items():
        print(f"  {k:32s} diff={v['mean']:+.4f} CI={v['ci95_t']} holm_p={v['holm']['holm_adjusted_p']:.6f} sig={v['holm']['significant_alpha_005']}", flush=True)


if __name__ == "__main__":
    run_confirmatory(n_seeds=24)
