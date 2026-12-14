"""HO-7 CM pilot: M2 at 2 generations vs the compute-matched nonrecursive control.

Development only (4 seeds).  Goal: find a variant that beats CM by >= +0.03
while staying <= 1.10x CM total ops, before preregistering the confirmatory run.
"""
from __future__ import annotations

import copy
import json
import pathlib
import random
import statistics as st
import sys
import time

sys.path.insert(0, "/root/cain-studio-platform")
from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.domains_8_v4 import (
    UNSEEN_5_DOMAINS, build_task_with_hidden_split, list_domain_specs,
)
from cain.meta_evo_v4.empty_lib_engine_v4 import M0_EL_WEAK, attempt_empty_library_discovery_v4
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    V5_BASE_ARCHITECTURES, draw_probes_v5, run_v5_meta_step,
)
from cain.meta_evo_v5.universal_nonrec_control_v5 import run_universal_nonrecursive_search

SEEDS = [3301, 3302, 3303, 3304]
ARCH = V5_BASE_ARCHITECTURES["L4_M2_CURRICULUM_RACING"]
OUT = pathlib.Path("/root/cain-studio-platform/CAIN42_RSI_HO7_2026-12-12")


def run_m2(seed, gens):
    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    bid = ev.blind_arm_id(f"HO7CM_M2_{gens}")
    cur = copy.deepcopy(M0_EL_WEAK)
    bstate = {}
    meta_ops = fps = 0
    for g in range(1, gens + 1):
        probes = draw_probes_v5(seed, g, UNSEEN_5_DOMAINS, n_probes=8, tag="ho7cm")
        rec = run_v5_meta_step(ARCH, cur, probes, 850, 5200, seed, g,
                               random.Random(f"ho7cm|m2|{seed}|g{g}"),
                               gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate)
        meta_ops += rec["meta_ops"]; fps += rec["false_positives"]
        if rec["adopted"] is not None:
            cur = rec["adopted"]
    s = n = eval_ops = 0
    for dom in UNSEEN_5_DOMAINS:
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7cm")
            r = attempt_empty_library_discovery_v4(
                inst, cur, 850, random.Random(f"ho7cm|fe|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            eval_ops += r["total_ops"]; fps += r["false_positives"]
            n += 1; s += int(r["solved"])
    return {"solve": s / max(1, n), "ops": meta_ops + eval_ops, "meta": meta_ops,
            "eval": eval_ops, "fp": fps, "levers": sum(1 for v in cur.values() if v)}


def run_cm(seed, budget=760):
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id("HO7CM_CM")
    s = n = ops = fps = 0
    for dom in UNSEEN_5_DOMAINS:
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7cm")
            r = run_universal_nonrecursive_search(
                inst, budget_ops=budget,
                rng=random.Random(f"ho7cm|cm|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            ops += r["total_ops"]; fps += r["false_positives"]
            n += 1; s += int(r["solved"])
    return {"solve": s / max(1, n), "ops": ops, "fp": fps}


def main():
    t0 = time.time()
    rows = []
    for sd in SEEDS:
        rows.append({"seed": sd, "m2_2": run_m2(sd, 2), "m2_3": run_m2(sd, 3), "cm": run_cm(sd)})
    board = {}
    for key in ("m2_2", "m2_3", "cm"):
        board[key] = {"solve": round(st.fmean(r[key]["solve"] for r in rows), 4),
                      "ops": round(st.fmean(r[key]["ops"] for r in rows), 1),
                      "fp": sum(r[key]["fp"] for r in rows)}
    board["m2_2_minus_cm"] = round(board["m2_2"]["solve"] - board["cm"]["solve"], 4)
    board["m2_2_ops_ratio"] = round(board["m2_2"]["ops"] / board["cm"]["ops"], 4)
    board["m2_3_minus_cm"] = round(board["m2_3"]["solve"] - board["cm"]["solve"], 4)
    board["m2_3_ops_ratio"] = round(board["m2_3"]["ops"] / board["cm"]["ops"], 4)
    print(json.dumps(board, indent=1))
    (OUT / "HO7_CM_PILOT.json").write_text(json.dumps(
        {"schema": "cain42.rsi_ho7.cm_pilot.v1", "seeds": SEEDS,
         "wall_seconds": round(time.time() - t0, 1), "board": board, "rows": rows}, indent=1) + "\n")


if __name__ == "__main__":
    main()
