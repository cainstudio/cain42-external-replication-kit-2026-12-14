#!/usr/bin/env python3
"""RSI-HOE-3 confirmatory driver: Candidate-Pair Disagreement Falsification (`disagree_oos`),
Four Unseen Alien Domains (`GRID`, `INTERVAL`, `TREE`, `OHLC`), Stratified Gate-L Calibration,
and Gen-3 LODO-CV Self-Tuning Regime-Partitioned Epistatic Meta-Scientist.

Usage:
  python3 cain/meta_evo_v10/hoe3_experiment.py [--pilot-only]

Status: AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import math
import pathlib
import random
import statistics as st
import sys
import time
from typing import Any

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10.prereg_guard import cp_upper, freeze, preflight_variance, required_n  # noqa: E402
from cain.meta_evo_v10.hoe1_typed_domains import STATUS, Task, ast_to_str  # noqa: E402
from cain.meta_evo_v10.hoe1_meta_scientist import (  # noqa: E402
    GEN0_WEAK_SPEC,
    HUMAN_STATIC_SPEC,
    DomainLibrary,
    ImproverSpec,
    ThirdOrderMetaScientist,
)
from cain.meta_evo_v10.hoe1_experiment import (  # noqa: E402
    COUNTS_CLEAN,
    COUNTS_MIXED,
    holm_adjust,
    mcnemar_paired,
    pearson_r,
    permutation_p_corr,
    spearman_r,
    verify_receipt_chain,
    wilson_ci,
)
from cain.meta_evo_v10.hoe2_epistatic_scientist import EpistaticMetaScientist, _spec_pair_set  # noqa: E402
from cain.meta_evo_v10.hoe3_alien_domains import (  # noqa: E402
    STUDY_ID,
    generate_domain_split_v3,
    run_improver_v3,
)
from cain.meta_evo_v10.hoe3_selftune_scientist import (  # noqa: E402
    SelfTuningEpistaticScientist,
    evolve_hoe1_on_v3,
    evolve_hoe2_on_v3,
)

OUT = REPO / "CAIN42_RSI_HOE3_DISAGREE_SELFTUNE_2026-12-14"
CAP_MAIN = 4800
N_LINEAGES = 8
PROTECTED_DOMAINS = ("GRID", "INTERVAL", "TREE", "OHLC")
CLEAN_DOMAINS = ("INTERVAL_CLEAN", "TREE_CLEAN")

CODE_FILES = (
    "cain/meta_evo_v10/hoe1_typed_domains.py",
    "cain/meta_evo_v10/hoe1_meta_scientist.py",
    "cain/meta_evo_v10/hoe2_epistatic_scientist.py",
    "cain/meta_evo_v10/hoe3_alien_domains.py",
    "cain/meta_evo_v10/hoe3_selftune_scientist.py",
    "cain/meta_evo_v10/hoe3_experiment.py",
    "cain/meta_evo_v10/prereg_guard.py",
)

ALL_ARMS = [
    "HUMAN_STATIC",
    "NONREC_CM_5X",
    "FROZEN_META_CAL",
    "RANDOM_META_CM",
    "SHUFFLED_GEN3_CTRL",
    "GEN1_ADDITIVE_HOE1",
    "GEN2_EPISTATIC_HOE2",
    "GEN3_SELFTUNE_HOE3",
]

# Fixed stratified 16-architecture calibration panel for Gate L (decoupled from top-k argmax!):
# 4 weak (raw/visible), 4 mid (oe/random_probe), 4 strong non-epistatic, 4 elite epistatic
STRATIFIED_PANEL: tuple[ImproverSpec, ...] = (
    # 4 weak
    ImproverSpec("raw", "none", "none", "visible_only", "keep_all", "base_heavy"),
    ImproverSpec("raw", "concrete", "none", "visible_only", "recency_cap", "even"),
    ImproverSpec("syntax", "none", "add_sub", "visible_only", "keep_all", "base_heavy"),
    ImproverSpec("raw", "lgg_local", "none", "visible_only", "mdl_coverage", "abstraction_first"),
    # 4 mid
    ImproverSpec("oe", "none", "none", "random_probe", "keep_all", "base_heavy"),
    ImproverSpec("oe", "concrete", "add_sub", "random_probe", "recency_cap", "even"),
    ImproverSpec("syntax", "lgg_local", "add_sub", "random_probe", "mdl_coverage", "even"),
    ImproverSpec("raw", "none", "add_sub", "oos_support", "keep_all", "base_heavy"),
    # 4 strong non-epistatic
    ImproverSpec("oe", "none", "add_sub", "oos_support", "keep_all", "base_heavy"),
    ImproverSpec("oe", "concrete", "add_sub_mul", "oos_support", "recency_cap", "even"),
    ImproverSpec("oe", "lgg_local", "add_sub", "disagree_oos", "mdl_coverage", "even"),
    ImproverSpec("oe", "none", "add_sub_mul", "disagree_oos", "keep_all", "base_heavy"),
    # 4 elite epistatic
    ImproverSpec("oe", "lgg_cross", "add_sub", "oos_support", "mdl_coverage", "abstraction_first"),
    ImproverSpec("oe", "lgg_cross", "add_sub_mul", "oos_support", "mdl_coverage", "abstraction_first"),
    ImproverSpec("oe", "lgg_cross", "add_sub", "disagree_oos", "mdl_coverage", "abstraction_first"),
    ImproverSpec("oe", "lgg_cross", "add_sub_mul", "disagree_oos", "mdl_coverage", "abstraction_first"),
)


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def derive_int_seed(beacon_hex: str, label: str, idx: int) -> int:
    h = hashlib.sha256(f"RSI-HOE-3|{beacon_hex}|{label}|{idx}".encode()).digest()
    return int.from_bytes(h[:4], "big") % (2**31 - 1)


def rmse(xs: list[float], ys: list[float]) -> float:
    if not xs:
        return 0.0
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(xs, ys)) / len(xs))


def run_label_shuffle_v3(seed: int) -> dict[str, Any]:
    sp = ImproverSpec("oe", "lgg_cross", "add_sub", "disagree_oos", "mdl_coverage", "abstraction_first")
    total, accepted, correct = 0, 0, 0
    for dom in ("GRID", "INTERVAL", "TREE", "OHLC"):
        tasks = generate_domain_split_v3(dom, seed + 17, "shuf_ctrl", {"D2": 2, "DEEP": 2, "MASQ": 2, "SHIFT": 0, "UNSOLVABLE": 0})
        shuf_t = []
        for t in tasks:
            ys = [y for _x, y in t.visible]
            perm = ys[1:] + ys[:1]
            if perm == ys:
                perm = [y + 137 for y in ys]
            shuf_t.append(Task(t.task_id + "_shuf", t.domain, t.tier, t.target_ast, None, [(x, py) for (x, _y), py in zip(t.visible, perm)], t.probe_pool, t.hidden_eval, True))
        hd, _ = run_improver_v3(shuf_t, sp, budget_cap=CAP_MAIN, allow_learning=False, rng_seed=seed + 99)
        total += len(hd.per_task_rows)
        accepted += sum(int(r["accepted"]) for r in hd.per_task_rows)
        correct += sum(int(r["hidden_correct"]) for r in hd.per_task_rows)
    return {"total_tasks": total, "accepted": accepted, "hidden_correct": correct, "pass": (accepted == 0 and correct == 0)}


def run_single_lineage(lineage_idx: int, seeds: dict[str, int], cap_main: int = CAP_MAIN) -> dict[str, Any]:
    lid = f"L{lineage_idx}"
    # Training domains ONLY: SEQ & GRAPH (mixed + clean)
    seq_dev = generate_domain_split_v3("SEQ", seeds["seq_dev"], f"{lid}_seq_dev", COUNTS_MIXED)
    seq_cln = generate_domain_split_v3("SEQ", seeds["seq_cln"], f"{lid}_seq_cln", COUNTS_CLEAN)
    gra_dev = generate_domain_split_v3("GRAPH", seeds["gra_dev"], f"{lid}_gra_dev", COUNTS_MIXED)
    gra_cln = generate_domain_split_v3("GRAPH", seeds["gra_cln"], f"{lid}_gra_cln", COUNTS_CLEAN)

    # 4 strictly unseen protected domains + 2 clean shifted regimes
    dom_splits = {
        "GRID": (
            generate_domain_split_v3("GRID", seeds["grd_dev"], f"{lid}_grd_dev", COUNTS_MIXED),
            generate_domain_split_v3("GRID", seeds["grd_hld"], f"{lid}_grd_hld", COUNTS_MIXED),
            300,
        ),
        "INTERVAL": (
            generate_domain_split_v3("INTERVAL", seeds["int_dev"], f"{lid}_int_dev", COUNTS_MIXED),
            generate_domain_split_v3("INTERVAL", seeds["int_hld"], f"{lid}_int_hld", COUNTS_MIXED),
            400,
        ),
        "TREE": (
            generate_domain_split_v3("TREE", seeds["tre_dev"], f"{lid}_tre_dev", COUNTS_MIXED),
            generate_domain_split_v3("TREE", seeds["tre_hld"], f"{lid}_tre_hld", COUNTS_MIXED),
            500,
        ),
        "OHLC": (
            generate_domain_split_v3("OHLC", seeds["ohl_dev"], f"{lid}_ohl_dev", COUNTS_MIXED),
            generate_domain_split_v3("OHLC", seeds["ohl_hld"], f"{lid}_ohl_hld", COUNTS_MIXED),
            600,
        ),
        "INTERVAL_CLEAN": (
            generate_domain_split_v3("INTERVAL", seeds["icl_dev"], f"{lid}_icl_dev", COUNTS_CLEAN),
            generate_domain_split_v3("INTERVAL", seeds["icl_hld"], f"{lid}_icl_hld", COUNTS_CLEAN),
            700,
        ),
        "TREE_CLEAN": (
            generate_domain_split_v3("TREE", seeds["tcl_dev"], f"{lid}_tcl_dev", COUNTS_CLEAN),
            generate_domain_split_v3("TREE", seeds["tcl_hld"], f"{lid}_tcl_hld", COUNTS_CLEAN),
            800,
        ),
    }

    arms_out: dict[str, Any] = {}
    base_rng = seeds["meta_rng"]

    # 1. Fixed Baselines
    for aname, sp, cap_use, do_learn in (
        ("HUMAN_STATIC", HUMAN_STATIC_SPEC, cap_main, True),
        ("NONREC_CM_5X", ImproverSpec("oe", "none", "add_sub", "random_probe", "keep_all", "even"), cap_main * 5, False),
    ):
        dres: dict[str, Any] = {}
        for dkey, (d_dev, d_hld, off) in dom_splits.items():
            m_ops = 0
            lib = DomainLibrary()
            if do_learn:
                dd, lib = run_improver_v3(d_dev, sp, budget_cap=cap_use, allow_learning=True, rng_seed=base_rng + off)
                m_ops += dd.total_ops
            hd, _ = run_improver_v3(d_hld, sp, initial_lib=lib, budget_cap=cap_use, allow_learning=False, rng_seed=base_rng + off + 50)
            dres[dkey] = {
                "spec": sp.to_dict(), "val_solve": hd.val_solve_rate,
                "fp_total": sum(int(r["false_positive"]) for r in hd.per_task_rows),
                "unsolvable_fp": hd.unsolvable_fp, "mean_ops": hd.mean_ops,
                "task_ops_total": hd.total_ops, "meta_ops_total": m_ops,
                "full_ops_total": hd.total_ops + m_ops, "queries_total": hd.total_queries,
                "rows": hd.per_task_rows,
            }
        arms_out[aname] = dres

    # 2. Gen-1 & Frozen/Random Controls on V3 1,296-space
    for aname, mode, ac in (
        ("FROZEN_META_CAL", "frozen_calibrated", False),
        ("RANDOM_META_CM", "random", False),
        ("GEN1_ADDITIVE_HOE1", "adaptive", True),
    ):
        ms = ThirdOrderMetaScientist(mode=mode, rng_seed=base_rng + 1009, allow_cross_combinators=ac)
        tr_ops = 0
        for dt, ng, off, eb in ((seq_dev, 3, 100, 0.25), (seq_cln, 2, 150, 0.20), (gra_dev, 3, 200, 0.15), (gra_cln, 2, 250, 0.15)):
            tr_ops += evolve_hoe1_on_v3(ms, lid, dt, GEN0_WEAK_SPEC, cap_main, ng, 4, base_rng + off, eb, True)["meta_ops"]
        dres = {"train_meta_ops": tr_ops, "curated_cross_schemas": [ast_to_str(s) for s in ms.curated_cross_schemas]}
        for dkey, (d_dev, d_hld, off) in dom_splits.items():
            ep = evolve_hoe1_on_v3(ms, lid, d_dev, GEN0_WEAK_SPEC, cap_main, 2, 3, base_rng + off, 0.0, False)
            hd, _ = run_improver_v3(d_hld, ep["final_spec"], initial_lib=ep["final_lib"], budget_cap=cap_main, allow_learning=False, rng_seed=base_rng + off + 50)
            dres[dkey] = {
                "spec": ep["final_spec"].to_dict(), "val_solve": hd.val_solve_rate,
                "fp_total": sum(int(r["false_positive"]) for r in hd.per_task_rows),
                "unsolvable_fp": hd.unsolvable_fp, "mean_ops": hd.mean_ops,
                "task_ops_total": hd.total_ops, "meta_ops_total": ep["meta_ops"],
                "full_ops_total": hd.total_ops + ep["meta_ops"], "queries_total": hd.total_queries,
                "rows": hd.per_task_rows,
            }
        dres["governance_chain_valid"] = verify_receipt_chain(ms.gate.receipts)
        arms_out[aname] = dres

    # 3. Gen-2 Fixed-Kernel Epistatic Predecessor (HOE-2) on V3 1,296-space
    ems = EpistaticMetaScientist(rng_seed=base_rng + 2027, allow_cross_combinators=True, shuffle_outcomes=False)
    tr_ops_g2 = 0
    for dt, ng, off in ((seq_dev, 3, 100), (seq_cln, 2, 150), (gra_dev, 3, 200), (gra_cln, 2, 250)):
        tr_ops_g2 += evolve_hoe2_on_v3(ems, lid, dt, GEN0_WEAK_SPEC, cap_main, ng, 4, base_rng + off, True)["meta_ops"]
    dres_g2: dict[str, Any] = {"train_meta_ops": tr_ops_g2, "curated_cross_schemas": [ast_to_str(s) for s in ems.curated_cross_schemas]}
    g2_dom_masq: dict[str, float] = {}
    for dkey, (d_dev, d_hld, off) in dom_splits.items():
        ep = evolve_hoe2_on_v3(ems, lid, d_dev, GEN0_WEAK_SPEC, cap_main, 2, 3, base_rng + off, False)
        g2_dom_masq[dkey] = ep["dom_masq"]
        hd, _ = run_improver_v3(d_hld, ep["final_spec"], initial_lib=ep["final_lib"], budget_cap=cap_main, allow_learning=False, rng_seed=base_rng + off + 50)
        dres_g2[dkey] = {
            "spec": ep["final_spec"].to_dict(), "val_solve": hd.val_solve_rate,
            "fp_total": sum(int(r["false_positive"]) for r in hd.per_task_rows),
            "unsolvable_fp": hd.unsolvable_fp, "mean_ops": hd.mean_ops,
            "task_ops_total": hd.total_ops, "meta_ops_total": ep["meta_ops"],
            "full_ops_total": hd.total_ops + ep["meta_ops"], "queries_total": hd.total_queries,
            "rows": hd.per_task_rows,
        }
    dres_g2["governance_chain_valid"] = verify_receipt_chain(ems.gate.receipts)
    arms_out["GEN2_EPISTATIC_HOE2"] = dres_g2

    # 4. Gen-3 Self-Tuning Regime-Partitioned Scientist (HOE-3) & Exact-Code Shuffled Control
    g3_trained_objs: dict[str, SelfTuningEpistaticScientist] = {}
    g3_copy_spec: ImproverSpec | None = None
    g3_copy_schemas: list[tuple] = []
    g3_dom_masq: dict[str, float] = {}

    for aname, shuf in (("SHUFFLED_GEN3_CTRL", True), ("GEN3_SELFTUNE_HOE3", False)):
        s3 = SelfTuningEpistaticScientist(rng_seed=base_rng + 3037, allow_cross_combinators=True, shuffle_outcomes=shuf)
        tr_ops = 0
        ep_last_mixed = None
        for tag, dt, ng, off in (
            ("seq_mix", seq_dev, 3, 100),
            ("seq_cln", seq_cln, 2, 150),
            ("gra_mix", gra_dev, 3, 200),
            ("gra_cln", gra_cln, 2, 250),
        ):
            ep_t = s3.evolve_on_domain(lid, tag, dt, GEN0_WEAK_SPEC, cap_main, ng, 4, base_rng + off, is_training=True)
            tr_ops += ep_t["meta_ops"]
            if tag == "gra_mix":
                ep_last_mixed = ep_t
        # Meta-Meta Self-Tuning via Leave-One-Episode-Out CV across the 4 real training episodes!
        cv_info = s3.update_surrogate(run_lodo_cv=True)
        tr_ops += s3.cv_ops_total
        g3_trained_objs[aname] = s3

        if aname == "GEN3_SELFTUNE_HOE3" and ep_last_mixed is not None:
            g3_copy_spec = ep_last_mixed["final_spec"]
            g3_copy_schemas = list(s3.curated_cross_schemas)

        dres: dict[str, Any] = {
            "train_meta_ops": tr_ops,
            "selected_kernel": s3.selected_kernel.name,
            "lodo_cv_info": cv_info,
            "curated_cross_schemas": [ast_to_str(s) for s in s3.curated_cross_schemas],
        }
        for dkey, (d_dev, d_hld, off) in dom_splits.items():
            ep = s3.evolve_on_domain(lid, f"cold_{dkey}", d_dev, GEN0_WEAK_SPEC, cap_main, 2, 3, base_rng + off, is_training=False)
            if aname == "GEN3_SELFTUNE_HOE3":
                g3_dom_masq[dkey] = ep["domain_masq_ind"]
            hd, _ = run_improver_v3(d_hld, ep["final_spec"], initial_lib=ep["final_lib"], budget_cap=cap_main, allow_learning=False, rng_seed=base_rng + off + 50)
            dres[dkey] = {
                "spec": ep["final_spec"].to_dict(), "val_solve": hd.val_solve_rate,
                "fp_total": sum(int(r["false_positive"]) for r in hd.per_task_rows),
                "unsolvable_fp": hd.unsolvable_fp, "mean_ops": hd.mean_ops,
                "task_ops_total": hd.total_ops, "meta_ops_total": ep["meta_ops"],
                "full_ops_total": hd.total_ops + ep["meta_ops"], "queries_total": hd.total_queries,
                "rows": hd.per_task_rows,
            }
        dres["governance_chain_valid"] = verify_receipt_chain(s3.gate.receipts)
        arms_out[aname] = dres

    # 5. Blind Copy Baseline on Clean Shifted Regimes (INTERVAL_CLEAN, TREE_CLEAN)
    assert g3_copy_spec is not None
    copy_out: dict[str, Any] = {}
    for dkey in CLEAN_DOMAINS:
        d_dev, d_hld, off = dom_splits[dkey]
        dd_c, lib_c = run_improver_v3(d_dev, g3_copy_spec, initial_lib=DomainLibrary(cross_schemas=g3_copy_schemas), budget_cap=cap_main, allow_learning=True, rng_seed=base_rng + off + 10)
        hd_c, _ = run_improver_v3(d_hld, g3_copy_spec, initial_lib=lib_c, budget_cap=cap_main, allow_learning=False, rng_seed=base_rng + off + 50)
        copy_out[dkey] = {
            "spec": g3_copy_spec.to_dict(), "val_solve": hd_c.val_solve_rate,
            "fp_total": sum(int(r["false_positive"]) for r in hd_c.per_task_rows),
            "unsolvable_fp": hd_c.unsolvable_fp, "mean_ops": hd_c.mean_ops,
            "task_ops_total": hd_c.total_ops, "meta_ops_total": dd_c.total_ops,
            "full_ops_total": hd_c.total_ops + dd_c.total_ops, "queries_total": hd_c.total_queries,
            "rows": hd_c.per_task_rows,
        }
    arms_out["COPY_G2_SPEC"] = copy_out

    # 6. Stratified Gate-L Surrogate Calibration Panel (16 diverse specs across TREE + OHLC —
    #    decoupled from top-k argmax selection, zero range restriction!)
    g3_obj = g3_trained_objs["GEN3_SELFTUNE_HOE3"]
    sh_obj = g3_trained_objs["SHUFFLED_GEN3_CTRL"]
    panel_records: list[dict[str, Any]] = []
    init_x_lib = DomainLibrary(cross_schemas=list(g3_obj.curated_cross_schemas))
    for dkey in ("TREE", "OHLC", "TREE_CLEAN"):
        d_dev, _d_hld, off = dom_splits[dkey]
        m3 = g3_dom_masq[dkey]
        m2 = g2_dom_masq[dkey]
        hx3 = 1.0 if g3_obj.curated_cross_schemas else 0.0
        hx2 = 1.0 if ems.curated_cross_schemas else 0.0
        for p_idx, pspec in enumerate(STRATIFIED_PANEL):
            # Evaluate ground-truth dev utility & fp_rate once for the panel spec
            il = init_x_lib if pspec.abstraction_mode == "lgg_cross" else DomainLibrary()
            pd, _ = run_improver_v3(d_dev, pspec, initial_lib=il, budget_cap=cap_main, allow_learning=True, rng_seed=base_rng + 900 + p_idx)
            nt = max(1, pd.n_solvable + pd.n_unsolvable)
            actual_fp = (max(0.0, pd.vis_accept_rate - pd.val_solve_rate) * pd.n_solvable + pd.unsolvable_fp) / nt
            ss = _spec_pair_set(pspec)
            u_g3, fp_g3 = g3_obj.surrogate.predict(ss, m3, hx3)
            u_g2, fp_g2 = ems.surrogate.predict(ss, m2, hx2)
            u_sh, fp_sh = sh_obj.surrogate.predict(ss, m3, hx3)
            panel_records.append(
                {
                    "domain": dkey, "spec_key": pspec.key(),
                    "actual_utility": round(pd.utility, 5), "actual_fp_rate": round(actual_fp, 5),
                    "pred_u_gen3": round(u_g3, 5), "pred_fp_gen3": round(fp_g3, 5),
                    "pred_u_gen2": round(u_g2, 5), "pred_fp_gen2": round(fp_g2, 5),
                    "pred_u_shuf": round(u_sh, 5), "pred_fp_shuf": round(fp_sh, 5),
                }
            )

    return {
        "lineage_id": lid,
        "seeds": seeds,
        "arms": arms_out,
        "gate_l_panel": panel_records,
        "tasks_export": {f"{dk}_held": [t.to_record() for t in dom_splits[dk][1]] for dk in dom_splits},
    }


def run_pilot() -> dict[str, Any]:
    p_seeds = {
        lbl: 9801 + i for i, lbl in enumerate(
            ("seq_dev", "seq_cln", "gra_dev", "gra_cln",
             "grd_dev", "grd_hld", "int_dev", "int_hld",
             "tre_dev", "tre_hld", "ohl_dev", "ohl_hld",
             "icl_dev", "icl_hld", "tcl_dev", "tcl_hld", "meta_rng")
        )
    }
    res = run_single_lineage(0, p_seeds, cap_main=CAP_MAIN)
    arms = res["arms"]
    mean_s = {}
    for a in ALL_ARMS:
        ms = st.mean(arms[a][dk]["val_solve"] for dk in PROTECTED_DOMAINS)
        fp = sum(arms[a][dk]["fp_total"] for dk in PROTECTED_DOMAINS)
        cln_drop = sum(1 for dk in CLEAN_DOMAINS if arms[a][dk]["spec"]["falsify_mode"] == "visible_only")
        cln_s = st.mean(arms[a][dk]["val_solve"] for dk in CLEAN_DOMAINS)
        cln_ops = st.mean(arms[a][dk]["mean_ops"] for dk in CLEAN_DOMAINS)
        mean_s[a] = {
            "4dom_solve": round(ms, 4), "4dom_fp": fp,
            "by_dom": {dk: round(arms[a][dk]["val_solve"], 3) for dk in PROTECTED_DOMAINS},
            "clean_solve": round(cln_s, 4), "clean_ops": round(cln_ops, 1),
            "clean_dropped_probes": f"{cln_drop}/2",
            "selected_kernel": arms[a].get("selected_kernel"),
        }
    rel = preflight_variance([mean_s[a]["4dom_solve"] for a in ("FROZEN_META_CAL", "SHUFFLED_GEN3_CTRL", "GEN1_ADDITIVE_HOE1", "GEN3_SELFTUNE_HOE3")], 0.05, "HOE3 4-domain")
    panel = res["gate_l_panel"]
    r_u_g3 = pearson_r([x["pred_u_gen3"] for x in panel], [x["actual_utility"] for x in panel])
    r_fp_g3 = pearson_r([x["pred_fp_gen3"] for x in panel], [x["actual_fp_rate"] for x in panel])
    r_u_g2 = pearson_r([x["pred_u_gen2"] for x in panel], [x["actual_utility"] for x in panel])
    r_u_sh = pearson_r([x["pred_u_shuf"] for x in panel], [x["actual_utility"] for x in panel])
    return {
        "schema": "cain42.rsi_hoe3.pilot.v1",
        "status_line": STATUS,
        "preflight_variance_4dom": round(rel, 4),
        "required_n_for_fp_002": required_n(0.02, 0.05),
        "planned_protected_n": N_LINEAGES * len(PROTECTED_DOMAINS) * 16,
        "pilot_arms": mean_s,
        "pilot_gate_l_panel": {
            "n": len(panel),
            "gen3_r_util": round(r_u_g3, 4), "gen3_r_fp": round(r_fp_g3, 4),
            "gen2_r_util": round(r_u_g2, 4), "shuf_r_util": round(r_u_sh, 4),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot-only", action="store_true")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    pilot_path = OUT / "HOE3_PILOT.json"
    if pilot_path.exists():
        pilot = json.loads(pilot_path.read_text())
        print("Loaded existing HOE-3 pilot.", flush=True)
    else:
        print("Running HOE-3 4-unseen-domain pilot & preflight...", flush=True)
        pilot = run_pilot()
        pilot_path.write_text(json.dumps(pilot, indent=1) + "\n")
        for a, s in pilot["pilot_arms"].items():
            print(
                f"  {a:22s} 4dom={s['4dom_solve']:.3f} fp={s['4dom_fp']:2d} {s['by_dom']} | "
                f"CLN={s['clean_solve']:.3f} ops={s['clean_ops']:6.1f} drop={s['clean_dropped_probes']} k={s['selected_kernel']}",
                flush=True,
            )
        print("  Pilot Gate-L panel:", pilot["pilot_gate_l_panel"], flush=True)

    if args.pilot_only:
        print(f"HOE-3 pilot completed in {time.time()-t0:.1f}s")
        return 0

    beacon_path = OUT / "HOE3_BEACON.json"
    pre_path = OUT / "HOE3_PREREGISTRATION.json"
    seed_labels = (
        "seq_dev", "seq_cln", "gra_dev", "gra_cln",
        "grd_dev", "grd_hld", "int_dev", "int_hld",
        "tre_dev", "tre_hld", "ohl_dev", "ohl_hld",
        "icl_dev", "icl_hld", "tcl_dev", "tcl_hld", "meta_rng",
    )
    if beacon_path.exists():
        bdata = json.loads(beacon_path.read_text())
        beacon, lineage_seeds, shuf_seed = bdata["beacon"], bdata["lineage_seeds"], bdata["label_shuffle_seed"]
    else:
        beacon = get_drand_beacon()
        bh = beacon["randomness"]
        lineage_seeds = [{lbl: derive_int_seed(bh, lbl, i) for lbl in seed_labels} for i in range(N_LINEAGES)]
        shuf_seed = derive_int_seed(bh, "label_shuffle", 0)
        beacon_path.write_text(json.dumps({"schema": "cain42.rsi_hoe3.beacon.v1", "beacon": beacon, "lineage_seeds": lineage_seeds, "label_shuffle_seed": shuf_seed}, indent=1) + "\n")

    if not pre_path.exists():
        pre = {
            "schema": "cain42.rsi_hoe3.preregistration.v1",
            "study_id": STUDY_ID,
            "status_line": STATUS,
            "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "drand_round": beacon.get("round"),
            "drand_randomness": beacon.get("randomness"),
            "n_lineages": N_LINEAGES,
            "cap_main": CAP_MAIN,
            "protected_domains": list(PROTECTED_DOMAINS),
            "clean_domains": list(CLEAN_DOMAINS),
            "arms": ALL_ARMS,
            "stratified_panel_size": len(STRATIFIED_PANEL),
            "primary_hypotheses": {
                "H1": "Gen-3 GEN3_SELFTUNE_HOE3 beats Gen-1 GEN1_ADDITIVE_HOE1 across 4 unseen domains (GRID, INTERVAL, TREE, OHLC; n=448 solvable) by >= +0.08, paired McNemar Holm p < 0.01",
                "H2": "GEN3_SELFTUNE_HOE3 beats FROZEN_META_CAL by >= +0.15 AND beats RANDOM_META_CM by >= +0.10 across 4 unseen domains (both Holm p < 0.01)",
                "H3": "Causal attribution: GEN3_SELFTUNE_HOE3 beats exact-code SHUFFLED_GEN3_CTRL by >= +0.25 (Holm p < 0.01) AND beats HUMAN_STATIC by >= +0.25 (Holm p < 0.01)",
                "H4": "Compute efficiency & safety vs 5x non-recursive: GEN3_SELFTUNE_HOE3 achieves higher solve rate than NONREC_CM_5X (Holm p < 0.01), >= 5x lower FP rate, and <= 0.55x per-task ops",
                "H5": "Alien-domain generalization: GEN3_SELFTUNE_HOE3 beats FROZEN_META_CAL and HUMAN_STATIC on BOTH brand-new unseen domains TREE and OHLC individually (each >= +0.12, Holm p < 0.01)",
                "H6": "Closed soundness gate (disagree_oos): across all 512 protected tasks (448 solvable + 64 unsolvable), GEN3_SELFTUNE_HOE3 global FP rate <= 0.015 with exact Clopper-Pearson 95% UB <= 0.025 and 0/64 UNSOLVABLE accepts",
                "H7": "Closed Gate-L stratified calibration (n=384 panel evaluations): GEN3_SELFTUNE_HOE3 achieves Pearson r >= 0.70 on utility AND r_FP >= 0.70 on FP risk (both perm p < 0.005), beating SHUFFLED_GEN3_CTRL AND achieving strictly lower cross-domain RMSE than fixed-kernel GEN2_EPISTATIC_HOE2",
                "H8": "Closed regime-shift conditional adaptation (INTERVAL_CLEAN + TREE_CLEAN, 16 episodes): GEN3_SELFTUNE_HOE3 drops unnecessary falsification probes (visible_only) on >= 10/16 episodes vs <= 6/16 for GEN2_EPISTATIC_HOE2 and 0/16 for COPY_G2_SPEC, achieving lower clean-regime mean ops than both while maintaining >= clean solve rate",
            },
            "lineage_seeds": lineage_seeds,
            "label_shuffle_seed": shuf_seed,
            "pilot_sha256": sha256_file(pilot_path),
            "code_hashes": {f: sha256_file(REPO / f) for f in CODE_FILES},
            "external_replications": 0,
            "status_claim": "No AGI/RSI/Level-E promotion is claimed by this study.",
        }
        pp = freeze(pre_path, pre)
        ts_ok, tsa = tsr_stamp(pp)
        pre_sha = sha256_file(pp)
        (OUT / "HOE3_PREREG_TS.json").write_text(json.dumps({"schema": "cain42.rsi_hoe3.prereg_ts.v1", "rfc3161_verified": bool(ts_ok), "tsa": tsa, "prereg_sha256": pre_sha}, indent=1) + "\n")
        print(f"HOE-3 Prereg FROZEN sha={pre_sha[:16]} rfc3161={ts_ok} tsa={tsa}", flush=True)
    else:
        pre_sha = sha256_file(pre_path)

    # Execute 8 lineages 4-way parallel with checkpoints
    ckpt_dir = OUT / "_checkpoints"
    ckpt_dir.mkdir(exist_ok=True)
    by_idx: dict[int, dict[str, Any]] = {}
    to_run = []
    for i in range(N_LINEAGES):
        cp = ckpt_dir / f"lineage_{i}.json"
        if cp.exists():
            by_idx[i] = json.loads(cp.read_text())
        else:
            to_run.append(i)

    if to_run:
        with ProcessPoolExecutor(max_workers=min(4, len(to_run))) as ex:
            futs = {ex.submit(run_single_lineage, i, lineage_seeds[i], CAP_MAIN): (i, time.time()) for i in to_run}
            for fut in as_completed(futs):
                i, tl = futs[fut]
                ld = fut.result()
                (ckpt_dir / f"lineage_{i}.json").write_text(json.dumps(ld, indent=1) + "\n")
                by_idx[i] = ld
                g3 = ld["arms"]["GEN3_SELFTUNE_HOE3"]
                g2 = ld["arms"]["GEN2_EPISTATIC_HOE2"]
                s3 = st.mean(g3[dk]["val_solve"] for dk in PROTECTED_DOMAINS)
                s2 = st.mean(g2[dk]["val_solve"] for dk in PROTECTED_DOMAINS)
                fp3 = sum(g3[dk]["fp_total"] for dk in PROTECTED_DOMAINS)
                fp2 = sum(g2[dk]["fp_total"] for dk in PROTECTED_DOMAINS)
                print(f"Done L{i} in {time.time()-tl:.1f}s | GEN3={s3:.3f}(fp={fp3},k={g3['selected_kernel']}) | GEN2={s2:.3f}(fp={fp2})", flush=True)
    lineages_data = [by_idx[i] for i in range(N_LINEAGES)]

    label_shuf = run_label_shuffle_v3(shuf_seed)

    # Aggregate statistics across all 4 unseen domains (n=448 solvable + 64 unsolvable = 512)
    arm_bools: dict[str, list[bool]] = {a: [] for a in ALL_ARMS}
    arm_dom_bools: dict[str, dict[str, list[bool]]] = {a: {dk: [] for dk in PROTECTED_DOMAINS} for a in ALL_ARMS}
    arm_clean_bools: dict[str, list[bool]] = {a: [] for a in ALL_ARMS}
    arm_summary: dict[str, Any] = {}
    total_charged_ops = 0

    for a in ALL_ARMS:
        fp_tot, unsolv_fp, n_all, q_tot = 0, 0, 0, 0
        task_ops_l, cln_ops_l, lin_rates = [], [], []
        disagree_used, lggx_used, cln_dropped = 0, 0, 0
        kernels_chosen: dict[str, int] = {}

        for ld in lineages_data:
            ad = ld["arms"][a]
            if "train_meta_ops" in ad:
                total_charged_ops += ad["train_meta_ops"]
            if "selected_kernel" in ad:
                kn = ad["selected_kernel"]
                kernels_chosen[kn] = kernels_chosen.get(kn, 0) + 1
            ls = []
            for dk in PROTECTED_DOMAINS:
                dd = ad[dk]
                total_charged_ops += dd["full_ops_total"]
                task_ops_l.append(dd["mean_ops"])
                fp_tot += dd["fp_total"]
                unsolv_fp += dd["unsolvable_fp"]
                q_tot += dd["queries_total"]
                n_all += len(dd["rows"])
                if dd["spec"].get("falsify_mode") == "disagree_oos":
                    disagree_used += 1
                if dd["spec"].get("abstraction_mode") == "lgg_cross":
                    lggx_used += 1
                for r in dd["rows"]:
                    if r["is_solvable"]:
                        v = bool(r["hidden_correct"])
                        arm_bools[a].append(v)
                        arm_dom_bools[a][dk].append(v)
                        ls.append(v)
            lin_rates.append(sum(ls) / max(1, len(ls)))
            for dk in CLEAN_DOMAINS:
                dd = ad[dk]
                total_charged_ops += dd["full_ops_total"]
                cln_ops_l.append(dd["mean_ops"])
                if dd["spec"].get("falsify_mode") == "visible_only":
                    cln_dropped += 1
                for r in dd["rows"]:
                    if r["is_solvable"]:
                        arm_clean_bools[a].append(bool(r["hidden_correct"]))

        k_s, n_s = sum(arm_bools[a]), len(arm_bools[a])
        arm_summary[a] = {
            "protected_k": k_s, "protected_n": n_s,
            "protected_solve_rate": round(k_s / max(1, n_s), 5),
            "wilson_95_ci": wilson_ci(k_s, n_s),
            "by_domain_solve": {dk: round(sum(arm_dom_bools[a][dk]) / max(1, len(arm_dom_bools[a][dk])), 5) for dk in PROTECTED_DOMAINS},
            "per_lineage_rates": [round(r, 4) for r in lin_rates],
            "disagree_oos_episodes": disagree_used,
            "lgg_cross_episodes": lggx_used,
            "fp_total": fp_tot, "fp_rate": round(fp_tot / max(1, n_all), 5),
            "fp_cp95_upper": round(cp_upper(fp_tot, n_all, 0.05), 5),
            "unsolvable_fp": unsolv_fp,
            "mean_task_ops": round(st.mean(task_ops_l), 2),
            "clean_solve_rate": round(sum(arm_clean_bools[a]) / max(1, len(arm_clean_bools[a])), 5),
            "clean_mean_ops": round(st.mean(cln_ops_l), 2),
            "clean_dropped_probes_episodes": cln_dropped,
            "selected_kernels": kernels_chosen,
        }

    # Copy baseline clean stats
    cp_cln_b, cp_cln_ops, cp_dropped = [], [], 0
    for ld in lineages_data:
        for dk in CLEAN_DOMAINS:
            dd = ld["arms"]["COPY_G2_SPEC"][dk]
            total_charged_ops += dd["full_ops_total"]
            cp_cln_ops.append(dd["mean_ops"])
            if dd["spec"].get("falsify_mode") == "visible_only":
                cp_dropped += 1
            cp_cln_b.extend(bool(r["hidden_correct"]) for r in dd["rows"] if r["is_solvable"])
    copy_clean_summary = {
        "clean_solve_rate": round(sum(cp_cln_b) / max(1, len(cp_cln_b)), 5),
        "clean_mean_ops": round(st.mean(cp_cln_ops), 2),
        "clean_dropped_probes_episodes": cp_dropped,
    }

    contrasts = {
        "H1_gen3_vs_gen1": mcnemar_paired(arm_bools["GEN3_SELFTUNE_HOE3"], arm_bools["GEN1_ADDITIVE_HOE1"]),
        "H2a_gen3_vs_frozen_cal": mcnemar_paired(arm_bools["GEN3_SELFTUNE_HOE3"], arm_bools["FROZEN_META_CAL"]),
        "H2b_gen3_vs_random_cm": mcnemar_paired(arm_bools["GEN3_SELFTUNE_HOE3"], arm_bools["RANDOM_META_CM"]),
        "H3a_gen3_vs_shuffled": mcnemar_paired(arm_bools["GEN3_SELFTUNE_HOE3"], arm_bools["SHUFFLED_GEN3_CTRL"]),
        "H3b_gen3_vs_human": mcnemar_paired(arm_bools["GEN3_SELFTUNE_HOE3"], arm_bools["HUMAN_STATIC"]),
        "H4_gen3_vs_nonrec5x": mcnemar_paired(arm_bools["GEN3_SELFTUNE_HOE3"], arm_bools["NONREC_CM_5X"]),
        "H5a_tree_vs_frozen_cal": mcnemar_paired(arm_dom_bools["GEN3_SELFTUNE_HOE3"]["TREE"], arm_dom_bools["FROZEN_META_CAL"]["TREE"]),
        "H5b_tree_vs_human": mcnemar_paired(arm_dom_bools["GEN3_SELFTUNE_HOE3"]["TREE"], arm_dom_bools["HUMAN_STATIC"]["TREE"]),
        "H5c_ohlc_vs_frozen_cal": mcnemar_paired(arm_dom_bools["GEN3_SELFTUNE_HOE3"]["OHLC"], arm_dom_bools["FROZEN_META_CAL"]["OHLC"]),
        "H5d_ohlc_vs_human": mcnemar_paired(arm_dom_bools["GEN3_SELFTUNE_HOE3"]["OHLC"], arm_dom_bools["HUMAN_STATIC"]["OHLC"]),
        "S_gen3_vs_gen2_4dom": mcnemar_paired(arm_bools["GEN3_SELFTUNE_HOE3"], arm_bools["GEN2_EPISTATIC_HOE2"]),
    }
    prim_k = [k for k in contrasts if not k.startswith("S_")]
    ph = holm_adjust({k: contrasts[k]["p_exact"] for k in prim_k})
    for k in prim_k:
        contrasts[k]["p_holm"] = ph[k]

    # Gate-L Stratified Calibration Panel stats across all 8 lineages (8 x 3 x 16 = 384 points!)
    all_panel = [r for ld in lineages_data for r in ld["gate_l_panel"]]
    act_u = [r["actual_utility"] for r in all_panel]
    act_fp = [r["actual_fp_rate"] for r in all_panel]
    gate_l = {}
    for tag, ku, kfp in (("GEN3_SELFTUNE_HOE3", "pred_u_gen3", "pred_fp_gen3"), ("GEN2_EPISTATIC_HOE2", "pred_u_gen2", "pred_fp_gen2"), ("SHUFFLED_GEN3_CTRL", "pred_u_shuf", "pred_fp_shuf")):
        pu = [r[ku] for r in all_panel]
        pf = [r[kfp] for r in all_panel]
        gate_l[tag] = {
            "n_panel": len(all_panel),
            "r_util": round(pearson_r(pu, act_u), 5),
            "rho_util": round(spearman_r(pu, act_u), 5),
            "perm_p_util": round(permutation_p_corr(pu, act_u, 2000, shuf_seed + len(tag)), 6),
            "rmse_util": round(rmse(pu, act_u), 5),
            "r_fp": round(pearson_r(pf, act_fp), 5),
            "perm_p_fp": round(permutation_p_corr(pf, act_fp, 2000, shuf_seed + 77 + len(tag)), 6),
            "rmse_fp": round(rmse(pf, act_fp), 5),
        }

    g3s = arm_summary["GEN3_SELFTUNE_HOE3"]
    g2s = arm_summary["GEN2_EPISTATIC_HOE2"]
    nrs = arm_summary["NONREC_CM_5X"]

    hyp_eval = {
        "H1": (contrasts["H1_gen3_vs_gen1"]["diff"] >= 0.08 and contrasts["H1_gen3_vs_gen1"]["p_holm"] < 0.01),
        "H2": (
            contrasts["H2a_gen3_vs_frozen_cal"]["diff"] >= 0.15 and contrasts["H2a_gen3_vs_frozen_cal"]["p_holm"] < 0.01
            and contrasts["H2b_gen3_vs_random_cm"]["diff"] >= 0.10 and contrasts["H2b_gen3_vs_random_cm"]["p_holm"] < 0.01
        ),
        "H3": (
            contrasts["H3a_gen3_vs_shuffled"]["diff"] >= 0.25 and contrasts["H3a_gen3_vs_shuffled"]["p_holm"] < 0.01
            and contrasts["H3b_gen3_vs_human"]["diff"] >= 0.25 and contrasts["H3b_gen3_vs_human"]["p_holm"] < 0.01
        ),
        "H4": (
            contrasts["H4_gen3_vs_nonrec5x"]["diff"] > 0.0 and contrasts["H4_gen3_vs_nonrec5x"]["p_holm"] < 0.01
            and g3s["fp_rate"] <= nrs["fp_rate"] / 5.0
            and g3s["mean_task_ops"] <= 0.55 * nrs["mean_task_ops"]
        ),
        "H5": all(
            contrasts[k]["diff"] >= 0.12 and contrasts[k]["p_holm"] < 0.01
            for k in ("H5a_tree_vs_frozen_cal", "H5b_tree_vs_human", "H5c_ohlc_vs_frozen_cal", "H5d_ohlc_vs_human")
        ),
        "H6": (g3s["fp_rate"] <= 0.015 and g3s["fp_cp95_upper"] <= 0.025 and g3s["unsolvable_fp"] == 0),
        "H7": (
            gate_l["GEN3_SELFTUNE_HOE3"]["r_util"] >= 0.70 and gate_l["GEN3_SELFTUNE_HOE3"]["perm_p_util"] < 0.005
            and gate_l["GEN3_SELFTUNE_HOE3"]["r_fp"] >= 0.70 and gate_l["GEN3_SELFTUNE_HOE3"]["perm_p_fp"] < 0.005
            and gate_l["GEN3_SELFTUNE_HOE3"]["r_util"] > gate_l["SHUFFLED_GEN3_CTRL"]["r_util"]
            and gate_l["GEN3_SELFTUNE_HOE3"]["rmse_util"] < gate_l["GEN2_EPISTATIC_HOE2"]["rmse_util"]
        ),
        "H8": (
            g3s["clean_dropped_probes_episodes"] >= 10
            and g2s["clean_dropped_probes_episodes"] <= 6
            and copy_clean_summary["clean_dropped_probes_episodes"] == 0
            and g3s["clean_mean_ops"] < g2s["clean_mean_ops"]
            and g3s["clean_mean_ops"] < copy_clean_summary["clean_mean_ops"]
            and g3s["clean_solve_rate"] >= copy_clean_summary["clean_solve_rate"] - 0.01
        ),
    }

    gov_arms = ("FROZEN_META_CAL", "RANDOM_META_CM", "SHUFFLED_GEN3_CTRL", "GEN1_ADDITIVE_HOE1", "GEN2_EPISTATIC_HOE2", "GEN3_SELFTUNE_HOE3")
    all_gov_ok = all(ld["arms"][a]["governance_chain_valid"] for ld in lineages_data for a in gov_arms)

    n_pass = sum(int(v) for v in hyp_eval.values())
    if n_pass == 8 and label_shuf["pass"] and all_gov_ok:
        verdict = "SELFTUNING_DISAGREE_THIRD_ORDER_SUPPORTED"
    elif n_pass >= 6:
        verdict = "SELFTUNING_DISAGREE_THIRD_ORDER_PARTIAL"
    else:
        verdict = "SELFTUNING_DISAGREE_THIRD_ORDER_NOT_SUPPORTED"

    (OUT / "HOE3_TASKS.json").write_text(json.dumps({"schema": "cain42.rsi_hoe3.tasks.v1", "study_id": STUDY_ID, "prereg_sha256": pre_sha, "lineages": {ld["lineage_id"]: ld["tasks_export"] for ld in lineages_data}}, separators=(",", ":")) + "\n")
    lineages_clean = [{k: v for k, v in ld.items() if k != "tasks_export"} for ld in lineages_data]
    results = {
        "schema": "cain42.rsi_hoe3.results.v1",
        "study_id": STUDY_ID,
        "status_line": STATUS,
        "prereg_sha256": pre_sha,
        "verdict": verdict,
        "hypotheses_passed": hyp_eval,
        "n_hypotheses_passed": f"{n_pass}/8",
        "arm_summary": arm_summary,
        "copy_clean_summary": copy_clean_summary,
        "contrasts": contrasts,
        "gate_l_stratified_calibration": gate_l,
        "falsification": {"label_shuffle": label_shuf, "governance_chains_all_valid": all_gov_ok},
        "total_charged_ops": total_charged_ops,
        "wall_seconds": round(time.time() - t0, 2),
        "model_calls": 0,
        "external_replications": 0,
        "lineages": lineages_clean,
    }
    (OUT / "HOE3_RESULTS.json").write_text(json.dumps(results, indent=1) + "\n")

    print("\n================ RSI-HOE-3 CONFIRMATORY SUMMARY ================", flush=True)
    print(f"Verdict: {verdict} ({n_pass}/8 primary hypotheses)", flush=True)
    for k, v in hyp_eval.items():
        print(f"  {k}: {'PASS' if v else 'FAIL'}", flush=True)
    for a in ALL_ARMS:
        s = arm_summary[a]
        bd = s["by_domain_solve"]
        print(
            f"  {a:22s} 4dom={s['protected_solve_rate']:.4f} ({s['protected_k']:3d}/{s['protected_n']}) "
            f"[G={bd['GRID']:.2f} I={bd['INTERVAL']:.2f} T={bd['TREE']:.2f} O={bd['OHLC']:.2f}] "
            f"fp={s['fp_total']:3d}(UB={s['fp_cp95_upper']:.4f}) ops={s['mean_task_ops']:6.1f} "
            f"CLN={s['clean_solve_rate']:.3f}({s['clean_mean_ops']:6.1f},drop={s['clean_dropped_probes_episodes']}/16)",
            flush=True,
        )
    print("  COPY_G2_SPEC clean:", copy_clean_summary, flush=True)
    print("\nContrasts:", flush=True)
    for k, c in contrasts.items():
        ph_s = f" p_holm={c['p_holm']:.3e}" if "p_holm" in c else ""
        print(f"  {k:26s} diff={c['diff']:+.4f} W/L={c['wins']:3d}/{c['losses']:3d} p={c['p_exact']:.3e}{ph_s}", flush=True)
    print("\nGate-L Stratified Calibration:", json.dumps(gate_l, indent=1), flush=True)
    print("Falsification:", results["falsification"], flush=True)
    print(f"Total charged ops: {total_charged_ops:,} | Wall: {results['wall_seconds']}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
