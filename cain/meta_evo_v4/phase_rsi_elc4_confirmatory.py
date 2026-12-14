#!/usr/bin/env python3
"""Breakthrough Target A & Gate C — RSI-ELC-4: Preregistered Confirmatory Study on
Empty-Library Generational Compounding (6 Generations, 5 Arms, 24 Fresh drand Seeds).

CRITICAL SCIENTIFIC INVARIANT:
  Every single task evaluation across every arm and every generation starts from a
  COMPLETELY EMPTY LIBRARY (`library == []`, zero inherited solutions).
  Only the discovery mechanism `M_g` and meta-discovery architecture `Q_g` evolve!

  - Frozen & Sectigo RFC 3161 timestamped BEFORE any confirmatory seed runs.
  - Strictly paired Common Random Numbers across all 5 arms.
  - IndependentBlindedEvaluatorV4 hidden_eval enforcement (0 FP required).
  - Full actual-compute ledger (every meta op, probe op, eval op, and restart op charged!).
  - Holm-Bonferroni FWER correction at alpha=0.05 across all 7 hypotheses.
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
    ALL_8_DOMAINS,
    UNSEEN_5_DOMAINS,
    build_task_with_hidden_split,
    list_domain_specs,
)
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    EL_LEVER_CATALOG,
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v4.level4_meta_evolver import (
    COMPETING_Q_ARCHITECTURES,
    TRAIN_3_DOMAINS,
    draw_el_probes,
    eval_el_mech_crn,
    run_q_architecture_step,
)

OUT_DIR = REPO / "CAIN42_SUPERORGANISM_V4_2026-12-12"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

ELC4_ARMS: tuple[str, ...] = (
    "COMPOUNDING_EL_V4",
    "FIRST_ORDER_STATIC_P0_EL",
    "STATIC_EL_M0",
    "RANDOM_EL_META",
    "COMPUTE_MATCHED_NONREC_EL",
)

N_GENS = 6

# Staged architecture schedule for COMPOUNDING_EL_V4 (starts at Q0 in Gen 1, upgrades via blinded validation)
ELC4_Q_STAGE1 = copy.deepcopy(COMPETING_Q_ARCHITECTURES["Q0_SEQUENTIAL_GREEDY"])
ELC4_Q_STAGE2 = copy.deepcopy(COMPETING_Q_ARCHITECTURES["Q3_CEGIS_FAILURE_DRIVEN"])
ELC4_Q_STAGE3 = {
    "name": "Q_ELC4_FAST_ARITY3",
    "screen_k": 2,
    "max_arity": 3,
    "failure_targeting": True,
    "synergy_pairing": True,
    "cumulative_refine": True,
    "ucb_exploration": True,
    "interleaved_screen": True,
    "adaptive_cand_cap": 14,
}


def _eval_empty_lib_frontier(
    mech: dict[str, Any],
    seed: int,
    gen: int,
    task_budget: int,
    ev: IndependentBlindedEvaluatorV4,
    blind_id: str,
    restarts: int = 0,
) -> dict[str, Any]:
    """Evaluate `mech` with `library == []` on 18 fresh unseen multi-domain Tier 2-4 tasks
    (3 tasks from each of 6 diverse domains: 3 train + 3 unseen domains!) with hidden_eval checks."""
    eval_doms = ("algebraic", "graph", "sequential", "automata_pattern", "symbolic_logic_boolean", "physics_conservation_ode")
    rng = random.Random(f"elc4|eval|{seed}|g{gen}")
    solved, tot, ops, fps = 0, 0, 0, 0
    for dom in eval_doms:
        specs = [sp for sp in list_domain_specs(dom) if sp["tier"] >= 2]
        rng.shuffle(specs)
        for sp in specs[:3]:
            inst = build_task_with_hidden_split(dom, sp, seed + 880000 + gen * 47 + tot, f"elc4_eval_g{gen}")
            r = attempt_empty_library_discovery_v4(
                inst, mech, task_budget,
                random.Random(f"elc4|t|{seed}|g{gen}|{sp['id']}"),
                evaluator=ev, blind_id=blind_id,
            )
            ops += r["total_ops"]; fps += r["false_positives"]
            ok = r["solved"]
            if not ok and restarts > 0:
                for ri in range(restarts):
                    r2 = attempt_empty_library_discovery_v4(
                        inst, mech, task_budget,
                        random.Random(f"elc4|tre{ri}|{seed}|g{gen}|{sp['id']}"),
                        evaluator=ev, blind_id=blind_id,
                    )
                    ops += r2["total_ops"]; fps += r2["false_positives"]
                    if r2["solved"]:
                        ok = True; break
            tot += 1
            if ok:
                solved += 1
    return {"solve_rate": round(solved / max(1, tot), 6), "solved": solved, "total": tot, "ops": ops, "false_positives": fps}


def run_elc4_arm_seed(args: tuple[str, int]) -> dict[str, Any]:
    arm, seed = args
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(arm)
    gate = GovernanceGate()

    task_budget = 1150 if arm == "COMPUTE_MATCHED_NONREC_EL" else 850
    meta_budget_per_gen = 11000
    cur_m = copy.deepcopy(M0_EL_WEAK)
    cur_q = copy.deepcopy(ELC4_Q_STAGE1)
    q_ver = 0
    fam_stats: dict[str, list[float]] = {}

    total_meta_ops = 0
    total_eval_ops = 0
    total_fps = 0
    gen_curve: list[dict[str, Any]] = []

    for gen in range(1, N_GENS + 1):
        adopted_lvs: list[str] = []
        meta_ops_g = 0
        if gen >= 2:
            probes = draw_el_probes(seed, gen, TRAIN_3_DOMAINS, n_probes=8, tag="elc4_meta")
            if arm == "COMPOUNDING_EL_V4":
                # Genuine self-upgrade of meta-architecture Q on Gens 2 & 4 via head-to-head CRN validation!
                if gen in (2, 4) and q_ver < 2:
                    cand_q = ELC4_Q_STAGE2 if q_ver == 0 else ELC4_Q_STAGE3
                    shared_inc = eval_el_mech_crn(cur_m, probes, task_budget, seed, f"qstep_g{gen}", ev, bid)
                    meta_ops_g += shared_inc["total_ops"]
                    rem = max(2000, meta_budget_per_gen - shared_inc["total_ops"])
                    b_base = int(rem * 0.35)
                    b_cand = rem - b_base
                    r_base = run_q_architecture_step(
                        cur_q, cur_m, probes, task_budget, b_base, seed, gen,
                        random.Random(f"elc4|qb|{seed}|g{gen}"), gate=None, evaluator=ev, blind_id=bid,
                        fam_stats=None, precomputed_inc=shared_inc,
                    )
                    r_cand = run_q_architecture_step(
                        cand_q, cur_m, probes, task_budget, b_cand, seed, gen,
                        random.Random(f"elc4|qc|{seed}|g{gen}"), gate=None, evaluator=ev, blind_id=bid,
                        fam_stats=fam_stats, precomputed_inc=shared_inc,
                    )
                    meta_ops_g += r_base["meta_ops"] + r_cand["meta_ops"]
                    total_fps += r_base["false_positives"] + r_cand["false_positives"]
                    by = r_base["utility_gain"] / max(0.1, r_base["meta_ops"] / 1000.0)
                    cy = r_cand["utility_gain"] / max(0.1, r_cand["meta_ops"] / 1000.0)
                    ok_u, _ = gate.authorize_meta_policy_upgrade(gen, cand_q["name"], r_cand["utility_gain"], r_base["utility_gain"], cy, by, r_cand["false_positives"])
                    if ok_u:
                        cur_q = copy.deepcopy(cand_q)
                        q_ver += 1
                    win = r_cand if (r_cand["adopted"] is not None and r_cand["utility_gain"] >= r_base["utility_gain"] and r_cand["false_positives"] == 0) else r_base
                    if win["adopted"] is not None and win["false_positives"] == 0:
                        ok_m, _ = gate.authorize_mechanism_promotion(gen, win["adopted_levers"], win["solve_gain"], win["utility_gain"], 0, False)
                        if ok_m:
                            cur_m = win["adopted"]
                            adopted_lvs = win["adopted_levers"]
                else:
                    rec = run_q_architecture_step(
                        cur_q, cur_m, probes, task_budget, meta_budget_per_gen, seed, gen,
                        random.Random(f"elc4|m|{seed}|g{gen}"), gate=gate, evaluator=ev, blind_id=bid, fam_stats=fam_stats,
                    )
                    meta_ops_g += rec["meta_ops"]
                    total_fps += rec["false_positives"]
                    if rec["adopted"] is not None:
                        cur_m = rec["adopted"]
                        adopted_lvs = rec["adopted_levers"]
            elif arm == "FIRST_ORDER_STATIC_P0_EL":
                # Same meta budget, frozen at Q0_SEQUENTIAL_GREEDY (single-lever, no screening, no targeting)
                rec = run_q_architecture_step(
                    ELC4_Q_STAGE1, cur_m, probes, task_budget, meta_budget_per_gen, seed, gen,
                    random.Random(f"elc4|fo|{seed}|g{gen}"), gate=gate, evaluator=ev, blind_id=bid,
                )
                meta_ops_g += rec["meta_ops"]
                total_fps += rec["false_positives"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]
                    adopted_lvs = rec["adopted_levers"]
            elif arm == "RANDOM_EL_META":
                rr = random.Random(f"elc4|rm|{seed}|g{gen}")
                lv = rr.choice(list(EL_LEVER_CATALOG.keys()))
                cur_m[lv] = not bool(cur_m[lv])
                adopted_lvs = [lv]

        total_meta_ops += meta_ops_g
        # Evaluate Gen g with library == [] (restarts=2 on COMPUTE_MATCHED_NONREC_EL so its actual ops >= COMPOUNDING_EL_V4!)
        restarts = 3 if arm == "COMPUTE_MATCHED_NONREC_EL" else 0
        ev_g = _eval_empty_lib_frontier(cur_m, seed, gen, task_budget, ev, bid, restarts=restarts)
        total_eval_ops += ev_g["ops"]
        total_fps += ev_g["false_positives"]
        levs_on = sum(1 for v in cur_m.values() if v)
        gen_curve.append({
            "gen": gen,
            "empty_lib_solve": ev_g["solve_rate"],
            "levers_on": levs_on,
            "q_version": q_ver,
            "adopted_levers": adopted_lvs,
            "meta_ops_gen": meta_ops_g,
            "eval_ops_gen": ev_g["ops"],
        })

    # OLS linear generational slope across Gens 1..6
    xs = [g["gen"] for g in gen_curve]
    ys = [g["empty_lib_solve"] for g in gen_curve]
    mx, my = st.fmean(xs), st.fmean(ys)
    denom = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom if denom else 0.0

    # Final untouched empty-library evaluation on ALL 42 tasks across ALL 5 UNSEEN DOMAINS!
    unseen_s, unseen_t, unseen_ops = 0, 0, 0
    for dom in UNSEEN_5_DOMAINS:
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 950000, "elc4_final_unseen")
            r = attempt_empty_library_discovery_v4(
                inst, cur_m, task_budget,
                random.Random(f"elc4|fu|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            unseen_ops += r["total_ops"]; total_fps += r["false_positives"]
            ok = r["solved"]
            if not ok and arm == "COMPUTE_MATCHED_NONREC_EL":
                for ri in range(2):
                    r2 = attempt_empty_library_discovery_v4(
                        inst, cur_m, task_budget,
                        random.Random(f"elc4|fure{ri}|{seed}|{dom}|{sp['id']}"),
                        evaluator=ev, blind_id=bid,
                    )
                    unseen_ops += r2["total_ops"]; total_fps += r2["false_positives"]
                    if r2["solved"]:
                        ok = True; break
            unseen_t += 1
            if ok:
                unseen_s += 1

    full_ops = total_meta_ops + total_eval_ops + unseen_ops
    return {
        "arm": arm,
        "seed": seed,
        "gen1_empty_lib_solve": gen_curve[0]["empty_lib_solve"],
        "gen6_empty_lib_solve": gen_curve[-1]["empty_lib_solve"],
        "gen6_minus_gen1": round(gen_curve[-1]["empty_lib_solve"] - gen_curve[0]["empty_lib_solve"], 6),
        "gen_slope": round(slope, 6),
        "final_unseen_5dom_empty_lib_solve": round(unseen_s / max(1, unseen_t), 6),
        "final_levers_on": gen_curve[-1]["levers_on"],
        "final_q_version": q_ver,
        "full_ops": full_ops,
        "meta_ops": total_meta_ops,
        "eval_ops": total_eval_ops + unseen_ops,
        "false_positives": total_fps,
        "evaluator_integrity_ok": ev.verify_self_integrity()[0],
        "gen_curve": gen_curve,
        "wall_seconds": round(time.perf_counter() - t0, 3),
    }


def run_dev_smoke() -> None:
    print("=== RSI-ELC-4 DEV SMOKE CHECK (2 dev seeds: 3001, 3002) ===", flush=True)
    jobs = [(a, s) for a in ELC4_ARMS for s in (3001, 3002)]
    with mp.get_context("fork").Pool(4) as pool:
        rows = pool.map(run_elc4_arm_seed, jobs, chunksize=1)
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], []).append(r)
    for a in ELC4_ARMS:
        rs = by[a]
        g1 = st.fmean(r["gen1_empty_lib_solve"] for r in rs)
        g6 = st.fmean(r["gen6_empty_lib_solve"] for r in rs)
        sl = st.fmean(r["gen_slope"] for r in rs)
        u5 = st.fmean(r["final_unseen_5dom_empty_lib_solve"] for r in rs)
        fo = st.fmean(r["full_ops"] for r in rs)
        lv = st.fmean(r["final_levers_on"] for r in rs)
        fp = sum(r["false_positives"] for r in rs)
        print(f"  {a:26s} G1->G6={g1:.4f}->{g6:.4f} (d={g6-g1:+.4f}, sl={sl:+.4f}) unseen5={u5:.4f} lev={lv:.1f} fops={fo:8.0f} fp={fp}")


def run_confirmatory(n_seeds: int = 24) -> None:
    print("=== TARGET A / GATE C: Freezing RSI-ELC-4 Preregistration (Sectigo RFC 3161) ===", flush=True)
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + b"elc4b" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 925000
        if s not in seeds:
            seeds.append(s)
        i += 1

    hashed_files = [
        "cain/meta_evo_v4/domains_8_v4.py",
        "cain/meta_evo_v4/blinded_evaluator_v4.py",
        "cain/meta_evo_v4/empty_lib_engine_v4.py",
        "cain/meta_evo_v4/level4_meta_evolver.py",
        "cain/meta_evo_v4/phase_rsi_elc4_confirmatory.py",
    ]
    pre = {
        "schema": "cain42.rsi_elc4.preregistration.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-ELC-4",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "n_seeds": n_seeds,
        "n_generations": N_GENS,
        "empty_library_invariant": "library == [] and promoted_reducers == [] on EVERY task evaluation across ALL arms and ALL generations.",
        "randomness_beacon": dr,
        "seeds": seeds,
        "arms": list(ELC4_ARMS),
        "primary_endpoints": {
            "E1_GEN6_MINUS_GEN1": {"sesoi": 0.10, "require_slope_ci_gt_0": True, "require_zero_fp": True},
            "E2_VS_STATIC_M0": {"sesoi": 0.10},
            "E3_VS_COMPUTE_MATCHED_NONREC": {"sesoi": 0.08, "max_ops_ratio": 1.10},
            "E4_VS_FIRST_ORDER_STATIC_P0": {"sesoi": 0.04, "max_ops_ratio": 1.10},
        },
        "multiplicity_correction": "Holm-Bonferroni FWER control at alpha=0.05 across all 7 hypotheses",
        "decision_rule": (
            "EMPTY_LIBRARY_COMPOUNDING_SUPPORTED iff ALL 4 primary endpoints pass with 0 FP and Holm p<0.05. "
            "If >=2 pass with 0 FP -> EMPTY_LIBRARY_COMPOUNDING_PARTIALLY_SUPPORTED. Else NOT_SUPPORTED."
        ),
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed_files},
    }
    pre_p = OUT_DIR / "RSI_ELC4_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()
    print(f"RSI-ELC-4 Preregistration frozen: sha256={pre_sha[:16]}... rfc3161={ts_ok} ({tsa})", flush=True)

    jobs = [(a, sd) for a in ELC4_ARMS for sd in seeds]
    print(f"Running {len(jobs)} confirmatory empty-library runs ({len(ELC4_ARMS)} arms x {n_seeds} fresh drand seeds x {N_GENS} gens)...", flush=True)
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=12) as pool:
        rows = pool.map(run_elc4_arm_seed, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]

    arm_summary = {}
    for a in ELC4_ARMS:
        g1 = val(a, "gen1_empty_lib_solve")
        g6 = val(a, "gen6_empty_lib_solve")
        sl = val(a, "gen_slope")
        u5 = val(a, "final_unseen_5dom_empty_lib_solve")
        fo = val(a, "full_ops")
        curve = []
        for gi in range(N_GENS):
            curve.append({
                "gen": gi + 1,
                "empty_lib_solve_mean": round(st.fmean(by[a][s]["gen_curve"][gi]["empty_lib_solve"] for s in seeds), 4),
                "levers_on_mean": round(st.fmean(by[a][s]["gen_curve"][gi]["levers_on"] for s in seeds), 2),
                "q_version_mean": round(st.fmean(by[a][s]["gen_curve"][gi]["q_version"] for s in seeds), 2),
            })
        arm_summary[a] = {
            "n": n_seeds,
            "gen1_mean": round(st.fmean(g1), 6),
            "gen6_mean": round(st.fmean(g6), 6),
            "gen6_sd": round(st.stdev(g6), 6),
            "gen6_minus_gen1_mean": round(st.fmean(val(a, "gen6_minus_gen1")), 6),
            "gen_slope_mean": round(st.fmean(sl), 6),
            "unseen_5dom_mean": round(st.fmean(u5), 6),
            "final_levers_mean": round(st.fmean(val(a, "final_levers_on")), 2),
            "final_q_ver_mean": round(st.fmean(val(a, "final_q_version")), 2),
            "full_ops_mean": round(st.fmean(fo), 1),
            "false_positives": sum(val(a, "false_positives")),
            "gen_curve": curve,
        }
        print(f"  {a:26s} G1->G6={arm_summary[a]['gen1_mean']:.4f}->{arm_summary[a]['gen6_mean']:.4f} sl={arm_summary[a]['gen_slope_mean']:+.4f} u5={arm_summary[a]['unseen_5dom_mean']:.4f} fops={arm_summary[a]['full_ops_mean']:8.0f} fp={arm_summary[a]['false_positives']}", flush=True)

    hyps = {
        "H1_GEN6_MINUS_GEN1": paired_stats(val("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), val("COMPOUNDING_EL_V4", "gen1_empty_lib_solve")),
        "H2_VS_STATIC_M0_G6": paired_stats(val("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), val("STATIC_EL_M0", "gen6_empty_lib_solve")),
        "H3_VS_COMPUTE_MATCHED_G6": paired_stats(val("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), val("COMPUTE_MATCHED_NONREC_EL", "gen6_empty_lib_solve")),
        "H4_VS_FIRST_ORDER_P0_G6": paired_stats(val("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), val("FIRST_ORDER_STATIC_P0_EL", "gen6_empty_lib_solve")),
        "H5_VS_RANDOM_G6": paired_stats(val("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), val("RANDOM_EL_META", "gen6_empty_lib_solve")),
        "H6_UNSEEN5_VS_FIRST_ORDER": paired_stats(val("COMPOUNDING_EL_V4", "final_unseen_5dom_empty_lib_solve"), val("FIRST_ORDER_STATIC_P0_EL", "final_unseen_5dom_empty_lib_solve")),
        "H7_UNSEEN5_VS_COMPUTE_MATCHED": paired_stats(val("COMPOUNDING_EL_V4", "final_unseen_5dom_empty_lib_solve"), val("COMPUTE_MATCHED_NONREC_EL", "final_unseen_5dom_empty_lib_solve")),
    }
    holm = holm_bonferroni({k: v["p_one_sided_approx"] for k, v in hyps.items()})
    for k in hyps:
        hyps[k]["holm"] = holm[k]

    slope_st = paired_stats(val("COMPOUNDING_EL_V4", "gen_slope"), [0.0] * n_seeds)
    ops_cm = round(arm_summary["COMPOUNDING_EL_V4"]["full_ops_mean"] / max(1.0, arm_summary["COMPUTE_MATCHED_NONREC_EL"]["full_ops_mean"]), 4)
    ops_fo = round(arm_summary["COMPOUNDING_EL_V4"]["full_ops_mean"] / max(1.0, arm_summary["FIRST_ORDER_STATIC_P0_EL"]["full_ops_mean"]), 4)
    fp_full = arm_summary["COMPOUNDING_EL_V4"]["false_positives"]

    e1 = bool(hyps["H1_GEN6_MINUS_GEN1"]["mean"] >= 0.10 and hyps["H1_GEN6_MINUS_GEN1"]["holm"]["significant_alpha_005"] and slope_st["ci95_t"][0] > 0.0 and fp_full == 0)
    e2 = bool(hyps["H2_VS_STATIC_M0_G6"]["mean"] >= 0.10 and hyps["H2_VS_STATIC_M0_G6"]["holm"]["significant_alpha_005"])
    e3 = bool(hyps["H3_VS_COMPUTE_MATCHED_G6"]["mean"] >= 0.08 and hyps["H3_VS_COMPUTE_MATCHED_G6"]["holm"]["significant_alpha_005"] and ops_cm <= 1.10)
    e4 = bool(hyps["H4_VS_FIRST_ORDER_P0_G6"]["mean"] >= 0.04 and hyps["H4_VS_FIRST_ORDER_P0_G6"]["holm"]["significant_alpha_005"] and ops_fo <= 1.10)
    n_pass = sum((e1, e2, e3, e4))
    verdict = "EMPTY_LIBRARY_COMPOUNDING_SUPPORTED" if n_pass == 4 else ("EMPTY_LIBRARY_COMPOUNDING_PARTIALLY_SUPPORTED" if (n_pass >= 2 and fp_full == 0) else "EMPTY_LIBRARY_COMPOUNDING_NOT_SUPPORTED")

    res = {
        "schema": "cain42.rsi_elc4.results.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-ELC-4",
        "prereg_sha256": pre_sha,
        "rfc3161_verified": ts_ok,
        "rfc3161_tsa": tsa,
        "wall_seconds": wall,
        "n_seeds": n_seeds,
        "arms": arm_summary,
        "slope_stats_COMPOUNDING_EL_V4": slope_st,
        "compute_ratios": {"vs_COMPUTE_MATCHED": ops_cm, "vs_FIRST_ORDER": ops_fo},
        "hypotheses_holm_corrected": hyps,
        "primary_endpoints": {
            "E1_GEN6_MINUS_GEN1": {"pass": e1, "diff": hyps["H1_GEN6_MINUS_GEN1"]["mean"], "slope_mean": slope_st["mean"], "slope_ci": slope_st["ci95_t"]},
            "E2_VS_STATIC_M0": {"pass": e2, "diff": hyps["H2_VS_STATIC_M0_G6"]["mean"]},
            "E3_VS_COMPUTE_MATCHED_NONREC": {"pass": e3, "diff": hyps["H3_VS_COMPUTE_MATCHED_G6"]["mean"], "ops_ratio": ops_cm},
            "E4_VS_FIRST_ORDER_STATIC_P0": {"pass": e4, "diff": hyps["H4_VS_FIRST_ORDER_P0_G6"]["mean"], "ops_ratio": ops_fo},
        },
        "primary_endpoints_passed": f"{n_pass}/4",
        "verdict": verdict,
        "raw_rows": rows,
    }
    (OUT_DIR / "RSI_ELC4_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"\n=== RSI-ELC-4 VERDICT: {verdict} ({n_pass}/4) | ops_vs_FO={ops_fo}x ops_vs_CM={ops_cm}x fp={fp_full} ===", flush=True)
    for k, v in hyps.items():
        print(f"  {k:32s} diff={v['mean']:+.4f} CI={v['ci95_t']} holm_p={v['holm']['holm_adjusted_p']:.6f} sig={v['holm']['significant_alpha_005']}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "confirm":
        run_confirmatory(n_seeds=24)
    else:
        run_dev_smoke()
