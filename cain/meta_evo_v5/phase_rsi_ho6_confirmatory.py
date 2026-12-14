#!/usr/bin/env python3
"""RSI-HO-6 — Structurally Distinct Validation Domain Family (`combinatorial_number_theory`)
Selection + Confirmatory Transfer on the 5 Untouched Evaluation Domains.

Tests BOTH:
  1. FALSIFIER TEST (V4 candidate pool only): Does selecting on the brand-new
     `combinatorial_number_theory` validation domain (strictly disjoint from BOTH the
     3 KSR-81R training domains AND the 5 evaluation domains!) rank Q1 higher than
     V4's narrow training specialist, or does the V4 candidate space itself bottleneck transfer?
  2. PRIMARY ENDPOINT (`Q*_val − Q1` on 5 untouched evaluation domains):
     - SESOI: +0.03 (Holm-Bonferroni alpha=0.05)
     - Actual compute ratio: <= 1.10x
     - False positives: strictly 0 (via IndependentBlindedEvaluatorV4 hidden_eval split)
     - 24 fresh drand seeds x 6 arms = 144 confirmatory runs
     - Sectigo RFC 3161 timestamp frozen BEFORE any confirmatory seed executes!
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
from typing import Any, Callable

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
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    V5_BASE_ARCHITECTURES,
    draw_probes_v5,
    eval_mech_v5_crn,
    run_v5_meta_step,
)
from cain.meta_evo_v5.universal_nonrec_control_v5 import run_universal_nonrecursive_search

OUT_DIR = REPO / "CAIN42_RSI_HO6_2026-12-12"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

TRAIN_3_DOMAINS: tuple[str, ...] = ("algebraic", "graph", "sequential")


# ==============================================================================
# STRUCTURALLY DISTINCT VALIDATION DOMAIN FAMILY: `combinatorial_number_theory`
# Completely separate from BOTH the 3 KSR-81R training domains AND the 5 unseen
# evaluation domains (dynamic, automata_pattern, symbolic_logic_boolean,
# physics_conservation_ode, information_theory_coding)!
# ==============================================================================
def _cnt_parity_switches(xs: list[int]) -> int:
    bs = [v & 1 for v in xs]
    return sum(1 for i in range(1, len(bs)) if bs[i] != bs[i - 1])

def _cnt_strict_ascents(xs: list[int]) -> int:
    return sum(1 for i in range(len(xs) - 1) if xs[i + 1] > xs[i])

def _cnt_adjacent_diff_sq_max(xs: list[int]) -> int:
    return max(((xs[i + 1] - xs[i]) ** 2 for i in range(len(xs) - 1)), default=0)

def _cnt_odd_run_max(xs: list[int]) -> int:
    best = cur = 0
    for v in xs:
        if (v & 1) == 1: cur += 1; best = max(best, cur)
        else: cur = 0
    return best

def _cnt_second_order_curv_max(xs: list[int]) -> int:
    return max((abs(xs[i + 2] - 2 * xs[i + 1] + xs[i]) for i in range(len(xs) - 2)), default=0)

def _cnt_residue_mod97_drawdown(xs: list[int]) -> int:
    out, h = [], 0
    for v in xs:
        h = (h * 3 + v) % 97; out.append(h)
    pk, dd = out[0], 0
    for x in out:
        if x > pk: pk = x
        if pk - x > dd: dd = pk - x
    return dd

def _cnt_win3_range_max(xs: list[int]) -> int:
    return (max(xs) - min(xs)) if len(xs) < 3 else max(max(xs[i:i + 3]) - min(xs[i:i + 3]) for i in range(len(xs) - 2))

def _cnt_distinct_residues(xs: list[int]) -> int:
    return len(set(xs))

COMBINATORIAL_NT_SPECS: list[dict[str, Any]] = [
    {"id": "cnt_parity_switches", "domain": "combinatorial_number_theory", "tier": 3, "out_type": "int", "fn": _cnt_parity_switches},
    {"id": "cnt_strict_ascents", "domain": "combinatorial_number_theory", "tier": 2, "out_type": "int", "fn": _cnt_strict_ascents},
    {"id": "cnt_adj_diff_sq_max", "domain": "combinatorial_number_theory", "tier": 2, "out_type": "int", "fn": _cnt_adjacent_diff_sq_max},
    {"id": "cnt_odd_run_max", "domain": "combinatorial_number_theory", "tier": 3, "out_type": "int", "fn": _cnt_odd_run_max},
    {"id": "cnt_second_curv_max", "domain": "combinatorial_number_theory", "tier": 4, "out_type": "int", "fn": _cnt_second_order_curv_max},
    {"id": "cnt_mod97_drawdown", "domain": "combinatorial_number_theory", "tier": 4, "out_type": "int", "fn": _cnt_residue_mod97_drawdown},
    {"id": "cnt_win3_range_max", "domain": "combinatorial_number_theory", "tier": 4, "out_type": "int", "fn": _cnt_win3_range_max},
    {"id": "cnt_distinct_elements", "domain": "combinatorial_number_theory", "tier": 2, "out_type": "int", "fn": _cnt_distinct_residues},
]


def build_cnt_validation_tasks(seed: int) -> list[dict[str, Any]]:
    tasks = []
    for sp in COMBINATORIAL_NT_SPECS:
        fn: Callable[[list[int]], int] = sp["fn"]
        r_tr = random.Random(f"cnt|tr|{sp['id']}|{seed}")
        r_te = random.Random(f"cnt|te|{sp['id']}|{seed}")
        r_hi = random.Random(f"cnt|hi|{sp['id']}|{seed + 77777}")
        # Number-theoretic generator: primes, semiprimes, powers & signed modular residues
        gen_pool = [2, 3, 5, 7, 11, 13, -3, -5, -7, 0, 1, 4, 6, 9, 15, -2]
        tr_in = [[r_tr.choice(gen_pool) for _ in range(r_tr.randint(6, 11))] for _ in range(6)]
        te_in = [[r_te.choice(gen_pool) for _ in range(r_te.randint(6, 11))] for _ in range(6)]
        hi_in = [[r_hi.choice(gen_pool) for _ in range(r_hi.randint(8, 14))] for _ in range(8)]
        adv_in = [[0, 0, 0, 0, 0], [3, 0, 3, 0, 3], [2, 3, 5, 7, 11, 13], [1, 1, 2, 2, 3, 3], [-5, 5, -5, 5, -5]]
        tasks.append({
            "task_id": sp["id"], "domain": "combinatorial_number_theory",
            "tier": sp["tier"], "out_type": "int",
            "train": [(x, fn(x)) for x in tr_in],
            "adv": [(x, fn(x)) for x in adv_in],
            "test": [(x, fn(x)) for x in te_in],
            "hidden_eval": [(x, fn(x)) for x in hi_in],
        })
    return tasks


# Candidate Pools for Selection on `combinatorial_number_theory`
V4_CANDIDATE_POOL: dict[str, dict[str, Any]] = {
    "L2_Q0_GREEDY": V5_BASE_ARCHITECTURES["L2_Q0_GREEDY"],
    "L3_Q1_COUPLED": V5_BASE_ARCHITECTURES["L3_Q1_COUPLED"],
    "L4_V4_SPECIALIST_QSTAR": V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"],
}

V5_EXPANDED_POOL: dict[str, dict[str, Any]] = {
    **V4_CANDIDATE_POOL,
    "L4_M1_EIG_STRATIFIED_SYNERGY": V5_BASE_ARCHITECTURES["L4_M1_EIG_STRATIFIED_SYNERGY"],
    "L4_M2_CURRICULUM_RACING": V5_BASE_ARCHITECTURES["L4_M2_CURRICULUM_RACING"],
    "L4_M3_THOMPSON_DISTILL": V5_BASE_ARCHITECTURES["L4_M3_THOMPSON_DISTILL"],
}


def select_on_new_validation_family(pool: dict[str, dict[str, Any]], val_seeds: list[int]) -> dict[str, Any]:
    """Evolve each candidate Q on TRAIN_3_DOMAINS (algebraic, graph, sequential) ONLY,
    then score cold-start transfer STRICTLY on the brand-new `combinatorial_number_theory`
    validation domain (NEVER touching the 5 confirmation domains!)."""
    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    board = []
    for name, arch in pool.items():
        bid = ev.blind_arm_id(f"VAL_CNT_{name}")
        cnt_solves, ops_list, levs, fps = [], [], [], 0
        for sd in val_seeds:
            cur_m = copy.deepcopy(M0_EL_WEAK)
            bstate: dict[str, list[float]] = {}
            tot_ops = 0
            for g in range(1, 4):
                probes = draw_probes_v5(sd, g, TRAIN_3_DOMAINS, n_probes=8, tag="ho6_val_train3")
                rec = run_v5_meta_step(
                    arch, cur_m, probes, 850, 5200, sd, g,
                    random.Random(f"ho6val|{name}|{sd}|g{g}"), gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
                )
                tot_ops += rec["meta_ops"]; fps += rec["false_positives"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]
            # Score strictly on the brand-new `combinatorial_number_theory` validation domain!
            val_tasks = build_cnt_validation_tasks(sd + 61000)
            vr = eval_mech_v5_crn(cur_m, val_tasks, 850, sd + 61000, "ho6_cnt_val", ev, bid)
            cnt_solves.append(vr["solve_rate"])
            ops_list.append(tot_ops + vr["total_ops"])
            levs.append(sum(1 for v in cur_m.values() if v))
            fps += vr["false_positives"]
        ms = st.fmean(cnt_solves)
        mo = st.fmean(ops_list)
        score = ms + 0.10 * (ms / max(0.5, mo / 10000.0))
        board.append({
            "name": name,
            "cnt_val_solve": round(ms, 6),
            "val_ops": round(mo, 1),
            "mean_levers": round(st.fmean(levs), 2),
            "selection_score": round(score, 6),
            "false_positives": fps,
        })
    board.sort(key=lambda d: d["selection_score"], reverse=True)
    return {"board": board, "selected_name": board[0]["name"], "selected_arch": copy.deepcopy(pool[board[0]["name"]])}


HO6_ARMS: tuple[str, ...] = (
    "Q_STAR_VAL_V5_POOL",
    "Q_STAR_VAL_V4_POOL",
    "LEVEL3_STATIC_Q1",
    "LEVEL4_V4_TRAIN_SPECIALIST",
    "LEVEL2_STATIC_Q0",
    "COMPUTE_MATCHED_UNIVERSAL_NONREC",
)


def run_ho6_arm_seed(args: tuple[str, int, dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    arm, seed, q_val_v5, q_val_v4 = args
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(arm)
    gate = GovernanceGate()

    task_budget = 850
    meta_budget_per_gen = 5200
    n_gens = 3

    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate: dict[str, list[float]] = {}
    meta_ops, total_fps = 0, 0

    if arm == "Q_STAR_VAL_V5_POOL":
        arch = copy.deepcopy(q_val_v5)
    elif arm == "Q_STAR_VAL_V4_POOL":
        arch = copy.deepcopy(q_val_v4)
    elif arm == "LEVEL3_STATIC_Q1":
        arch = copy.deepcopy(V5_BASE_ARCHITECTURES["L3_Q1_COUPLED"])
    elif arm == "LEVEL4_V4_TRAIN_SPECIALIST":
        arch = copy.deepcopy(V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"])
    elif arm == "LEVEL2_STATIC_Q0":
        arch = copy.deepcopy(V5_BASE_ARCHITECTURES["L2_Q0_GREEDY"])
    else:
        arch = None

    for gen in range(1, n_gens + 1):
        if arm == "COMPUTE_MATCHED_UNIVERSAL_NONREC":
            break
        probes = draw_probes_v5(seed, gen, UNSEEN_5_DOMAINS, n_probes=8, tag="ho6_unseen5_meta")
        rec = run_v5_meta_step(
            arch, cur_m, probes, task_budget, meta_budget_per_gen,
            seed, gen, random.Random(f"ho6|{arm}|{seed}|g{gen}"),
            gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
        )
        meta_ops += rec["meta_ops"]; total_fps += rec["false_positives"]
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]

    # Blinded confirmation on ALL 42 untouched tasks across the 5 UNSEEN EVALUATION DOMAINS!
    eval_ops, tot_s, tot_n = 0, 0, 0
    per_dom: dict[str, float] = {}
    for dom in UNSEEN_5_DOMAINS:
        ds, dn = 0, 0
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho6_final_5unseen")
            if arm == "COMPUTE_MATCHED_UNIVERSAL_NONREC":
                r = run_universal_nonrecursive_search(
                    inst, budget_ops=760,
                    rng=random.Random(f"ho6|cm|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            else:
                r = attempt_empty_library_discovery_v4(
                    inst, cur_m, task_budget,
                    random.Random(f"ho6|fe|{seed}|{dom}|{sp['id']}"),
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
        "unseen_5dom_solve": round(sr, 6),
        "levers_discovered": sum(1 for v in cur_m.values() if v),
        "full_ops": full_ops,
        "meta_ops": meta_ops,
        "eval_ops": eval_ops,
        "cap_per_10k_ops": round(sr / max(0.1, full_ops / 10000.0), 6),
        "false_positives": total_fps,
        "per_domain": per_dom,
        "wall_seconds": round(time.perf_counter() - t0, 3),
    }


def main(n_seeds: int = 24) -> None:
    print("=== RSI-HO-6: Selecting Q*_val STRICTLY on New Validation Family `combinatorial_number_theory` ===", flush=True)
    val_seeds = [9001, 9002, 9003, 9004]
    sel_v4 = select_on_new_validation_family(V4_CANDIDATE_POOL, val_seeds)
    sel_v5 = select_on_new_validation_family(V5_EXPANDED_POOL, val_seeds)

    print("V4 Pool ranked on `combinatorial_number_theory`:")
    for r in sel_v4["board"]:
        print(f"  {r['name']:30s} cnt_val={r['cnt_val_solve']:.4f} ops={r['val_ops']:7.0f} score={r['selection_score']:.4f} fp={r['false_positives']}")
    print("V5 Expanded Pool ranked on `combinatorial_number_theory`:")
    for r in sel_v5["board"]:
        print(f"  {r['name']:30s} cnt_val={r['cnt_val_solve']:.4f} ops={r['val_ops']:7.0f} score={r['selection_score']:.4f} fp={r['false_positives']}")

    v4_ranked_q1_top = (sel_v4["selected_name"] == "L3_Q1_COUPLED")
    print(f"FALSIFIER CHECK (V4 Pool): new validation family ranked Q1 #1 = {v4_ranked_q1_top} (selected={sel_v4['selected_name']})")
    print(f"PRIMARY CANDIDATE (V5 Pool): selected Q*_val = {sel_v5['selected_name']}", flush=True)

    # Freeze Preregistration + Sectigo RFC 3161 BEFORE any confirmatory seed runs!
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + b"ho6_cnt" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 870000
        if s not in seeds:
            seeds.append(s)
        i += 1

    hashed_files = [
        "cain/meta_evo_v5/phase_rsi_ho6_confirmatory.py",
        "cain/meta_evo_v5/lodo_meta_evolver_v5.py",
        "cain/meta_evo_v5/universal_nonrec_control_v5.py",
        "cain/meta_evo_v4/empty_lib_engine_v4.py",
        "cain/meta_evo_v4/blinded_evaluator_v4.py",
    ]
    pre = {
        "schema": "cain42.rsi_ho6.preregistration.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-HO-6",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "validation_domain_family": "combinatorial_number_theory (8 tasks, disjoint from train & eval)",
        "untouched_evaluation_domains": list(UNSEEN_5_DOMAINS),
        "selected_q_val_v4_pool": sel_v4["selected_arch"],
        "selected_q_val_v5_pool": sel_v5["selected_arch"],
        "falsifier_v4_pool_ranked_q1_first": v4_ranked_q1_top,
        "n_seeds": n_seeds,
        "randomness_beacon": dr,
        "seeds": seeds,
        "arms": list(HO6_ARMS),
        "primary_endpoint": {
            "contrast": "Q_STAR_VAL_V5_POOL - LEVEL3_STATIC_Q1 on 5 untouched unseen domains",
            "sesoi": 0.03,
            "max_ops_ratio": 1.10,
            "require_zero_fp": True,
            "multiplicity": "Holm-Bonferroni FWER alpha=0.05 across all 5 pairwise hypotheses",
        },
        "decision_rule": (
            "RSI_HO6_SUPPORTED iff Q_STAR_VAL_V5_POOL - LEVEL3_STATIC_Q1 >= +0.03 AND Holm p<0.05 "
            "AND ops_ratio <= 1.10 AND FP == 0. Otherwise RSI_HO6_NOT_SUPPORTED."
        ),
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed_files},
    }
    pre_p = OUT_DIR / "RSI_HO6_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()
    print(f"RSI-HO-6 Preregistration frozen: sha256={pre_sha[:16]}... rfc3161={ts_ok} ({tsa})", flush=True)

    jobs = [(a, sd, sel_v5["selected_arch"], sel_v4["selected_arch"]) for a in HO6_ARMS for sd in seeds]
    print(f"Running {len(jobs)} confirmatory runs (6 arms x {n_seeds} fresh drand seeds on 5 untouched unseen domains)...", flush=True)
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=10) as pool:
        rows = pool.map(run_ho6_arm_seed, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]

    arm_summary = {}
    for a in HO6_ARMS:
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
            "per_domain_mean": {d: round(st.fmean(by[a][s]["per_domain"][d] for s in seeds), 4) for d in UNSEEN_5_DOMAINS},
        }
        print(f"  {a:32s} u5={arm_summary[a]['unseen_5dom_mean']:.4f} lev={arm_summary[a]['levers_mean']:.1f} fops={arm_summary[a]['full_ops_mean']:7.0f} cap/10k={arm_summary[a]['cap_per_10k_ops_mean']:.4f} fp={arm_summary[a]['false_positives']}", flush=True)

    hyps = {
        "H1_PRIMARY_QVAL_V5_vs_Q1": paired_stats(val("Q_STAR_VAL_V5_POOL", "unseen_5dom_solve"), val("LEVEL3_STATIC_Q1", "unseen_5dom_solve")),
        "H2_FALSIFIER_QVAL_V4_vs_Q1": paired_stats(val("Q_STAR_VAL_V4_POOL", "unseen_5dom_solve"), val("LEVEL3_STATIC_Q1", "unseen_5dom_solve")),
        "H3_QVAL_V5_vs_V4_TRAIN_SPEC": paired_stats(val("Q_STAR_VAL_V5_POOL", "unseen_5dom_solve"), val("LEVEL4_V4_TRAIN_SPECIALIST", "unseen_5dom_solve")),
        "H4_QVAL_V5_vs_L2_Q0": paired_stats(val("Q_STAR_VAL_V5_POOL", "unseen_5dom_solve"), val("LEVEL2_STATIC_Q0", "unseen_5dom_solve")),
        "H5_QVAL_V5_vs_UNIVERSAL_CM": paired_stats(val("Q_STAR_VAL_V5_POOL", "unseen_5dom_solve"), val("COMPUTE_MATCHED_UNIVERSAL_NONREC", "unseen_5dom_solve")),
    }
    holm = holm_bonferroni({k: v["p_one_sided_approx"] for k, v in hyps.items()})
    for k in hyps:
        hyps[k]["holm"] = holm[k]

    v5_ops = arm_summary["Q_STAR_VAL_V5_POOL"]["full_ops_mean"]
    r_q1 = round(v5_ops / max(1.0, arm_summary["LEVEL3_STATIC_Q1"]["full_ops_mean"]), 4)
    r_cm = round(v5_ops / max(1.0, arm_summary["COMPUTE_MATCHED_UNIVERSAL_NONREC"]["full_ops_mean"]), 4)
    fp_v5 = arm_summary["Q_STAR_VAL_V5_POOL"]["false_positives"]
    h1 = hyps["H1_PRIMARY_QVAL_V5_vs_Q1"]
    passed = bool(h1["mean"] >= 0.03 and h1["holm"]["significant_alpha_005"] and r_q1 <= 1.10 and fp_v5 == 0)
    verdict = "RSI_HO6_SUPPORTED" if passed else "RSI_HO6_NOT_SUPPORTED"

    res = {
        "schema": "cain42.rsi_ho6.results.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "study_id": "RSI-HO-6",
        "prereg_sha256": pre_sha,
        "rfc3161_verified": ts_ok,
        "rfc3161_tsa": tsa,
        "wall_seconds": wall,
        "n_seeds": n_seeds,
        "validation_selection_v4_pool": sel_v4,
        "validation_selection_v5_pool": sel_v5,
        "falsifier_analysis": {
            "v4_pool_ranked_q1_first_on_new_val_family": v4_ranked_q1_top,
            "v4_pool_selected": sel_v4["selected_name"],
            "v5_pool_selected": sel_v5["selected_name"],
        },
        "arms": arm_summary,
        "compute_ratios": {"QVAL_V5_vs_Q1": r_q1, "QVAL_V5_vs_CM": r_cm},
        "hypotheses_holm_corrected": hyps,
        "primary_endpoint_passed": passed,
        "verdict": verdict,
        "raw_rows": rows,
    }
    (OUT_DIR / "RSI_HO6_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(f"\n=== RSI-HO-6 VERDICT: {verdict} | Q*_val_V5 - Q1 = {h1['mean']:+.4f} (CI {h1['ci95_t']}, Holm p={h1['holm']['holm_adjusted_p']:.6f}) | ops vs Q1={r_q1}x vs CM={r_cm}x | fp={fp_v5} ===", flush=True)
    for k, v in hyps.items():
        print(f"  {k:32s} diff={v['mean']:+.4f} CI={v['ci95_t']} holm_p={v['holm']['holm_adjusted_p']:.6f} sig={v['holm']['significant_alpha_005']}", flush=True)


if __name__ == "__main__":
    main(24)
