"""Lever-family ablation on a fixed modal map.

The placebo control showed lever identity is causal. This isolates which lever
families carry the capability: build the modal lever map from development runs,
then evaluate it on fresh seeds with each family removed in turn.

Conditions:
  FULL     : modal map
  -<family>: modal map minus that family
  EMPTY    : M0 (no levers)
Evaluation: 42 protected tasks, task budget 600. Meta cost is zero here because
the map is fixed; this is a pure mechanistic attribution experiment.
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import pathlib
import random
import statistics as st
import time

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
from cain.meta_evo_v5.lodo_meta_evolver_v5 import EL_LEVER_CATALOG

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
TB = 600
N = 24


def build_map():
    dev = json.loads((OUT / "RSI_HO7_LEVER_PRIOR_DEV.json").read_text())
    keys = list(EL_LEVER_CATALOG)
    counts = {k: 0 for k in keys}
    for rec in dev["per_seed"]:
        for lv in set(rec.get("levers", [])):
            if lv in counts:
                counts[lv] += 1
    modal = {lv: counts[lv] > len(dev["per_seed"]) / 2 for lv in keys}
    return modal, counts


def evaluate(mech, seed):
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id("abl")
    ops = solved = total = fps = 0
    for dom in UNSEEN_5_DOMAINS:
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7_final_5unseen")
            r = attempt_empty_library_discovery_v4(
                inst, mech, TB,
                random.Random(f"ho7a|fe|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid,
            )
            ops += r["total_ops"]
            fps += r["false_positives"]
            solved += 1 if r["solved"] else 0
            total += 1
    return ops, solved / max(1, total), fps


_MODAL = {}
_FAMILIES = []


def job(arg):
    label, seed = arg
    if label == "EMPTY":
        mech = dict(M0_EL_WEAK)
    elif label == "FULL":
        mech = dict(_MODAL)
    else:
        fam = label[1:]
        mech = {k: (v and EL_LEVER_CATALOG[k]["family"] != fam) for k, v in _MODAL.items()}
    ops, solve, fp = evaluate(mech, seed)
    return {"arm": label, "seed": seed, "solve": round(solve, 6),
            "ops": ops, "fp": fp,
            "active": sum(1 for v in mech.values() if v)}


def main():
    modal, counts = build_map()
    fams = sorted({EL_LEVER_CATALOG[k]["family"] for k, v in modal.items() if v})
    conditions = ["FULL"] + ["-" + f for f in fams] + ["EMPTY"]
    seeds = [999901 + i for i in range(N)]
    global _MODAL, _FAMILIES
    _MODAL, _FAMILIES = modal, fams

    t0 = time.time()
    with mp.get_context("fork").Pool(8, maxtasksperchild=10) as pool:
        rows = pool.map(job, [(c, s) for c in conditions for s in seeds], chunksize=1)
    by = {}
    for r in rows:
        by.setdefault(r["arm"], []).append(r)
    out = {"modal_map": modal, "counts": counts, "families": fams,
           "conditions": {a: {"solve": round(st.fmean(x["solve"] for x in rs), 4),
                              "ops": round(st.fmean(x["ops"] for x in rs)),
                              "active": rs[0]["active"],
                              "fp": sum(x["fp"] for x in rs)}
                          for a, rs in by.items()},
           "wall_seconds": round(time.time() - t0, 1), "raw": rows}
    full = out["conditions"]["FULL"]["solve"]
    out["family_delta"] = {f: round(out["conditions"]["-" + f]["solve"] - full, 4)
                           for f in fams}
    (OUT / "RSI_HO7_LEVER_ABLATION.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({"conditions": out["conditions"], "family_delta": out["family_delta"]}, indent=1))


if __name__ == "__main__":
    main()
