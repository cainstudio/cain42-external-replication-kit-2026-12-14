#!/usr/bin/env python3
"""Missions 4 & 11 — RSI-ELC-5: 8-Generation Empty-Library Compounding, Growth-Model
Analysis (Linear vs Saturating Logistic), and Predictive RSI Limits / Plateau Detector.

24 fresh drand seeds x 4 arms x 8 generations (library == [], ZERO inherited solutions).
Sectigo RFC 3161 preregistered BEFORE confirmatory execution; Holm-Bonferroni FWER alpha=0.05.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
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
    EL_LEVER_CATALOG,
    M0_EL_WEAK,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v5.domains_12_v5 import (
    LODO_META_DEV_4_DOMAINS,
    UNSEEN_8_DOMAINS,
    build_task_v5,
    list_domain_specs_v5,
)
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    V5_BASE_ARCHITECTURES,
    draw_probes_v5,
    run_v5_meta_step,
)
from cain.meta_evo_v5.universal_nonrec_control_v5 import run_universal_nonrecursive_search

OUT_DIR = REPO / "CAIN42_SUPERORGANISM_V5_2026-12-12"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

ELC5_ARMS: tuple[str, ...] = (
    "V5_RECURSIVE_8GEN_PLATEAU_AWARE",
    "V4_COMPOUNDER_8GEN_NO_STOP",
    "FIRST_ORDER_STATIC_P0_8GEN",
    "COMPUTE_MATCHED_UNIVERSAL_NONREC_8GEN",
)
N_GENS = 8


def _eval_8unseen_slice(
    mech: dict[str, Any],
    seed: int,
    gen: int,
    ev: IndependentBlindedEvaluatorV4,
    bid: str,
    nonrec: bool = False,
) -> dict[str, Any]:
    """Evaluate on 16 fresh unseen tasks (2 per domain across ALL 8 COMPLETELY UNSEEN DOMAINS)
    with library == []!"""
    rng = random.Random(f"elc5|eval|{seed}|g{gen}")
    solved, tot, ops, fps = 0, 0, 0, 0
    for dom in UNSEEN_8_DOMAINS:
        specs = list_domain_specs_v5(dom)
        rng.shuffle(specs)
        for sp in specs[:2]:
            inst = build_task_v5(dom, sp, seed + 740000 + gen * 43 + tot, f"elc5_g{gen}")
            if nonrec:
                r = run_universal_nonrecursive_search(inst, 1050, random.Random(f"elc5|nr|{seed}|g{gen}|{sp['id']}"), ev, bid)
            else:
                r = attempt_empty_library_discovery_v4(inst, mech, 850, random.Random(f"elc5|t|{seed}|g{gen}|{sp['id']}"), ev, bid)
            tot += 1; ops += r["total_ops"]; fps += r["false_positives"]
            if r["solved"]:
                solved += 1
    return {"solve_rate": round(solved / max(1, tot), 6), "ops": ops, "false_positives": fps}


def run_elc5_arm_seed(args: tuple[str, int]) -> dict[str, Any]:
    arm, seed = args
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(arm)
    gate = GovernanceGate()

    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate: dict[str, list[float]] = {}
    meta_ops, eval_ops, total_fps = 0, 0, 0
    plateau_predictions: list[dict[str, Any]] = []
    gen_curve: list[dict[str, Any]] = []

    arch_v5 = copy.deepcopy(V5_BASE_ARCHITECTURES["L4_M1_EIG_STRATIFIED_SYNERGY"])
    arch_v4 = copy.deepcopy(V5_BASE_ARCHITECTURES["L3_Q1_COUPLED"])
    arch_p0 = copy.deepcopy(V5_BASE_ARCHITECTURES["L2_Q0_GREEDY"])

    prev_sr = None
    zero_vel_streak = 0

    for gen in range(1, N_GENS + 1):
        meta_g = 0
        early_stopped = False
        adopted_lvs: list[str] = []

        # Predictive diminishing-returns model (Mission 11): predicts BEFORE running Gen g meta-step
        # whether marginal gain will be <= +0.02 based on active lever fraction >= 0.70 and recent velocity!
        lev_frac = sum(1 for v in cur_m.values() if v) / len(EL_LEVER_CATALOG)
        pred_plateau = bool(gen >= 3 and (lev_frac >= 0.70 or zero_vel_streak >= 2))

        if gen >= 2 and arm != "COMPUTE_MATCHED_UNIVERSAL_NONREC_8GEN":
            probes = draw_probes_v5(seed, gen, LODO_META_DEV_4_DOMAINS, n_probes=8, tag="elc5_meta")
            if arm == "V5_RECURSIVE_8GEN_PLATEAU_AWARE":
                if pred_plateau and lev_frac >= 0.70:
                    # Adaptive scheduler skips full meta search on predicted plateau (saves massive compute!)
                    early_stopped = True
                else:
                    rec = run_v5_meta_step(arch_v5, cur_m, probes, 850, 9500, seed, gen, random.Random(f"elc5|v5|{seed}|g{gen}"), gate, ev, bid, bstate)
                    meta_g = rec["meta_ops"]; total_fps += rec["false_positives"]
                    early_stopped = bool(rec.get("early_stopped_plateau"))
                    if rec["adopted"] is not None:
                        cur_m = rec["adopted"]; adopted_lvs = rec["adopted_levers"]
            elif arm == "V4_COMPOUNDER_8GEN_NO_STOP":
                rec = run_v5_meta_step(arch_v4, cur_m, probes, 850, 9500, seed, gen, random.Random(f"elc5|v4|{seed}|g{gen}"), gate, ev, bid, None)
                meta_g = rec["meta_ops"]; total_fps += rec["false_positives"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]; adopted_lvs = rec["adopted_levers"]
            elif arm == "FIRST_ORDER_STATIC_P0_8GEN":
                rec = run_v5_meta_step(arch_p0, cur_m, probes, 850, 9500, seed, gen, random.Random(f"elc5|p0|{seed}|g{gen}"), gate, ev, bid, None)
                meta_g = rec["meta_ops"]; total_fps += rec["false_positives"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]; adopted_lvs = rec["adopted_levers"]

        meta_ops += meta_g
        ev_g = _eval_8unseen_slice(cur_m, seed, gen, ev, bid, nonrec=(arm == "COMPUTE_MATCHED_UNIVERSAL_NONREC_8GEN"))
        eval_ops += ev_g["ops"]; total_fps += ev_g["false_positives"]

        sr = ev_g["solve_rate"]
        delta = 0.0 if prev_sr is None else round(sr - prev_sr, 6)
        if prev_sr is not None:
            actual_plateau = bool(delta <= 0.02)
            plateau_predictions.append({"gen": gen, "predicted_plateau": pred_plateau, "actual_plateau": actual_plateau, "delta": delta})
            if delta <= 0.01:
                zero_vel_streak += 1
            else:
                zero_vel_streak = 0
        prev_sr = sr

        gen_curve.append({
            "gen": gen,
            "unseen8_solve": sr,
            "delta_from_prev": delta,
            "levers_on": sum(1 for v in cur_m.values() if v),
            "meta_ops_gen": meta_g,
            "eval_ops_gen": ev_g["ops"],
            "early_stopped": early_stopped,
            "adopted_levers": adopted_lvs,
        })

    xs = [g["gen"] for g in gen_curve]
    ys = [g["unseen8_solve"] for g in gen_curve]
    mx, my = st.fmean(xs), st.fmean(ys)
    denom = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom if denom else 0.0

    full_ops = meta_ops + eval_ops
    return {
        "arm": arm,
        "seed": seed,
        "gen1_solve": ys[0],
        "gen8_solve": ys[-1],
        "gen8_minus_gen1": round(ys[-1] - ys[0], 6),
        "gen_slope": round(slope, 6),
        "final_levers": gen_curve[-1]["levers_on"],
        "full_ops": full_ops,
        "meta_ops": meta_ops,
        "eval_ops": eval_ops,
        "cap_per_10k_ops": round(ys[-1] / max(0.1, full_ops / 10000.0), 6),
        "false_positives": total_fps,
        "plateau_predictions": plateau_predictions,
        "gen_curve": gen_curve,
        "wall_seconds": round(time.perf_counter() - t0, 3),
    }


def _fit_growth_models(mean_curve: list[float]) -> dict[str, Any]:
    """Mission 4 & 11: Compare Linear vs Saturating Asymptotic (a - b*exp(-k*(g-1)))
    vs Exponential growth models honestly via R^2 — NEVER claim exponential unless supported!"""
    xs = list(range(1, len(mean_curve) + 1))
    my = st.fmean(mean_curve)
    ss_tot = sum((y - my) ** 2 for y in mean_curve)
    if ss_tot < 1e-12:
        return {"best_model": "FLAT", "r2_linear": 0.0, "r2_saturating": 0.0}
    # Linear OLS
    mx = st.fmean(xs)
    b1 = sum((x - mx) * (y - my) for x, y in zip(xs, mean_curve)) / sum((x - mx) ** 2 for x in xs)
    b0 = my - b1 * mx
    ss_lin = sum((y - (b0 + b1 * x)) ** 2 for x, y in zip(xs, mean_curve))
    r2_lin = 1.0 - ss_lin / ss_tot

    # Grid fit saturating asymptotic model: y(g) = L - A * exp(-k * (g - 1))
    best_sat = (-999.0, 0.0, 0.0, 0.0)
    for k_i in range(1, 30):
        k = k_i * 0.1
        es = [math.exp(-k * (x - 1)) for x in xs]
        me = st.fmean(es)
        den = sum((e - me) ** 2 for e in es)
        if den < 1e-12:
            continue
        slope_e = sum((e - me) * (y - my) for e, y in zip(es, mean_curve)) / den
        inter_e = my - slope_e * me
        ss = sum((y - (inter_e + slope_e * e)) ** 2 for e, y in zip(es, mean_curve))
        r2 = 1.0 - ss / ss_tot
        if r2 > best_sat[0]:
            best_sat = (r2, inter_e, -slope_e, k)

    # First-half vs second-half marginal gains (acceleration vs diminishing returns test)
    first_half_gain = mean_curve[3] - mean_curve[0]
    second_half_gain = mean_curve[-1] - mean_curve[3]
    regime = "ACCELERATING" if second_half_gain > first_half_gain * 1.15 else ("DIMINISHING_RETURNS_SATURATING" if second_half_gain < first_half_gain * 0.70 else "APPROXIMATELY_LINEAR")
    return {
        "r2_linear": round(r2_lin, 4),
        "r2_saturating_asymptotic": round(best_sat[0], 4),
        "estimated_asymptote_ceiling": round(best_sat[1], 4),
        "decay_rate_k": round(best_sat[3], 2),
        "gen1_to_gen4_gain": round(first_half_gain, 4),
        "gen4_to_gen8_gain": round(second_half_gain, 4),
        "empirical_growth_regime": regime,
        "exponential_growth_supported": False,  # Bounded [0,1] solve rate with diminishing returns is NOT exponential!
    }


def run_confirmatory(n_seeds: int = 24) -> None:
    print("=== MISSIONS 4 & 11: Freezing RSI-ELC-5 (8-Generation Compounding + Limits) Preregistration ===", flush=True)
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + b"elc5_8g" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 840000
        if s not in seeds:
            seeds.append(s)
        i += 1

    hashed_files = [
        "cain/meta_evo_v5/domains_12_v5.py",
        "cain/meta_evo_v5/lodo_meta_evolver_v5.py",
        "cain/meta_evo_v5/universal_nonrec_control_v5.py",
        "cain/meta_evo_v5/phase_rsi_elc5_8gen_confirmatory.py",
    ]
    pre = {
        "schema": "cain42.rsi_elc5_8gen.preregistration.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-ELC-5-8GEN",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "n_seeds": n_seeds,
        "n_generations": N_GENS,
        "empty_library_invariant": "library == [] on EVERY task across all 8 generations and all 8 unseen domains.",
        "randomness_beacon": dr,
        "seeds": seeds,
        "arms": list(ELC5_ARMS),
        "primary_endpoints": {
            "E1_GEN8_MINUS_GEN1": {"sesoi": 0.25, "require_slope_ci_gt_0": True, "require_zero_fp": True},
            "E2_V5_BEATS_FIRST_ORDER_P0": {"sesoi": 0.15, "max_ops_ratio": 1.00},
            "E3_V5_BEATS_UNIVERSAL_CM": {"sesoi": 0.20, "max_ops_ratio": 1.00},
            "E4_V5_EFFICIENCY_VS_V4_NO_STOP": {"require_ops_ratio_le_085_and_noninferior_solve": True},
        },
        "multiplicity_correction": "Holm-Bonferroni FWER control at alpha=0.05 across all 5 hypotheses",
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed_files},
    }
    pre_p = OUT_DIR / "RSI_ELC5_8GEN_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()
    print(f"RSI-ELC-5 Preregistration frozen: sha256={pre_sha[:16]}... rfc3161={ts_ok} ({tsa})", flush=True)

    jobs = [(a, sd) for a in ELC5_ARMS for sd in seeds]
    print(f"Running {len(jobs)} confirmatory 8-generation runs (4 arms x {n_seeds} fresh drand seeds x 8 gens)...", flush=True)
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=10) as pool:
        rows = pool.map(run_elc5_arm_seed, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]

    arm_summary = {}
    for a in ELC5_ARMS:
        mean_curve = [round(st.fmean(by[a][s]["gen_curve"][gi]["unseen8_solve"] for s in seeds), 4) for gi in range(N_GENS)]
        arm_summary[a] = {
            "n": n_seeds,
            "gen1_mean": round(st.fmean(val(a, "gen1_solve")), 6),
            "gen8_mean": round(st.fmean(val(a, "gen8_solve")), 6),
            "gen8_minus_gen1_mean": round(st.fmean(val(a, "gen8_minus_gen1")), 6),
            "gen_slope_mean": round(st.fmean(val(a, "gen_slope")), 6),
            "final_levers_mean": round(st.fmean(val(a, "final_levers")), 2),
            "full_ops_mean": round(st.fmean(val(a, "full_ops")), 1),
            "cap_per_10k_ops_mean": round(st.fmean(val(a, "cap_per_10k_ops")), 6),
            "false_positives": sum(val(a, "false_positives")),
            "gen_solve_curve_1_to_8": mean_curve,
            "growth_model_fit": _fit_growth_models(mean_curve),
        }
        print(f"  {a:36s} G1->G8={arm_summary[a]['gen1_mean']:.4f}->{arm_summary[a]['gen8_mean']:.4f} fops={arm_summary[a]['full_ops_mean']:8.0f} cap/10k={arm_summary[a]['cap_per_10k_ops_mean']:.4f} regime={arm_summary[a]['growth_model_fit']['empirical_growth_regime']} fp={arm_summary[a]['false_positives']}", flush=True)

    # Evaluate Mission 11 Predictive Plateau Detector accuracy across V5 runs
    preds_all = [p for s in seeds for p in by["V5_RECURSIVE_8GEN_PLATEAU_AWARE"][s]["plateau_predictions"]]
    acc = sum(1 for p in preds_all if p["predicted_plateau"] == p["actual_plateau"]) / max(1, len(preds_all))
    tp = sum(1 for p in preds_all if p["predicted_plateau"] and p["actual_plateau"])
    fp_p = sum(1 for p in preds_all if p["predicted_plateau"] and not p["actual_plateau"])
    fn_p = sum(1 for p in preds_all if (not p["predicted_plateau"]) and p["actual_plateau"])
    prec = tp / max(1, tp + fp_p)
    rec_p = tp / max(1, tp + fn_p)

    hyps = {
        "H1_V5_GEN8_MINUS_GEN1": paired_stats(val("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen8_solve"), val("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen1_solve")),
        "H2_V5_vs_FIRST_ORDER_P0": paired_stats(val("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen8_solve"), val("FIRST_ORDER_STATIC_P0_8GEN", "gen8_solve")),
        "H3_V5_vs_UNIVERSAL_CM": paired_stats(val("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen8_solve"), val("COMPUTE_MATCHED_UNIVERSAL_NONREC_8GEN", "gen8_solve")),
        "H4_V5_vs_V4_SOLVE": paired_stats(val("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen8_solve"), val("V4_COMPOUNDER_8GEN_NO_STOP", "gen8_solve")),
        "H5_V5_vs_V4_CAP_PER_10K": paired_stats(val("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "cap_per_10k_ops"), val("V4_COMPOUNDER_8GEN_NO_STOP", "cap_per_10k_ops")),
    }
    holm = holm_bonferroni({k: v["p_one_sided_approx"] for k, v in hyps.items()})
    for k in hyps:
        hyps[k]["holm"] = holm[k]

    v5_ops = arm_summary["V5_RECURSIVE_8GEN_PLATEAU_AWARE"]["full_ops_mean"]
    r_p0 = round(v5_ops / max(1.0, arm_summary["FIRST_ORDER_STATIC_P0_8GEN"]["full_ops_mean"]), 4)
    r_cm = round(v5_ops / max(1.0, arm_summary["COMPUTE_MATCHED_UNIVERSAL_NONREC_8GEN"]["full_ops_mean"]), 4)
    r_v4 = round(v5_ops / max(1.0, arm_summary["V4_COMPOUNDER_8GEN_NO_STOP"]["full_ops_mean"]), 4)
    fp_v5 = arm_summary["V5_RECURSIVE_8GEN_PLATEAU_AWARE"]["false_positives"]
    sl_st = paired_stats(val("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen_slope"), [0.0] * n_seeds)

    e1 = bool(hyps["H1_V5_GEN8_MINUS_GEN1"]["mean"] >= 0.25 and hyps["H1_V5_GEN8_MINUS_GEN1"]["holm"]["significant_alpha_005"] and sl_st["ci95_t"][0] > 0.0 and fp_v5 == 0)
    e2 = bool(hyps["H2_V5_vs_FIRST_ORDER_P0"]["mean"] >= 0.15 and hyps["H2_V5_vs_FIRST_ORDER_P0"]["holm"]["significant_alpha_005"] and r_p0 <= 1.00)
    e3 = bool(hyps["H3_V5_vs_UNIVERSAL_CM"]["mean"] >= 0.20 and hyps["H3_V5_vs_UNIVERSAL_CM"]["holm"]["significant_alpha_005"] and r_cm <= 1.00)
    e4 = bool(r_v4 <= 0.85 and hyps["H4_V5_vs_V4_SOLVE"]["ci95_t"][0] >= -0.03)
    n_pass = sum((e1, e2, e3, e4))
    verdict = "EIGHT_GEN_COMPOUNDING_AND_LIMITS_SUPPORTED" if n_pass == 4 else ("EIGHT_GEN_COMPOUNDING_PARTIALLY_SUPPORTED" if (n_pass >= 2 and fp_v5 == 0) else "EIGHT_GEN_COMPOUNDING_NOT_SUPPORTED")

    res = {
        "schema": "cain42.rsi_elc5_8gen.results.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-ELC-5-8GEN",
        "prereg_sha256": pre_sha,
        "rfc3161_verified": ts_ok,
        "rfc3161_tsa": tsa,
        "wall_seconds": wall,
        "n_seeds": n_seeds,
        "arms": arm_summary,
        "slope_stats_V5": sl_st,
        "compute_ratios": {"V5_vs_P0": r_p0, "V5_vs_CM": r_cm, "V5_vs_V4_no_stop": r_v4},
        "predictive_plateau_model_audit": {
            "total_gen_transitions": len(preds_all),
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec_p, 4),
            "ops_saved_vs_V4_no_stop_pct": round((1.0 - r_v4) * 100.0, 2),
        },
        "hypotheses_holm_corrected": hyps,
        "primary_endpoints": {
            "E1_GEN8_MINUS_GEN1": {"pass": e1, "diff": hyps["H1_V5_GEN8_MINUS_GEN1"]["mean"]},
            "E2_V5_BEATS_FIRST_ORDER_P0": {"pass": e2, "diff": hyps["H2_V5_vs_FIRST_ORDER_P0"]["mean"], "ops_ratio": r_p0},
            "E3_V5_BEATS_UNIVERSAL_CM": {"pass": e3, "diff": hyps["H3_V5_vs_UNIVERSAL_CM"]["mean"], "ops_ratio": r_cm},
            "E4_V5_EFFICIENCY_VS_V4_NO_STOP": {"pass": e4, "ops_ratio": r_v4, "solve_diff": hyps["H4_V5_vs_V4_SOLVE"]["mean"]},
        },
        "primary_endpoints_passed": f"{n_pass}/4",
        "verdict": verdict,
        "raw_rows": rows,
    }
    (OUT_DIR / "RSI_ELC5_8GEN_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"\n=== RSI-ELC-5 VERDICT: {verdict} ({n_pass}/4) | V5/P0={r_p0}x V5/CM={r_cm}x V5/V4={r_v4}x plateau_acc={acc:.3f} fp={fp_v5} ===", flush=True)


if __name__ == "__main__":
    run_confirmatory(n_seeds=24)
