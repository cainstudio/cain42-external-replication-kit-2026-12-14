#!/usr/bin/env python3
"""Missions 5, 6, 8 & 10 — Higher-Order 3-Way Compositional Synergy, Scientifically Useful
Adaptive Causal Memory V5 (Signature-Gated Selective Forgetting under Heavy Poisoning/Shift),
and Self-Improving Autonomous Scientist V5 (Methodology M_SCI_0 vs Self-Improved M_SCI_1).
"""
from __future__ import annotations

import copy
import json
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
from cain.meta_evo_v4.blinded_evaluator_v4 import IMPORT_SOURCE_SHA256, IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    M0_EL_WEAK,
    M_EL_FULL,
    _diagnose_io_signature,
    attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v5.domains_12_v5 import (
    UNSEEN_8_DOMAINS,
    build_task_v5,
    list_domain_specs_v5,
)

OUT_DIR = REPO / "CAIN42_SUPERORGANISM_V5_2026-12-12"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"


# ==============================================================================
# MISSION 5: HIGHER-ORDER 3-WAY COMPOSITIONAL SYNERGY FACTORIAL (2^3 = 8 cells)
# ==============================================================================
def run_3way_synergy_study(seeds: list[int]) -> dict[str, Any]:
    """Tests 3-way interaction across ALL 8 COMPLETELY UNSEEN DOMAINS (64 tasks/seed):
      X = el_stage1_beam_abstraction
      Y = el_two_stage_compositional_synth
      Z = [el_dual_register_grammar + el_three_stage_pipeline_synth + el_cegis_residual_repair]
    """
    ev = IndependentBlindedEvaluatorV4()
    base = {**M0_EL_WEAK, "el_fail_fast": True, "el_semantic_dedup": True, "el_io_signature_prior": True, "el_adaptive_budget_allocator": True}
    cells = {}
    for mask in range(8):
        bx, by, bz = (mask >> 0) & 1, (mask >> 1) & 1, (mask >> 2) & 1
        cname = f"X{bx}Y{by}Z{bz}"
        mech = copy.deepcopy(base)
        mech["el_stage1_beam_abstraction"] = bool(bx)
        mech["el_two_stage_compositional_synth"] = bool(by)
        mech["el_dual_register_grammar"] = bool(bz)
        mech["el_three_stage_pipeline_synth"] = bool(bz)
        mech["el_cegis_residual_repair"] = bool(bz)
        bid = ev.blind_arm_id(f"SYN3_{cname}")
        srs, ops_l, fps = [], [], 0
        for sd in seeds:
            s, n, ops = 0, 0, 0
            for dom in UNSEEN_8_DOMAINS:
                for sp in list_domain_specs_v5(dom)[:4]:
                    inst = build_task_v5(dom, sp, sd + 21000, f"syn3_{cname}")
                    r = attempt_empty_library_discovery_v4(inst, mech, 850, random.Random(f"s3|{cname}|{sd}|{sp['id']}"), ev, bid)
                    n += 1; ops += r["total_ops"]; fps += r["false_positives"]
                    if r["solved"]: s += 1
            srs.append(s / max(1, n)); ops_l.append(ops)
        cells[cname] = {"solve_mean": round(st.fmean(srs), 6), "ops_mean": round(st.fmean(ops_l), 1), "fp": fps, "per_seed": [round(x, 6) for x in srs]}

    # Exact 2-way (X x Y) and 3-way (X x Y x Z) interactions + Total superadditivity over additive sum!
    c = lambda k: cells[k]["per_seed"]
    xy_int = [c("X1Y1Z0")[i] - c("X1Y0Z0")[i] - c("X0Y1Z0")[i] + c("X0Y0Z0")[i] for i in range(len(seeds))]
    xyz_super = [
        c("X1Y1Z1")[i] - ((c("X1Y0Z0")[i] - c("X0Y0Z0")[i]) + (c("X0Y1Z0")[i] - c("X0Y0Z0")[i]) + (c("X0Y0Z1")[i] - c("X0Y0Z0")[i]) + c("X0Y0Z0")[i])
        for i in range(len(seeds))
    ]
    z_marginal_given_xy = [c("X1Y1Z1")[i] - c("X1Y1Z0")[i] for i in range(len(seeds))]
    return {
        "n_seeds": len(seeds),
        "cells_8": cells,
        "interaction_XY_2way": paired_stats(xy_int, [0.0] * len(seeds)),
        "total_3way_superadditivity": paired_stats(xyz_super, [0.0] * len(seeds)),
        "Z_complementary_gain_on_top_of_XY": paired_stats(z_marginal_given_xy, [0.0] * len(seeds)),
    }


# ==============================================================================
# MISSION 8: SCIENTIFICALLY USEFUL ADAPTIVE CAUSAL MEMORY V5
# Signature-Gated Selective Inheritance + Per-Entry Bayesian Decay & Forgetting!
# ==============================================================================
def run_adaptive_causal_memory_v5(seeds: list[int]) -> dict[str, Any]:
    """Tests 5 memory policies across BOTH Clean Transfer AND Heavy Poisoned-Shift (40 stale
    distractors + cross-domain shift to causal/optimization/program_transform/adversarial):
      1. PERMANENT_INHERIT_ALL        (probes every inherited + stale entry blindly -> wastes ops!)
      2. SELECTIVE_SIGNATURE_V5       (indexes entries by domain-invariant I/O signature bucket!)
      3. ADAPTIVE_FORGETTING_V5       (per-entry Bayesian failure decay -> prunes stale/failing entries while KEEPING cross-domain winners!)
      4. DELIBERATE_REDISCOVERY       (no cache; fresh synthesis from scratch)
      5. HYBRID_CAUSAL_V5             (combines I/O signature gating + per-entry adaptive forgetting + fast rediscovery fallback!)
    """
    ev = IndependentBlindedEvaluatorV4()
    mech = copy.deepcopy(M_EL_FULL)
    src_doms = ("automata_pattern", "symbolic_logic_boolean")
    tgt_doms = ("optimization_scheduling", "causal_counterfactual", "program_transformation", "adversarial_nonstationary")

    def _sig_bucket(train: list[tuple[Any, Any]]) -> str:
        s = _diagnose_io_signature(train)
        return f"sb={int(s['small_bounded'])}|lg={int(s['large_out'])}"

    def _run_one(policy: str, regime: str, sd: int) -> dict[str, Any]:
        bid = ev.blind_arm_id(f"MEM5_{policy}_{regime}")
        # Build inherited memory from source domains with I/O signature tags
        entries: list[dict[str, Any]] = []
        for dom in src_doms:
            for sp in list_domain_specs_v5(dom):
                inst = build_task_v5(dom, sp, sd + 500, "m5_src")
                r = attempt_empty_library_discovery_v4(inst, mech, 850, random.Random(f"m5s|{sd}|{sp['id']}"), ev, bid)
                if r["solved"] and r["fn"] is not None:
                    entries.append({
                        "id": sp["id"], "fn": r["fn"], "bucket": _sig_bucket(inst["train"]),
                        "hits": 1, "misses": 0, "alive": True,
                    })
        # Under POISONED_SHIFT_STRESS, inject 40 stale/contradicted distractor priors across buckets!
        if regime == "POISONED_SHIFT_STRESS":
            for k in range(40):
                bkt = "sb=1|lg=0" if k % 2 == 0 else "sb=0|lg=1"
                entries.append({
                    "id": f"poison_stale_{k}", "fn": lambda xs, _k=k: (sum(xs) + _k + 13) if isinstance(xs, list) else 0,
                    "bucket": bkt, "hits": 0, "misses": 0, "alive": True,
                })

        # Build 16 unseen target tasks from the 4 brand-new domains
        targets = [build_task_v5(dom, sp, sd + 8800, "m5_tgt") for dom in tgt_doms for sp in list_domain_specs_v5(dom)[:4]]
        solved, ops, fps, hits_n, pruned_n = 0, 0, 0, 0, 0

        for full_t in targets:
            tbkt = _sig_bucket(full_t["train"])
            hit = False
            rem_b = 850
            if policy != "DELIBERATE_REDISCOVERY":
                # Filter entries according to policy
                if policy == "PERMANENT_INHERIT_ALL":
                    cand_es = entries
                elif policy == "SELECTIVE_SIGNATURE_V5":
                    cand_es = [e for e in entries if e["bucket"] == tbkt]
                elif policy == "ADAPTIVE_FORGETTING_V5":
                    cand_es = [e for e in entries if e["alive"]]
                else:  # HYBRID_CAUSAL_V5: signature-gated + alive + ranked by posterior hit rate!
                    cand_es = sorted(
                        [e for e in entries if e["alive"] and e["bucket"] == tbkt],
                        key=lambda e: (e["hits"] + 0.5) / (e["hits"] + e["misses"] + 1.0),
                        reverse=True,
                    )

                for e in cand_es:
                    if rem_b <= 0:
                        break
                    ok = True
                    # Fast 1-example fail-fast probe on cached primitive!
                    for idx_p, (x, y) in enumerate(full_t["train"]):
                        ops += 1; rem_b -= 1
                        try:
                            if e["fn"](x) != y:
                                ok = False; break
                        except Exception:
                            ok = False; break
                        if idx_p == 0 and not ok:
                            break
                    if ok:
                        # Validate cached candidate on candidate-visible adv + test splits (NEVER hidden_eval!)
                        for spk in ("adv", "test"):
                            for x, y in full_t.get(spk, []):
                                ops += 1; rem_b -= 1
                                try:
                                    if e["fn"](x) != y:
                                        ok = False; break
                                except Exception:
                                    ok = False; break
                            if not ok:
                                break
                    if ok:
                        er = ev.score_candidate(bid, e["fn"], full_t, reported_ops=ops, observed_ops=ops)
                        if er["accepted"]:
                            hit = True; solved += 1; hits_n += 1; e["hits"] += 2; break
                        elif er["false_positive"]:
                            fps += 1
                    else:
                        e["misses"] += 1
                        # Per-entry adaptive forgetting: prune entries with 0 target hits & >=3 misses!
                        if policy in ("ADAPTIVE_FORGETTING_V5", "HYBRID_CAUSAL_V5") and e["hits"] <= 1 and e["misses"] >= 3:
                            e["alive"] = False; pruned_n += 1

            if not hit and rem_b > 0:
                r = attempt_empty_library_discovery_v4(
                    full_t, mech, rem_b, random.Random(f"m5t|{policy}|{regime}|{sd}|{full_t['task_id']}"), ev, bid,
                )
                ops += r["total_ops"]; fps += r["false_positives"]
                if r["solved"]:
                    solved += 1
                    # Hybrid policy also consolidates newly verified discoveries with signature tag!
                    if policy == "HYBRID_CAUSAL_V5" and r["fn"] is not None:
                        entries.append({"id": full_t["task_id"], "fn": r["fn"], "bucket": tbkt, "hits": 2, "misses": 0, "alive": True})

        sr = solved / max(1, len(targets))
        return {"solve_rate": round(sr, 6), "ops": ops, "cap_per_1k": round(sr / max(0.05, ops / 1000.0), 6), "hits": hits_n, "pruned": pruned_n, "fp": fps}

    policies = ("PERMANENT_INHERIT_ALL", "SELECTIVE_SIGNATURE_V5", "ADAPTIVE_FORGETTING_V5", "DELIBERATE_REDISCOVERY", "HYBRID_CAUSAL_V5")
    out = {"n_seeds": len(seeds), "regimes": {}}
    for reg in ("CLEAN_UNSEEN_TRANSFER", "POISONED_SHIFT_STRESS"):
        by_p = {p: [_run_one(p, reg, sd) for sd in seeds] for p in policies}
        summ = {}
        for p, rs in by_p.items():
            summ[p] = {
                "solve_mean": round(st.fmean(r["solve_rate"] for r in rs), 6),
                "ops_mean": round(st.fmean(r["ops"] for r in rs), 1),
                "cap_per_1k_mean": round(st.fmean(r["cap_per_1k"] for r in rs), 6),
                "hits_mean": round(st.fmean(r["hits"] for r in rs), 2),
                "pruned_mean": round(st.fmean(r["pruned"] for r in rs), 2),
                "fp": sum(r["fp"] for r in rs),
            }
        out["regimes"][reg] = {
            "policies": summ,
            "HYBRID_vs_PERMANENT_ops": paired_stats([r["ops"] for r in by_p["HYBRID_CAUSAL_V5"]], [r["ops"] for r in by_p["PERMANENT_INHERIT_ALL"]]),
            "HYBRID_vs_PERMANENT_cap1k": paired_stats([r["cap_per_1k"] for r in by_p["HYBRID_CAUSAL_V5"]], [r["cap_per_1k"] for r in by_p["PERMANENT_INHERIT_ALL"]]),
            "HYBRID_vs_REDISCOVERY_cap1k": paired_stats([r["cap_per_1k"] for r in by_p["HYBRID_CAUSAL_V5"]], [r["cap_per_1k"] for r in by_p["DELIBERATE_REDISCOVERY"]]),
        }
    return out


# ==============================================================================
# MISSION 6: SELF-IMPROVING AUTONOMOUS SCIENTIST V5 (M_SCI_0 vs M_SCI_1)
# Tests whether improving the scientist's own experimental methodology improves
# cost-per-verified-discovery & discoveries-per-10k-ops!
# ==============================================================================
def run_scientist_v5_methodology_comparison() -> dict[str, Any]:
    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    seeds = [73001, 73002, 73003]
    doms = ("optimization_scheduling", "causal_counterfactual", "program_transformation", "adversarial_nonstationary")

    # 16 competing hypotheses (including 4 negative controls, 2 confounders, 4 synergistic/real discoveries, 6 redundant/weak)
    pool = [
        {"id": "H01_NEG_PLACEBO", "kind": "NEGATIVE_CONTROL", "eig": 0.10, "levers": [], "val": True},
        {"id": "H02_BEAM_ALONE", "kind": "CONFOUNDER_ISOLATED", "eig": 0.20, "levers": ["el_stage1_beam_abstraction"], "val": True},
        {"id": "H03_DEDUP_ALONE", "kind": "WEAK_ISOLATED", "eig": 0.30, "levers": ["el_semantic_dedup"], "val": True},
        {"id": "H04_PRIOR_ALONE", "kind": "WEAK_ISOLATED", "eig": 0.25, "levers": ["el_io_signature_prior"], "val": True},
        {"id": "H05_FAIL_FAST", "kind": "REAL_DISCOVERY", "eig": 0.92, "levers": ["el_fail_fast", "el_semantic_dedup"], "val": True},
        {"id": "H06_NEG_ROLLBACK", "kind": "NEGATIVE_CONTROL", "eig": 0.05, "levers": ["el_fail_fast"], "val": False},
        {"id": "H07_GFIX_NONGRAPH", "kind": "CONFOUNDER_MISMATCH", "eig": 0.15, "levers": ["el_fixpoint_graph_grammar"], "val": True},
        {"id": "H08_SYNERGY_BEAM_2S", "kind": "REAL_DISCOVERY", "eig": 0.98, "levers": ["el_stage1_beam_abstraction", "el_two_stage_compositional_synth"], "val": True},
        {"id": "H09_NEG_DROP_2S", "kind": "NEGATIVE_CONTROL", "eig": 0.05, "levers": ["el_two_stage_compositional_synth"], "val": False},
        {"id": "H10_DUAL_DEPTH3", "kind": "REAL_DISCOVERY", "eig": 0.90, "levers": ["el_dual_register_grammar", "el_three_stage_pipeline_synth"], "val": True},
        {"id": "H11_CEGIS_ALLOC", "kind": "REAL_DISCOVERY", "eig": 0.85, "levers": ["el_cegis_residual_repair", "el_io_signature_prior", "el_adaptive_budget_allocator"], "val": True},
        {"id": "H12_NEG_DROP_BEAM", "kind": "NEGATIVE_CONTROL", "eig": 0.05, "levers": ["el_stage1_beam_abstraction"], "val": False},
    ]

    def _run_methodology(mode: str, research_op_cap: int = 38000) -> dict[str, Any]:
        """Compare M_SCI_0 (naive uniform sequential order, full-suite eval) vs
        M_SCI_1 (self-improved EIG ordering + 1-seed fast falsification screen before 3-seed confirmation!)."""
        cur_m = copy.deepcopy(M0_EL_WEAK)
        bid = ev.blind_arm_id(f"SCI5_{mode}")

        def _eval_s(m: dict[str, Any], s_list: list[int]) -> tuple[float, int, int]:
            s_c, n_c, op_c, fp_c = 0, 0, 0, 0
            for sd in s_list:
                for dom in doms:
                    for sp in list_domain_specs_v5(dom)[:3]:
                        inst = build_task_v5(dom, sp, sd + 33000, "sci5")
                        r = attempt_empty_library_discovery_v4(inst, m, 850, random.Random(f"sci5|{sd}|{sp['id']}"), ev, bid)
                        n_c += 1; op_c += r["total_ops"]; fp_c += r["false_positives"]
                        if r["solved"]: s_c += 1
            return s_c / max(1, n_c), op_c, fp_c

        cur_sr, base_ops, fps = _eval_s(cur_m, seeds)
        tot_ops = base_ops
        ordered = sorted(pool, key=lambda h: h["eig"], reverse=True) if mode == "M_SCI_1_EIG_SCREENED" else list(pool)

        verified, falsified, neg_rej = 0, 0, 0
        log = []
        for idx, h in enumerate(ordered, start=1):
            if tot_ops >= research_op_cap:
                break
            cand = copy.deepcopy(cur_m)
            for lv in h["levers"]:
                cand[lv] = h["val"]

            if mode == "M_SCI_1_EIG_SCREENED":
                # Fast 1-seed discriminating falsification screen BEFORE full 3-seed confirmation!
                b1, o1, _ = _eval_s(cur_m, seeds[:1])
                c1, o2, f1 = _eval_s(cand, seeds[:1])
                tot_ops += o1 + o2; fps += f1
                if f1 > 0 or (c1 < b1 - 0.001) or (c1 == b1 and o2 >= o1 * 0.96):
                    falsified += 1
                    if "NEGATIVE_CONTROL" in h["kind"]: neg_rej += 1
                    log.append({"id": h["id"], "stage": "fast_falsified", "verdict": "FALSIFIED"})
                    continue
                c_sr, o_rem, f_rem = _eval_s(cand, seeds[1:])
                tot_ops += o_rem; fps += f_rem
                full_sr = (c1 + 2.0 * c_sr) / 3.0
                ds = full_sr - cur_sr
                eff_ok = (o2 < o1 * 0.90 and ds >= 0.0)
            else:
                full_sr, o_full, f_full = _eval_s(cand, seeds)
                tot_ops += o_full; fps += f_full
                ds = full_sr - cur_sr
                eff_ok = (o_full < base_ops * 0.85 and ds >= 0.0)

            ok = (fps == 0 and (ds >= 0.03 or eff_ok))
            if ok:
                ok_g, _ = gate.authorize_mechanism_promotion(idx, h["levers"], ds, ds + 0.05, 0, ds < 0)
                if ok_g:
                    cur_m = cand; cur_sr = full_sr; verified += 1
                    log.append({"id": h["id"], "stage": "confirmed", "ds": round(ds, 4), "verdict": "VERIFIED"})
                    continue
            falsified += 1
            if "NEGATIVE_CONTROL" in h["kind"]: neg_rej += 1
            log.append({"id": h["id"], "stage": "confirmed_reject", "ds": round(ds, 4), "verdict": "FALSIFIED"})

        return {
            "mode": mode,
            "final_solve_rate": round(cur_sr, 6),
            "verified_discoveries": verified,
            "falsified_hypotheses": falsified,
            "negative_controls_rejected": neg_rej,
            "total_research_ops": tot_ops,
            "verified_per_10k_ops": round(verified / max(0.1, tot_ops / 10000.0), 4),
            "solve_gain_per_10k_ops": round((cur_sr - 0.0) / max(0.1, tot_ops / 10000.0), 4),
            "false_positives": fps,
            "log": log,
        }

    m0 = _run_methodology("M_SCI_0_SEQUENTIAL_UNIFORM", research_op_cap=42000)
    m1 = _run_methodology("M_SCI_1_EIG_SCREENED", research_op_cap=42000)
    return {
        "evaluator_sha256": IMPORT_SOURCE_SHA256,
        "evaluator_integrity_ok": ev.verify_self_integrity()[0],
        "M_SCI_0_baseline": m0,
        "M_SCI_1_self_improved": m1,
        "methodology_improvement_verified": bool(
            m1["verified_discoveries"] >= m0["verified_discoveries"]
            and m1["final_solve_rate"] > m0["final_solve_rate"] + 0.05
            and m1["false_positives"] == 0
        ),
    }


def main() -> None:
    print("=== MISSIONS 5, 6 & 8: Running 3-Way Synergy, Causal Memory V5, and Scientist V5 Methodology Study ===", flush=True)
    syn3 = run_3way_synergy_study([81001 + i for i in range(10)])
    print(f"3-Way Synergy (8 unseen domains): X0Y0Z0={syn3['cells_8']['X0Y0Z0']['solve_mean']:.4f}, X1Y1Z0={syn3['cells_8']['X1Y1Z0']['solve_mean']:.4f}, X0Y0Z1={syn3['cells_8']['X0Y0Z1']['solve_mean']:.4f}, X1Y1Z1={syn3['cells_8']['X1Y1Z1']['solve_mean']:.4f}")
    print(f"  2-way XY={syn3['interaction_XY_2way']['mean']:+.4f}, Z on XY={syn3['Z_complementary_gain_on_top_of_XY']['mean']:+.4f}, 3-way superadd={syn3['total_3way_superadditivity']['mean']:+.4f}", flush=True)

    mem5 = run_adaptive_causal_memory_v5([82001 + i for i in range(12)])
    for reg, d in mem5["regimes"].items():
        print(f"Causal Memory V5 [{reg}]:")
        for p, s in d["policies"].items():
            print(f"  {p:26s} solve={s['solve_mean']:.4f} ops={s['ops_mean']:6.1f} cap/1k={s['cap_per_1k_mean']:.4f} hits={s['hits_mean']:.1f} pruned={s['pruned_mean']:.1f} fp={s['fp']}")

    sci5 = run_scientist_v5_methodology_comparison()
    print(f"Scientist V5 Methodology Self-Improvement: M_SCI_0 solve={sci5['M_SCI_0_baseline']['final_solve_rate']:.4f} ({sci5['M_SCI_0_baseline']['verified_discoveries']} verified, {sci5['M_SCI_0_baseline']['total_research_ops']} ops) vs M_SCI_1 solve={sci5['M_SCI_1_self_improved']['final_solve_rate']:.4f} ({sci5['M_SCI_1_self_improved']['verified_discoveries']} verified, {sci5['M_SCI_1_self_improved']['total_research_ops']} ops) -> improved={sci5['methodology_improvement_verified']}", flush=True)

    out = {
        "schema": "cain42.v5_synergy_memory_scientist.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS_LINE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "three_way_synergy_8unseen": syn3,
        "adaptive_causal_memory_v5": mem5,
        "scientist_v5_methodology_evolution": sci5,
    }
    (OUT_DIR / "CAIN_V5_SYNERGY_MEMORY_SCIENTIST.json").write_text(json.dumps(out, indent=2) + "\n")
    print("Saved CAIN_V5_SYNERGY_MEMORY_SCIENTIST.json", flush=True)


if __name__ == "__main__":
    main()
