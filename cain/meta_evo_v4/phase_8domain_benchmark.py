#!/usr/bin/env python3
"""Front 4 & Gate F — Expanded 8-Domain Unseen Multi-Modality Transfer Benchmark.

Evaluates 5 arms across ALL 8 structurally diverse domains (72 tasks/seed):
  - 3 Training Domains: algebraic, graph, sequential
  - 5 COMPLETELY UNSEEN HELD-OUT DOMAINS:
      4. dynamic
      5. automata_pattern
      6. symbolic_logic_boolean
      7. physics_conservation_ode
      8. information_theory_coding

Every task is scored through IndependentBlindedEvaluatorV4 on its strictly hidden
`hidden_eval` split. Evolved mechanism `M_v4_evolved` is evolved strictly on Training
Domains ONLY (ZERO exposure to the 5 unseen domains!) and frozen before evaluation.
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
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon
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
    run_q_architecture_step,
)

OUT_DIR = REPO / "CAIN42_SUPERORGANISM_V4_2026-12-12"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

D8_ARMS = (
    "FULL_EVOLVED_V4_TRAIN_ONLY",
    "FROZEN_M0_V4",
    "HUMAN_HEURISTIC_EL",
    "COMPUTE_MATCHED_NONREC_V4",
    "RANDOM_SEARCH_V4",
)

# Human-designed heuristic subset (fail-fast + dedup + I/O prior, without autonomous compositional/grammar evolution)
HUMAN_HEURISTIC_MECH = {
    **M0_EL_WEAK,
    "el_fail_fast": True,
    "el_semantic_dedup": True,
    "el_io_signature_prior": True,
    "el_two_stage_compositional_synth": True,
}


def run_d8_arm_seed(args: tuple[str, int]) -> dict[str, Any]:
    arm, seed = args
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(arm)
    gate = GovernanceGate()
    task_budget = 1100 if arm == "COMPUTE_MATCHED_NONREC_V4" else 850

    if arm == "FULL_EVOLVED_V4_TRAIN_ONLY":
        # Evolve M strictly on TRAIN_3_DOMAINS ONLY (ZERO contact with the 5 unseen domains!)
        cur_m = copy.deepcopy(M0_EL_WEAK)
        q_arch = {
            "name": "Q_TRAIN_ONLY",
            "screen_k": 2,
            "max_arity": 3,
            "failure_targeting": True,
            "synergy_pairing": True,
            "cumulative_refine": True,
            "ucb_exploration": True,
            "interleaved_screen": True,
            "adaptive_cand_cap": 14,
        }
        fstats: dict[str, list[float]] = {}
        for g in range(1, 5):
            probes = draw_el_probes(seed, g, TRAIN_3_DOMAINS, n_probes=8, tag="d8_train_only")
            rec = run_q_architecture_step(
                q_arch, cur_m, probes, 850, 5600, seed, g,
                random.Random(f"d8|tr|{seed}|g{g}"), gate=gate, evaluator=ev, blind_id=bid, fam_stats=fstats,
            )
            if rec["adopted"] is not None:
                cur_m = rec["adopted"]
        mech = cur_m
    elif arm == "FROZEN_M0_V4":
        mech = copy.deepcopy(M0_EL_WEAK)
    elif arm == "HUMAN_HEURISTIC_EL":
        mech = copy.deepcopy(HUMAN_HEURISTIC_MECH)
    elif arm == "COMPUTE_MATCHED_NONREC_V4":
        mech = copy.deepcopy(HUMAN_HEURISTIC_MECH)
    else:
        rr = random.Random(f"d8|rand|{seed}")
        mech = {k: rr.choice([True, False]) for k in EL_LEVER_CATALOG}

    per_dom: dict[str, dict[str, Any]] = {}
    tot_s, tot_n, tot_ops, tot_fp = 0, 0, 0, 0
    unseen_s, unseen_n = 0, 0
    for dom in ALL_8_DOMAINS:
        ds, dn, dops, dfp = 0, 0, 0, 0
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 520000, "d8_eval")
            r = attempt_empty_library_discovery_v4(
                inst, mech, task_budget,
                random.Random(f"d8|ev|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            dops += r["total_ops"]; dfp += r["false_positives"]
            ok = r["solved"]
            if not ok and arm == "COMPUTE_MATCHED_NONREC_V4":
                for ri in range(2):
                    r2 = attempt_empty_library_discovery_v4(
                        inst, mech, task_budget,
                        random.Random(f"d8|evre{ri}|{seed}|{dom}|{sp['id']}"),
                        evaluator=ev, blind_id=bid,
                    )
                    dops += r2["total_ops"]; dfp += r2["false_positives"]
                    if r2["solved"]:
                        ok = True; break
            dn += 1
            if ok:
                ds += 1
        per_dom[dom] = {"solve": round(ds / max(1, dn), 6), "ops": dops, "fp": dfp}
        tot_s += ds; tot_n += dn; tot_ops += dops; tot_fp += dfp
        if dom in UNSEEN_5_DOMAINS:
            unseen_s += ds; unseen_n += dn

    return {
        "arm": arm,
        "seed": seed,
        "mean_8domain_solve": round(tot_s / max(1, tot_n), 6),
        "mean_unseen_5domain_solve": round(unseen_s / max(1, unseen_n), 6),
        "eval_ops": tot_ops,
        "false_positives": tot_fp,
        "levers_on": sum(1 for v in mech.values() if v),
        "per_domain": per_dom,
    }


def main(n_seeds: int = 16) -> None:
    print(f"=== FRONT 4 & GATE F: Running 8-Domain Unseen Transfer Benchmark ({n_seeds} fresh drand seeds x 5 arms x 72 tasks) ===", flush=True)
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 930000
        if s not in seeds:
            seeds.append(s)
        i += 1

    jobs = [(a, sd) for a in D8_ARMS for sd in seeds]
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=10) as pool:
        rows = pool.map(run_d8_arm_seed, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r

    arms_out = {}
    for a in D8_ARMS:
        rs = [by[a][s] for s in seeds]
        pd = {}
        for dom in ALL_8_DOMAINS:
            pd[dom] = {
                "solve_mean": round(st.fmean(r["per_domain"][dom]["solve"] for r in rs), 6),
                "ops_mean": round(st.fmean(r["per_domain"][dom]["ops"] for r in rs), 1),
                "fp": sum(r["per_domain"][dom]["fp"] for r in rs),
            }
        arms_out[a] = {
            "n": n_seeds,
            "mean_8domain_solve": round(st.fmean(r["mean_8domain_solve"] for r in rs), 6),
            "mean_unseen_5domain_solve": round(st.fmean(r["mean_unseen_5domain_solve"] for r in rs), 6),
            "eval_ops_mean": round(st.fmean(r["eval_ops"] for r in rs), 1),
            "levers_on_mean": round(st.fmean(r["levers_on"] for r in rs), 2),
            "false_positives": sum(r["false_positives"] for r in rs),
            "per_domain": pd,
        }
        print(f"  {a:26s} 8dom={arms_out[a]['mean_8domain_solve']:.4f} unseen5={arms_out[a]['mean_unseen_5domain_solve']:.4f} ops={arms_out[a]['eval_ops_mean']:7.0f} fp={arms_out[a]['false_positives']}", flush=True)

    # Paired comparisons & explicit negative-transfer checks across all 5 unseen domains
    cmps = {}
    for ctrl in ("FROZEN_M0_V4", "HUMAN_HEURISTIC_EL", "COMPUTE_MATCHED_NONREC_V4", "RANDOM_SEARCH_V4"):
        cmps[f"FULL_vs_{ctrl}"] = {
            "mean_8dom": paired_stats([by["FULL_EVOLVED_V4_TRAIN_ONLY"][s]["mean_8domain_solve"] for s in seeds], [by[ctrl][s]["mean_8domain_solve"] for s in seeds]),
            "unseen_5dom": paired_stats([by["FULL_EVOLVED_V4_TRAIN_ONLY"][s]["mean_unseen_5domain_solve"] for s in seeds], [by[ctrl][s]["mean_unseen_5domain_solve"] for s in seeds]),
            "ops_ratio": round(arms_out["FULL_EVOLVED_V4_TRAIN_ONLY"]["eval_ops_mean"] / max(1.0, arms_out[ctrl]["eval_ops_mean"]), 4),
        }
    neg_transfer = {}
    for dom in UNSEEN_5_DOMAINS:
        st_d = paired_stats(
            [by["FULL_EVOLVED_V4_TRAIN_ONLY"][s]["per_domain"][dom]["solve"] for s in seeds],
            [by["FROZEN_M0_V4"][s]["per_domain"][dom]["solve"] for s in seeds],
        )
        neg_transfer[dom] = {"diff_vs_M0": st_d["mean"], "ci95_t": st_d["ci95_t"], "negative_transfer": bool(st_d["mean"] < -0.01)}

    out = {
        "schema": "cain42.eight_domain_transfer_v4.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "wall_seconds": wall,
        "randomness_beacon": dr,
        "seeds": seeds,
        "domains_all_8": list(ALL_8_DOMAINS),
        "domains_unseen_5": list(UNSEEN_5_DOMAINS),
        "arms": arms_out,
        "comparisons": cmps,
        "unseen_domain_negative_transfer_audit": neg_transfer,
        "raw_rows": rows,
    }
    (OUT_DIR / "CAIN_EIGHT_DOMAIN_TRANSFER_V4.json").write_text(json.dumps(out, indent=2) + "\n")
    print("Saved CAIN_EIGHT_DOMAIN_TRANSFER_V4.json", flush=True)


if __name__ == "__main__":
    main(16)
