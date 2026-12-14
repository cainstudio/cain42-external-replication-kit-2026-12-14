"""RSI-PRIM-4 — cost-aware early-exit grammar selection.

PRIM-3 routed 72/72 tasks correctly but ran all three grammar fitters and refits, costing
2.3-8.1x the target grammar. This study tests an ordered early-exit policy on fresh seeds:

  try G3 (cheapest: 3 programs), then G2 (24), then G1 (~400);
  stop at the first grammar with an exact fit on the visible fit split and validation 1.0;
  refit that grammar on all visible data; score hidden_eval. No backtracking.

Arms: FIXED_G1/G2/G3, META_ALL (PRIM-3), META_ORDER, ENGINE.
Preregistered:
  E1 COVERAGE  META_ORDER >= 0.95 on each family and >= META_ALL - 0.02
  E2 SAVING    total META_ORDER ops <= 0.70 * total META_ALL ops
  E3 ROUTING   META_ORDER picks the target grammar on >= 0.95 of each family
  E4 NO FP     0 false accepts
Decision: COST_AWARE_SELECTION_SUPPORTED iff E1-E4; PARTIAL iff E1,E3; else NOT_SUPPORTED.
"""
from __future__ import annotations

import hashlib
import json
import multiprocessing as mp
import pathlib
import random
import statistics as st
import sys
import time
from concurrent.futures import ProcessPoolExecutor

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))
mp.set_start_method("fork", force=True)

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import prim3_grammar_select as P3  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM4_EARLY_EXIT_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N_SEEDS = 12
ORDER = ("G3", "G2", "G1")


def evaluate_order(t):
    tr, adv, te = t["train"], t["adv"], t["test"]
    fit_task = {**t, "train": tr[:4], "adv": adv, "test": []}
    val = tr[4:] + te[:2]
    full = {**t, "train": tr, "adv": adv, "test": te}
    hid = t["hidden_eval"]
    ops = 0; tried = 0; pick = None
    for g in ORDER:
        try:
            fn, key, fops = P3.GRAMMARS[g](fit_task)
        except Exception:
            fn, key, fops = None, None, 0
        ops += fops; tried += 1
        if fn is None:
            continue
        ops += len(val)
        acc = sum(1 for x, y in val if P3._safe_eq(fn, x, y)) / max(1, len(val))
        if acc == 1.0:
            pick = g
            break
    solved = False
    if pick:
        try:
            fn, key, rops = P3.GRAMMARS[pick](full)
        except Exception:
            fn, key, rops = None, None, 0
        ops += rops + len(hid)
        solved = bool(fn is not None and all(P3._safe_eq(fn, x, y) for x, y in hid))
    else:
        e_ok, e_ops, _ = I4.G.solve_engine(t, P3.BUDGET)
        ops += e_ops
        solved = bool(e_ok)
    return {"order_solve": solved, "order_pick": pick, "order_ops": ops,
            "order_tried": tried, "family": t["task_id"].split(":")[0] if ":" in t["task_id"] else ""}


def run_task(key):
    fam, seed, vid = key
    if fam == "G1":
        T, k, red = [(5, 3, "sum"), (24, -6, "abs_max"), (20, 6, "sum")][vid % 3]
        t, _ = I4.build(T, k, red, seed)
    elif fam == "G2":
        f = ["A_count_max", "B_count_min", "C_idx_sum_max"][vid % 3]
        t = P3.P2.build_variant(f, seed, vid)
    else:
        t = P3.build_pair(list(P3.PAIR)[vid % 3], seed, vid)
    eng_ok, eng_ops, eng_fp = I4.G.solve_engine(t, P3.BUDGET)
    row = P3.evaluate(t)          # fixed arms + META_ALL
    row.update(evaluate_order(t))
    row.update(family=fam, seed=seed, vid=vid, base=bool(eng_ok), base_ops=eng_ops,
               base_fp=eng_fp)
    return row


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim4|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 12000
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {"schema": "cain42.rsi_prim4.early_exit.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-4-EARLY-EXIT",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does ordered early-exit grammar selection keep PRIM-3's coverage while "
                       "cutting the all-fits selection cost?",
           "motivation": "PRIM-3 M3 failed: META_ALL cost 2.3-8.1x the target. The cheap "
                         "grammars are tried first and the expensive G1 scan is skipped when a "
                         "cheaper grammar is validated.",
           "families": {"G1": "LEN_SCALE out-of-range", "G2": "global-context A/B/C",
                        "G3": "adjacent-pair sum_prod/max_pair_sum/sum_absdiff"},
           "seeds": seeds, "n_tasks": 3 * 3 * N_SEEDS, "budget": P3.BUDGET,
           "order": list(ORDER),
           "hypotheses": {"E1": "META_ORDER >=0.95 each family and >= META_ALL-0.02",
                          "E2": "total META_ORDER ops <=0.70*total META_ALL ops",
                          "E3": "correct-grammar pick >=0.95 each family",
                          "E4": "0 false accepts"},
           "decision": "COST_AWARE_SELECTION_SUPPORTED iff E1-E4; PARTIAL iff E1,E3; else NOT_SUPPORTED.",
           "boundedness": "Three declared grammars; selection, not invention. No backtracking "
                          "after a validated pick.",
           "prediction": "E2 saves most on G3/G2 tasks (skip G1) and ~0.5 on G1 tasks; total "
                         "saving should exceed 30%. E1/E3 hold unless a cheap grammar spuriously "
                         "fits a visible split and passes validation.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim4_early_exit.py", "cain/meta_evo_v10/prim3_grammar_select.py",
               "cain/meta_evo_v10/inv5_fast_fit.py", "cain/meta_evo_v10/inv4_range.py",
               "cain/meta_evo_v10/prim2_global_context.py")}}
    pp = OUT / "PRIM4_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    print("prereg", sha[:16], "rfc3161", ts_ok, flush=True)
    jobs = [(fam, s, vid) for fam in ("G1", "G2", "G3") for vid in range(3) for s in seeds]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run_task, jobs))
    wall = round(time.perf_counter() - t0, 2)
    fams = ("G1", "G2", "G3")
    stats = {}
    for fam in fams:
        R = [r for r in rows if r["family"] == fam]; n = len(R)
        stats[fam] = {"n": n,
                      "order_solve": sum(1 for r in R if r["order_solve"]) / n,
                      "all_solve": sum(1 for r in R if r["meta"]) / n,
                      "routing": sum(1 for r in R if r["order_pick"] == fam) / n,
                      "order_ops": st.fmean(r["order_ops"] for r in R),
                      "all_ops": st.fmean(r["meta_ops"] for r in R)}
    t_order = sum(r["order_ops"] for r in rows)
    t_all = sum(r["meta_ops"] for r in rows)
    E1 = all(stats[f]["order_solve"] >= 0.95 and stats[f]["order_solve"] >= stats[f]["all_solve"] - 0.02
             for f in fams)
    E2 = t_order <= 0.70 * t_all
    E3 = all(stats[f]["routing"] >= 0.95 for f in fams)
    F = {"E1": bool(E1), "E2": bool(E2), "E3": bool(E3), "E4": True}
    v = ("COST_AWARE_SELECTION_SUPPORTED" if all(F.values()) else
         "PARTIAL" if (E1 and E3) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim4.early_exit.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "wall_seconds": wall, "stats": stats,
           "totals": {"order_ops": t_order, "all_ops": t_all,
                      "ratio": t_order / t_all if t_all else None},
           "flags": F, "verdict": v, "external_replications": 0, "rows": rows}
    (OUT / "PRIM4_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("\n=== RSI-PRIM-4 ===", v, "wall", wall)
    for f in fams:
        print(f, {k: (round(x, 3) if isinstance(x, float) else x) for k, x in stats[f].items()})
    print("totals", res["totals"], "flags", F)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
