"""HO-7 exploratory pilot: cold-start live adaptation on the new family.

HO-6 selected Q* by adapting on the three training domains and then scoring
ZERO-SHOT on 8 `combinatorial_number_theory` tasks (all candidates at the floor).
This pilot changes the measurement: every candidate starts from the same empty
mechanism and adapts *directly on fresh `combinatorial_number_theory` tasks* for
3 generations, then is scored on a fresh held-out cnt set.  We report both final
adaptation solve and adaptation gain.

This is exploratory (dev seeds only).  It is not a confirmatory result.
"""
from __future__ import annotations

import copy
import json
import pathlib
import random
import statistics as st
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.empty_lib_engine_v4 import M0_EL_WEAK
from cain.meta_evo_v5.lodo_meta_evolver_v5 import V5_BASE_ARCHITECTURES, run_v5_meta_step
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import (
    build_cnt_validation_tasks,
    eval_mech_v5_crn,
)

OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
OUT.mkdir(exist_ok=True)
DEV_SEEDS = [3101, 3102, 3103, 3104, 3105, 3106]


def run_one(name: str, arch: dict, seed: int) -> dict:
    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    bid = ev.blind_arm_id(f"HO7ADAPT_{name}")
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate: dict[str, list[float]] = {}
    eval_tasks = build_cnt_validation_tasks(seed + 424242)
    traj, levers, fps, meta_ops = [], [], 0, 0
    for g in range(1, 4):
        probes = build_cnt_validation_tasks(seed + g * 1000)
        rec = run_v5_meta_step(
            arch, cur_m, probes, 850, 5200, seed, g,
            random.Random(f"ho7adapt|{name}|{seed}|g{g}"),
            gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
        )
        meta_ops += rec["meta_ops"]
        fps += rec["false_positives"]
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]
        er = eval_mech_v5_crn(cur_m, eval_tasks, 850, seed + 424242, f"ho7_eval_g{g}", ev, bid)
        fps += er["false_positives"]
        traj.append(er["solve_rate"])
        levers.append(sum(1 for v in cur_m.values() if v))
    return {"name": name, "seed": seed, "traj": traj, "gain": traj[-1] - traj[0],
            "final": traj[-1], "levers": levers[-1], "meta_ops": meta_ops,
            "false_positives": fps}


def main():
    t0 = time.time()
    rows = []
    for name, arch in V5_BASE_ARCHITECTURES.items():
        for sd in DEV_SEEDS:
            rows.append(run_one(name, arch, sd))
    board = {}
    for name in V5_BASE_ARCHITECTURES:
        rs = [r for r in rows if r["name"] == name]
        board[name] = {
            "n": len(rs),
            "final_mean": round(st.fmean(r["final"] for r in rs), 4),
            "gain_mean": round(st.fmean(r["gain"] for r in rs), 4),
            "levers_mean": round(st.fmean(r["levers"] for r in rs), 2),
            "meta_ops_mean": round(st.fmean(r["meta_ops"] for r in rs), 0),
            "false_positives": sum(r["false_positives"] for r in rs),
            "traj_mean": [round(st.fmean(r["traj"][i] for r in rs), 4) for i in range(3)],
        }
    payload = {"schema": "cain42.rsi_ho7.coldstart_pilot.v1",
               "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "dev_seeds": DEV_SEEDS, "wall_seconds": round(time.time() - t0, 1),
               "board": board, "rows": rows}
    (OUT / "HO7_COLDSTART_PILOT.json").write_text(json.dumps(payload, indent=1) + "\n")
    for name, b in sorted(board.items(), key=lambda kv: kv[1]["final_mean"], reverse=True):
        print(f"{name:34s} final={b['final_mean']:.4f} gain={b['gain_mean']:+.4f} "
              f"lev={b['levers_mean']:.2f} ops={b['meta_ops_mean']:.0f} traj={b['traj_mean']}")


if __name__ == "__main__":
    main()
