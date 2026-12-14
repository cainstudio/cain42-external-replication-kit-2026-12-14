"""HO-7 lever-cap pilot: can M2 keep its capability inside ~1.0-1.1x Q1 ops?

Adapt M2 on the 5 untouched domains, then evaluate the same adapted mechanism
with a cap on the number of active levers.  Two deterministic cap rules are
tested (canonical catalog order, reverse order).  Development only.
"""
from __future__ import annotations

import copy
import json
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
from cain.meta_evo_v4.empty_lib_engine_v4 import (
    EL_LEVER_CATALOG, M0_EL_WEAK, attempt_empty_library_discovery_v4,
)
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    V5_BASE_ARCHITECTURES, draw_probes_v5, run_v5_meta_step,
)

SEEDS = [3201, 3202, 3203, 3204]
ARCH = V5_BASE_ARCHITECTURES["L4_M2_CURRICULUM_RACING"]
ORDER = list(EL_LEVER_CATALOG)


def prune(mech, cap, reverse=False):
    active = [k for k in ORDER if mech.get(k)]
    keep = set(active[-cap:] if reverse else active[:cap])
    return {k: (k in keep) for k in ORDER}


def eval_mech(mech, seed, ev, bid):
    tot_s = tot_n = ops = fp = 0
    for dom in UNSEEN_5_DOMAINS:
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7cap")
            r = attempt_empty_library_discovery_v4(
                inst, mech, 850, random.Random(f"ho7cap|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            ops += r["total_ops"]; fp += r["false_positives"]
            tot_n += 1
            tot_s += int(r["solved"])
    return tot_s / max(1, tot_n), ops, fp


def main():
    t0 = time.time()
    out = {}
    for seed in SEEDS:
        ev = IndependentBlindedEvaluatorV4()
        gate = GovernanceGate()
        bid = ev.blind_arm_id("HO7_CAP")
        cur = copy.deepcopy(M0_EL_WEAK)
        bstate = {}
        for g in range(1, 4):
            probes = draw_probes_v5(seed, g, UNSEEN_5_DOMAINS, n_probes=8, tag="ho7cap")
            rec = run_v5_meta_step(ARCH, cur, probes, 850, 5200, seed, g,
                                   random.Random(f"ho7cap|{seed}|g{g}"),
                                   gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate)
            if rec["adopted"] is not None:
                cur = rec["adopted"]
        for label, mech in (("full", cur), ("cap3", prune(cur, 3)), ("cap4", prune(cur, 4)),
                            ("cap5", prune(cur, 5)), ("rev3", prune(cur, 3, True))):
            solve, ops, fp = eval_mech(mech, seed, ev, bid)
            out.setdefault(label, []).append({"solve": solve, "ops": ops, "fp": fp,
                                              "levers": sum(1 for v in mech.values() if v)})
    board = {k: {"solve": round(st.fmean(x["solve"] for x in v), 4),
                 "ops": round(st.fmean(x["ops"] for x in v), 1),
                 "levers": round(st.fmean(x["levers"] for x in v), 2),
                 "fp": sum(x["fp"] for x in v)} for k, v in out.items()}
    print(json.dumps(board, indent=1))
    (pathlib := __import__("pathlib")).Path(
        "/root/cain-studio-platform/CAIN42_RSI_HO7_2026-12-12/HO7_LEVERCAP_PILOT.json"
    ).write_text(json.dumps({"schema": "cain42.rsi_ho7.levercap_pilot.v1",
                             "wall_seconds": round(time.time() - t0, 1),
                             "seeds": SEEDS, "board": board}, indent=1) + "\n")


if __name__ == "__main__":
    main()
