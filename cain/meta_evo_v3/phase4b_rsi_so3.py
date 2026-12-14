#!/usr/bin/env python3
"""Directive 3 & Directive 9 — RSI-SO-3: Level-3 Higher-Order Meta-Evolution Study.

Directly tests whether the meta-meta architecture `Q` responsible for improving
the meta-discovery policy `P` can ITSELF be improved (`Q0 -> Q1`) and transferred,
compared against compute-matched Level-2 (`LEVEL2_STATIC_Q0`), Level-1
(`LEVEL1_STATIC_P0`), and non-recursive compute control (`NONRECURSIVE_COMPUTE_CONTROL`).

Separate Sectigo RFC 3161 preregistration frozen BEFORE any confirmatory seed runs!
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

from cain.ksr81r import domains as D, engine as E
from cain.hda2_rsi import stream_v2 as V2
from cain.hda2_rsi.phase1_2_forensics import paired_stats
from cain.meta_evo_v3.failure_memory_v3 import FailureMemoryV3
from cain.meta_evo_v3 import meta_discovery_v3 as MD
from cain.meta_evo_v3.phase4_rsi_so2 import (
    _eval_cold_start_policy_yield,
    _eval_pure_mech_v3,
    get_drand_beacon,
    holm_bonferroni,
    tsr_stamp,
)

OUT_DIR = REPO / "CAIN42_META_EVOLUTION_2026-12-11"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

SO3_ARMS = (
    "LEVEL3_META_EVOLVER_Q1",
    "LEVEL2_STATIC_Q0",
    "LEVEL1_STATIC_P0",
    "NONRECURSIVE_COMPUTE_CONTROL",
)


def _run_q1_coupled_meta_meta(
    cur_p: dict[str, Any],
    cur_m: dict[str, Any],
    state: dict[str, Any],
    probes: list[dict],
    seed: int,
    gen: int,
    task_budget: int,
    total_meta_budget: int,
    memory: FailureMemoryV3,
    gate: MD.GovernanceGate,
    total_trials: int,
) -> dict[str, Any]:
    """Q1 (Evolved Meta-Meta Architecture):
    Instead of Q0's slow 1-stage-per-generation sequential 50/50 tournament,
    Q1 directly tests a coupled multi-stage P-architecture jump (combining all
    remaining META_POLICY_UPGRADES simultaneously) with a 35/65 asymmetric
    exploration-exploitation split favoring the higher-information candidate,
    validated apples-to-apples on the FULL 8-probe batch via GovernanceGate!
    """
    if cur_p["version"] >= len(MD.META_POLICY_UPGRADES):
        step = MD.run_meta_step_v3(
            cur_m, cur_p, state, probes, task_budget, total_meta_budget,
            seed, gen, random.Random(f"so3|q1|{seed}|g{gen}"),
            memory=memory, gate=gate, allow_invention=True, total_trials=total_trials,
        )
        return {**step, "upgraded": False, "new_policy": cur_p, "mm_ops": 0}

    # Build coupled P-architecture jump across ALL remaining upgrade stages!
    cand_p = copy.deepcopy(cur_p)
    for idx in range(cur_p["version"], len(MD.META_POLICY_UPGRADES)):
        for k, v in MD.META_POLICY_UPGRADES[idx]["updates"].items():
            cand_p[k] = v
    cand_p["version"] = len(MD.META_POLICY_UPGRADES)

    crn_tag = f"crn_g{gen}"
    shared_inc = MD.eval_mechanism_crn(cur_m, probes, state, task_budget, seed, crn_tag)
    ops_total = shared_inc["total_ops"]
    rem = max(1600, total_meta_budget - ops_total)
    base_b = int(rem * 0.35)
    cand_b = rem - base_b

    base_step = MD.run_meta_step_v3(
        cur_m, cur_p, state, probes, task_budget, base_b,
        seed, gen, random.Random(f"so3|q1b|{seed}|g{gen}"),
        memory=None, gate=None, allow_invention=True, precomputed_inc=shared_inc, total_trials=total_trials,
    )
    ops_total += base_step["meta_ops"]

    cand_step = MD.run_meta_step_v3(
        cur_m, cand_p, state, probes, task_budget, cand_b,
        seed, gen, random.Random(f"so3|q1c|{seed}|g{gen}"),
        memory=memory, gate=None, allow_invention=True, precomputed_inc=shared_inc, total_trials=total_trials,
    )
    ops_total += cand_step["meta_ops"]

    base_fg, base_sg, base_fp = 0.0, 0.0, 0
    if base_step["adopted"] is not None:
        bf, extra_b = MD._complete_full_8probe_eval(
            base_step["adopted"], probes, base_step["chosen_idx"], base_step["winner_partial_res"],
            state, task_budget, seed, crn_tag,
        )
        ops_total += extra_b
        base_fp = bf["false_positives"]
        base_fg = 0.0 if base_fp > 0 else (bf["utility"] - shared_inc["utility"])
        base_sg = bf["solve_rate"] - shared_inc["solve_rate"]

    cand_fg, cand_sg, cand_fp = 0.0, 0.0, 0
    if cand_step["adopted"] is not None:
        cf, extra_c = MD._complete_full_8probe_eval(
            cand_step["adopted"], probes, cand_step["chosen_idx"], cand_step["winner_partial_res"],
            state, task_budget, seed, crn_tag,
        )
        ops_total += extra_c
        cand_fp = cf["false_positives"]
        cand_fg = 0.0 if cand_fp > 0 else (cf["utility"] - shared_inc["utility"])
        cand_sg = cf["solve_rate"] - shared_inc["solve_rate"]

    b_yield = base_fg / max(0.1, base_step["meta_ops"] / 1000.0)
    c_yield = cand_fg / max(0.1, cand_step["meta_ops"] / 1000.0)
    upgraded, _ = gate.authorize_meta_policy_upgrade(gen, "Q1_coupled_P_jump", cand_fg, base_fg, c_yield, b_yield, cand_fp)

    winner_m, winner_l, winner_g, winner_sg = None, [], 0.0, 0.0
    if cand_step["adopted"] is not None and cand_fg >= base_fg and cand_fp == 0:
        ok, _ = gate.authorize_mechanism_promotion(gen, cand_step["adopted_levers"], cand_sg, cand_fg, cand_fp, False)
        if ok:
            winner_m, winner_l, winner_g, winner_sg = cand_step["adopted"], cand_step["adopted_levers"], cand_fg, cand_sg
    elif base_step["adopted"] is not None and base_fp == 0:
        ok, _ = gate.authorize_mechanism_promotion(gen, base_step["adopted_levers"], base_sg, base_fg, base_fp, False)
        if ok:
            winner_m, winner_l, winner_g, winner_sg = base_step["adopted"], base_step["adopted_levers"], base_fg, base_sg

    return {
        "adopted": winner_m,
        "adopted_levers": winner_l,
        "utility_gain": round(winner_g, 6),
        "solve_gain": round(winner_sg, 6),
        "meta_ops": ops_total,
        "mm_ops": cand_step["meta_ops"],
        "proposals_evaluated": base_step["proposals_evaluated"] + cand_step["proposals_evaluated"],
        "upgraded": upgraded,
        "new_policy": cand_p if upgraded else cur_p,
        "false_positives": base_fp + cand_fp,
    }


def run_so3_arm_seed(args: tuple[str, int]) -> dict[str, Any]:
    arm, seed = args
    t0 = time.perf_counter()
    task_budget = 1040 if arm == "NONRECURSIVE_COMPUTE_CONTROL" else 600
    total_meta_budget = 7200
    n_gens = 6

    state = V2.fresh_v2_state()
    memory = FailureMemoryV3()
    gate = MD.GovernanceGate()
    cur_m = copy.deepcopy(MD.M0_WEAK)
    cur_p = copy.deepcopy(MD.P0_STATIC_POLICY)
    q_version = 0  # Q0 = static sequential meta-meta; Q1 = evolved coupled meta-meta!

    object_ops = 0
    meta_ops = 0
    total_trials = 0
    gen_pver = []
    gen_levers = []

    for gen in range(1, n_gens + 1):
        if gen >= 2:
            probes = MD.draw_probe_batch_v3(seed, gen, n_probes=8, tag="so3_probe")
            if arm == "LEVEL3_META_EVOLVER_Q1" and gen >= 3:
                # Level-3 self-upgrade Q0 -> Q1 at Gen 3 when P is still < 3!
                q_version = 1
                rec = _run_q1_coupled_meta_meta(
                    cur_p, cur_m, state, probes, seed, gen, task_budget, total_meta_budget,
                    memory, gate, max(1, total_trials),
                )
                meta_ops += rec["meta_ops"]
                total_trials += rec["proposals_evaluated"]
                if rec["upgraded"]:
                    cur_p = rec["new_policy"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]
            elif arm == "LEVEL2_STATIC_Q0" and gen in (3, 4, 5):
                rec = MD.run_meta_policy_tournament_step(
                    cur_p, cur_m, state, probes, seed, gen, task_budget, total_meta_budget,
                    memory, gate, allow_invention=True, allow_meta_diag=True, total_trials=max(1, total_trials),
                )
                meta_ops += rec["meta_ops"]
                total_trials += rec["proposals_evaluated"]
                if rec["upgraded"]:
                    cur_p = rec["new_policy"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]
            elif arm in ("LEVEL3_META_EVOLVER_Q1", "LEVEL2_STATIC_Q0", "LEVEL1_STATIC_P0"):
                rec = MD.run_meta_step_v3(
                    cur_m, cur_p, state, probes, task_budget, total_meta_budget,
                    seed, gen, random.Random(f"so3|m|{seed}|g{gen}"),
                    memory=memory, gate=gate, allow_invention=True, total_trials=max(1, total_trials),
                )
                meta_ops += rec["meta_ops"]
                total_trials += rec["proposals_evaluated"]
                if rec["adopted"] is not None:
                    cur_m = rec["adopted"]

        for sub_g in (gen * 2 - 1, gen * 2):
            cur_wave = E.draw_generation_curriculum(seed, sub_g, n_gens * 2)
            for task in cur_wave["dev"]:
                m, r_ops = E.try_solve_with_existing(task, state["library"])
                object_ops += r_ops
                if m is not None and E.evaluate_on_test(m, task):
                    continue
                r = V2.attempt_discovery_v2(
                    task, state, cur_m, task_budget,
                    random.Random(f"so3|dev|{seed}|g{sub_g}|{task['task_id']}"),
                    mutate_state=True, gen=gen,
                )
                object_ops += r["total_ops"]
                if not r["solved"] and arm == "NONRECURSIVE_COMPUTE_CONTROL":
                    for rep_i in range(4):
                        rr = V2.attempt_discovery_v2(
                            task, state, cur_m, task_budget,
                            random.Random(f"so3|dev_re{rep_i}|{seed}|g{sub_g}|{task['task_id']}"),
                            mutate_state=True, gen=gen,
                        )
                        object_ops += rr["total_ops"]
                        if rr["solved"]:
                            break

        gen_pver.append(cur_p["version"])
        gen_levers.append(sum(1 for lv, sp in MD.LEVER_CATALOG.items() if cur_m.get(lv) == sp["target"]))

    # Final untouched 30-task evaluation + dynamic transfer
    final_solved = 0
    for dom in E.TRAIN_DOMAINS:
        for spec in D.TASKS_BY_DOMAIN[dom]:
            inst = D.build_task_instance(spec["id"], seed + 72000, "so3_final")
            m, r_ops = E.try_solve_with_existing(inst, state["library"])
            object_ops += r_ops
            if m is not None and E.evaluate_on_test(m, inst):
                final_solved += 1
                continue
            r2 = V2.attempt_discovery_v2(
                inst, state, cur_m, task_budget,
                random.Random(f"so3|final|{seed}|{spec['id']}"),
                mutate_state=False, gen=n_gens,
            )
            object_ops += r2["total_ops"]
            solved = r2["solved"]
            if not solved and arm == "NONRECURSIVE_COMPUTE_CONTROL":
                r2_re = V2.attempt_discovery_v2(
                    inst, state, cur_m, task_budget,
                    random.Random(f"so3|final_re|{seed}|{spec['id']}"),
                    mutate_state=False, gen=n_gens,
                )
                object_ops += r2_re["total_ops"]
                solved = r2_re["solved"]
            if solved:
                final_solved += 1

    t_state = V2.fresh_v2_state()
    t_state["promoted_reducers"] = copy.deepcopy(state["promoted_reducers"])
    t_state["promoted_hashes"] = set(state["promoted_hashes"])
    dyn = D.TASKS_BY_DOMAIN[E.TRANSFER_DOMAIN]
    t_solved = 0
    for spec in [s for s in dyn if s["tier"] in (1, 2)] + [s for s in dyn if s["tier"] in (3, 4)]:
        inst = D.build_task_instance(spec["id"], seed + 92000, "so3_dyn")
        m, r_ops = E.try_solve_with_existing(inst, t_state["library"])
        object_ops += r_ops
        if m is not None and E.evaluate_on_test(m, inst):
            t_solved += 1
            continue
        r2 = V2.attempt_discovery_v2(
            inst, t_state, cur_m, task_budget,
            random.Random(f"so3|dyn|{seed}|{spec['id']}"),
            mutate_state=True, gen=n_gens + 1,
        )
        object_ops += r2["total_ops"]
        if r2["solved"]:
            t_solved += 1

    # Isolated transfer of Q's evolved policy P_final on a fresh cold-start seed
    cs_final = _eval_cold_start_policy_yield(cur_p, memory, seed + 555, n_gens) if arm != "NONRECURSIVE_COMPUTE_CONTROL" else None

    full_ops = object_ops + meta_ops + memory.ops_accounting
    return {
        "arm": arm,
        "seed": seed,
        "q_version": q_version,
        "final_all_solve_rate": round(final_solved / 30.0, 6),
        "transfer_dynamic_rate": round(t_solved / len(dyn), 6),
        "cs_final_policy_solve": cs_final["cold_start_pure_solve"] if cs_final else None,
        "final_levers_on": gen_levers[-1],
        "final_policy_version": gen_pver[-1],
        "gen_policy_versions": gen_pver,
        "gen_levers": gen_levers,
        "full_ops": full_ops,
        "object_ops": object_ops,
        "meta_ops": meta_ops,
        "false_positives": state["totals"]["false_positives"] + t_state["totals"]["false_positives"],
        "wall_seconds": round(time.perf_counter() - t0, 3),
    }


def run_so3_confirmatory(n_seeds: int = 16) -> None:
    print("=== DIRECTIVE 9: Freezing RSI-SO-3 (Level-3 Meta-Evolution) Preregistration ===", flush=True)
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 880000
        if s not in seeds:
            seeds.append(s)
        i += 1

    pre = {
        "schema": "cain42.rsi_so3.preregistration.v1",
        "status_line": STATUS_LINE,
        "study_id": "RSI-SO-3",
        "organization": "FIRME AI CORPORATION",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "n_seeds": n_seeds,
        "randomness_beacon": dr,
        "seeds": seeds,
        "arms": list(SO3_ARMS),
        "primary_hypothesis": {
            "id": "H_L3_Q1_vs_Q0",
            "treatment": "LEVEL3_META_EVOLVER_Q1",
            "control": "LEVEL2_STATIC_Q0",
            "sesoi": 0.03,
            "max_ops_ratio": 1.10,
            "rule": "LEVEL3_META_EVOLUTION_SUPPORTED_IN_BENCHMARK iff mean(Q1 - Q0 final solve) >= 0.03 AND 95% CI low > 0 AND Holm p<0.05 AND ops_ratio <= 1.10 AND FP==0. If Q1 beats Q0 on policy convergence or cold-start P transfer without crossing E2E SESOI, report LEVEL3_META_EVOLUTION_PARTIALLY_SUPPORTED. Otherwise report LEVEL3_META_EVOLUTION_NOT_SUPPORTED.",
        },
        "code_sha256": hashlib.sha256((REPO / "cain/meta_evo_v3/phase4b_rsi_so3.py").read_bytes()).hexdigest(),
    }
    pre_p = OUT_DIR / "RSI_SO3_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()

    (OUT_DIR / "RSI_SO3_PREREGISTRATION.md").write_text(
        "# RSI-SO-3 Preregistration — Level-3 Higher-Order Meta-Evolution Study\n\n"
        f"**Status:** {STATUS_LINE}  \n"
        f"**Frozen At (UTC):** `{pre['frozen_at']}` | **SHA-256:** `{pre_sha}` | **RFC 3161:** `{ts_ok}` (`{tsa}`)  \n\n"
        "Tests whether evolving the meta-meta architecture (`Q0 -> Q1`: coupled multi-stage P-jump with asymmetric exploration-exploitation) "
        "measurably beats keeping `Q0` static (`LEVEL2_STATIC_Q0`) across 16 fresh drand seeds at equal actual compute.\n\n"
        f"**Decision Rule:** {pre['primary_hypothesis']['rule']}\n"
    )
    print(f"RSI-SO-3 Preregistration frozen: sha256={pre_sha[:16]}... rfc3161={ts_ok} ({tsa})", flush=True)

    jobs = [(arm, sd) for arm in SO3_ARMS for sd in seeds]
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=12) as pool:
        rows = pool.map(run_so3_arm_seed, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r

    def vals(a: str, k: str) -> list[float]:
        return [by[a][s][k] for s in seeds]

    arm_summary = {}
    for arm in SO3_ARMS:
        sv = vals(arm, "final_all_solve_rate")
        tr = vals(arm, "transfer_dynamic_rate")
        fo = vals(arm, "full_ops")
        cs = [by[arm][s]["cs_final_policy_solve"] for s in seeds if by[arm][s]["cs_final_policy_solve"] is not None]
        arm_summary[arm] = {
            "n": len(seeds),
            "solve_mean": round(st.fmean(sv), 6),
            "solve_sd": round(st.stdev(sv), 6),
            "transfer_mean": round(st.fmean(tr), 6),
            "cs_final_policy_mean": round(st.fmean(cs), 6) if cs else None,
            "final_levers_on_mean": round(st.fmean(vals(arm, "final_levers_on")), 2),
            "final_policy_version_mean": round(st.fmean(vals(arm, "final_policy_version")), 2),
            "full_ops_mean": round(st.fmean(fo), 1),
            "false_positives": sum(vals(arm, "false_positives")),
        }
        print(
            f"  {arm:30s} solve={arm_summary[arm]['solve_mean']:.4f} tr={arm_summary[arm]['transfer_mean']:.4f} "
            f"lev={arm_summary[arm]['final_levers_on_mean']:.1f} pver={arm_summary[arm]['final_policy_version_mean']:.2f} "
            f"fops={arm_summary[arm]['full_ops_mean']:8.1f} fp={arm_summary[arm]['false_positives']}",
            flush=True,
        )

    h = {
        "H_L3_Q1_vs_Q0_solve": paired_stats(vals("LEVEL3_META_EVOLVER_Q1", "final_all_solve_rate"), vals("LEVEL2_STATIC_Q0", "final_all_solve_rate")),
        "H_L3_Q1_vs_Q0_pver": paired_stats(vals("LEVEL3_META_EVOLVER_Q1", "final_policy_version"), vals("LEVEL2_STATIC_Q0", "final_policy_version")),
        "H_L3_Q1_vs_Q0_cs": paired_stats(vals("LEVEL3_META_EVOLVER_Q1", "cs_final_policy_solve"), vals("LEVEL2_STATIC_Q0", "cs_final_policy_solve")),
        "H_L3_Q1_vs_L1_P0": paired_stats(vals("LEVEL3_META_EVOLVER_Q1", "final_all_solve_rate"), vals("LEVEL1_STATIC_P0", "final_all_solve_rate")),
        "H_L3_Q1_vs_NONREC": paired_stats(vals("LEVEL3_META_EVOLVER_Q1", "final_all_solve_rate"), vals("NONRECURSIVE_COMPUTE_CONTROL", "final_all_solve_rate")),
    }
    holm = holm_bonferroni({k: v["p_one_sided_approx"] for k, v in h.items()})
    for k in h:
        h[k]["holm"] = holm[k]

    ops_q1_q0 = round(arm_summary["LEVEL3_META_EVOLVER_Q1"]["full_ops_mean"] / arm_summary["LEVEL2_STATIC_Q0"]["full_ops_mean"], 4)
    fp_q1 = arm_summary["LEVEL3_META_EVOLVER_Q1"]["false_positives"]
    full_pass = bool(
        h["H_L3_Q1_vs_Q0_solve"]["mean"] >= 0.03
        and h["H_L3_Q1_vs_Q0_solve"]["ci95_t"][0] > 0.0
        and holm["H_L3_Q1_vs_Q0_solve"]["significant_alpha_005"]
        and ops_q1_q0 <= 1.10
        and fp_q1 == 0
    )
    partial_pass = bool(
        fp_q1 == 0 and ops_q1_q0 <= 1.10 and (
            h["H_L3_Q1_vs_Q0_pver"]["ci95_t"][0] > 0.0
            or h["H_L3_Q1_vs_Q0_cs"]["ci95_t"][0] > 0.0
            or h["H_L3_Q1_vs_Q0_solve"]["ci95_t"][0] > 0.0
        )
    )
    verdict = (
        "LEVEL3_META_EVOLUTION_SUPPORTED_IN_BENCHMARK" if full_pass
        else ("LEVEL3_META_EVOLUTION_PARTIALLY_SUPPORTED" if partial_pass else "LEVEL3_META_EVOLUTION_NOT_SUPPORTED")
    )

    doc = {
        "schema": "cain42.rsi_so3.results.v1",
        "status_line": STATUS_LINE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "prereg_sha256": pre_sha,
        "rfc3161_verified": ts_ok,
        "tsa_url": tsa,
        "wall_seconds": wall,
        "verdict": verdict,
        "ops_ratio_Q1_vs_Q0": ops_q1_q0,
        "arms": arm_summary,
        "hypotheses_holm_corrected": h,
        "raw_rows": rows,
    }
    (OUT_DIR / "RSI_SO3_RESULTS.json").write_text(json.dumps(doc, indent=2) + "\n")
    print(f"=== RSI-SO-3 VERDICT: {verdict} (Q1-Q0={h['H_L3_Q1_vs_Q0_solve']['mean']:+.4f}, ops_ratio={ops_q1_q0}x) ===", flush=True)


if __name__ == "__main__":
    run_so3_confirmatory(n_seeds=16)
