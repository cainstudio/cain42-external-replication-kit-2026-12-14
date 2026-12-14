"""Round-7: sequential budget-aware board (SBAB) at the cheap operating point.

Motivation: the original cold-start board cost 2.19M ops because it ran every
arm at task budget 850 / meta 5200. Two validated efficiency primitives
(meta 2400, task 720) make each board run ~35% cheaper, and a staging schedule
avoids paying 8 seeds for arms that are clearly dominated.

SBAB schedule (frozen before any board result):
    stage 1: 2 seeds x 12 arms -> keep top 8 by solve
    stage 2: +1 seed  x  8 arms -> keep top 4
    stage 3: +2 seeds x  4 arms -> keep top 2
    stage 4: +3 seeds x  2 arms -> select highest solve with measured
             mean ops <= 1.10 x CM reference
    total: 24 + 8 + 8 + 6 = 46 runs (vs 96 for the full board)

Oracle: full 12 x 8 board at the same cheap settings, best within budget.
Primary: SBAB Top-1 == oracle Top-1. If so, confirm the selected architecture
against CM on 48 fresh drand seeds; report lifecycle ratio and break-even.
"""
from __future__ import annotations

import hashlib
import json
import math
import multiprocessing as mp
import pathlib
import statistics as st
import time

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.lodo_meta_evolver_v5 import V5_BASE_ARCHITECTURES
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
META, TB = 2400, 720
CM_REF = 26000.0
BUDGET = 1.10 * CM_REF
N_CONFIRM = 48


def A(n, k, seq, ar, ag, cand, th, pl, mode):
    return {"name": n, "level": 4, "mechanism": "ho7_round7_sbab",
            "screen_mode": mode, "screen_k": k, "sequential_racing": seq,
            "max_arity": ar, "agnostic_synergy": ag, "cumulative_refine": True,
            "thompson_bandit": th, "plateau_early_stop": pl, "cand_cap": cand}


NEW = [
    A("V_A", 2, False, 3, False, 6, False, True, "full_batch"),
    A("V_B", 2, False, 2, True, 6, False, True, "full_batch"),
    A("V_C", 4, False, 3, True, 10, True, False, "entropy_strata"),
    A("V_D", 3, False, 2, True, 8, False, True, "interleaved_fixed"),
    A("V_E", 5, False, 3, True, 12, True, False, "entropy_strata"),
    A("V_F", 3, False, 2, False, 6, False, True, "full_batch"),
    A("V_G", 2, False, 1, True, 6, False, False, "entropy_strata"),
    A("V_H", 6, False, 3, False, 12, False, False, "interleaved_fixed"),
    A("V_I", 2, False, 3, True, 8, True, False, "full_batch"),
    A("V_J", 4, False, 2, False, 8, False, True, "entropy_strata"),
    A("V_K", 2, False, 2, False, 6, False, True, "full_batch"),
    A("V_L", 3, False, 3, True, 10, False, True, "entropy_strata"),
]
BY = {a["name"]: a for a in NEW}
Q = V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"]


def bjob(arg):
    name, seed = arg
    try:
        r = run_budgeted((name, seed, BY[name], META, TB))
        return {"name": name, "seed": seed, "solve": r["unseen_5dom_solve"],
                "ops": r["full_ops"], "fp": r["false_positives"]}
    except Exception as exc:
        return {"name": name, "seed": seed, "error": f"{type(exc).__name__}: {exc}"}


def cjob(arg):
    label, seed = arg
    try:
        if label == "SELECTED":
            return run_budgeted((label, seed, BY[_SEL], META, TB))
        r = run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC", seed, Q, Q))
        r["arm"] = "COMPUTE_MATCHED"
        return r
    except Exception as exc:
        return {"arm": label, "seed": seed, "error": f"{type(exc).__name__}: {exc}"}


_SEL = None


def summ(rows, names):
    acc = {}
    for r in rows:
        if not r or "solve" not in r or r["name"] not in names:
            continue
        acc.setdefault(r["name"], []).append(r)
    return {n: {"solve": st.fmean(x["solve"] for x in rs),
                "ops": st.fmean(x["ops"] for x in rs), "n": len(rs)}
            for n, rs in acc.items()}


def main():
    t0 = time.time()
    pre = {
        "schema": "cain42.rsi_ho7.sbab.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": (
            "A staged budget-aware board at meta 2400 / task 720 finds the "
            "same best-within-budget architecture as a full 12x8 board at "
            "<= 55% of its operations."
        ),
        "architectures": NEW, "meta_budget": META, "task_budget": TB,
        "cm_ref_ops": CM_REF, "ops_budget": round(BUDGET, 1),
        "schedule": {"s1": [2, 12, 8], "s2": [1, 8, 4], "s3": [2, 4, 2],
                     "s4": [3, 2, 2]},
        "primary": {"criteria": ["top1_match", "cost_ratio < 0.55"],
                    "confirm": {"sesoi": 0.03, "max_ops_ratio": 1.10,
                                "require_zero_fp": True}},
    }
    pp = OUT / "RSI_HO7_SBAB_ROUND7_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    seeds = [999701 + i for i in range(8)]
    alive = [a["name"] for a in NEW]
    used = {n: 0 for n in alive}
    log = []
    rows = []
    stages = [(2, 8), (1, 4), (2, 2), (3, 2)]
    for si, (add, keep) in enumerate(stages):
        jobs = [(n, seeds[used[n] + k]) for n in alive
                for k in range(add) if used[n] + k < len(seeds)]
        with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
            got = pool.map(bjob, jobs, chunksize=1)
        rows.extend(got)
        for n in alive:
            used[n] += add
        s = summ(rows, set(alive))
        ranked = sorted(s, key=lambda n: -s[n]["solve"])
        # Budget filter only once each arm has >=4 seeds, to avoid single-seed
        # ops noise (the failure mode of the earlier CASHA attempt).
        if used[alive[0]] >= 4:
            ranked = [n for n in ranked if s[n]["ops"] <= BUDGET]
        keep_n = ranked[:keep]
        log.append({"stage": si + 1, "add_seeds": add,
                    "seeds_per_arm": used[alive[0]], "alive_in": alive,
                    "ranked": ranked, "keep": keep_n,
                    "scores": {n: {"solve": round(s[n]["solve"], 4),
                                   "ops": round(s[n]["ops"]),
                                   "n": s[n]["n"]} for n in s}})
        alive = keep_n
        if len(alive) <= 1:
            break

    s = summ(rows, set(alive))
    if not s:
        raise RuntimeError("SBAB eliminated every arm")
    selected = max(s, key=lambda n: s[n]["solve"])

    # Oracle: full 12 x 8 board (analysis only, not charged to the selector).
    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        full_rows = pool.map(bjob, [(n, sd) for n in BY for sd in seeds],
                             chunksize=1)
    full = summ(full_rows, set(BY))
    eligible = [n for n in full if full[n]["ops"] <= BUDGET]
    oracle = max(eligible, key=lambda n: full[n]["solve"])

    board_cost = sum(r["ops"] for r in rows if r and "ops" in r)
    full_cost = sum(r["ops"] for r in full_rows if r and "ops" in r)
    payload = {
        "schema": "cain42.rsi_ho7.sbab.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa,
        "stage_log": log, "selected": selected, "oracle": oracle,
        "top1_match": selected == oracle,
        "sbab_cost": round(board_cost, 1),
        "full_board_cost": round(full_cost, 1),
        "cost_ratio": round(board_cost / full_cost, 4),
        "board": {n: {"solve": round(full[n]["solve"], 4),
                      "ops": round(full[n]["ops"])} for n in full},
        "raw_rows": rows, "raw_full_rows": full_rows,
        "wall_seconds": round(time.time() - t0, 1),
    }
    print(json.dumps({k: payload[k] for k in
                      ("stage_log", "selected", "oracle", "top1_match",
                       "sbab_cost", "full_board_cost", "cost_ratio")}, indent=1))

    if selected != oracle:
        payload["confirm_status"] = "NOT_RUN_TOP1_MISMATCH"
        (OUT / "RSI_HO7_SBAB_ROUND7.json").write_text(json.dumps(payload, indent=2) + "\n")
        return

    global _SEL
    _SEL = selected
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    ss, i = [], 0
    while len(ss) < N_CONFIRM:
        x = int.from_bytes(hashlib.sha256(b + b"ho7sbab" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 3800000
        if x not in ss:
            ss.append(x)
        i += 1
    cpre = {
        "schema": "cain42.rsi_ho7.sbab_confirm.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "selected_arch": BY[selected], "sbab_cost": round(board_cost, 1),
        "n_seeds": N_CONFIRM, "randomness_beacon": dr, "seeds": ss,
        "primary": {"contrast": "SELECTED - COMPUTE_MATCHED", "sesoi": 0.03,
                    "max_ops_ratio": 1.10, "require_zero_fp": True},
    }
    cp = OUT / "RSI_HO7_SBAB_ROUND7_CONFIRM_PREREGISTRATION.json"
    cp.write_text(json.dumps(cpre, indent=2) + "\n")
    cts_ok, ctsa = tsr_stamp(cp)

    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        crow = pool.map(cjob, [(l, sd) for l in ("SELECTED", "COMPUTE_MATCHED")
                               for sd in ss], chunksize=1)
    by = {}
    for r in crow:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    d = [by["SELECTED"][x]["unseen_5dom_solve"] - by["COMPUTE_MATCHED"][x]["unseen_5dom_solve"] for x in ss]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    per_task = st.fmean(by["SELECTED"][x]["full_ops"] for x in ss)
    cm_ops = st.fmean(by["COMPUTE_MATCHED"][x]["full_ops"] for x in ss)
    fp = sum(by["SELECTED"][x]["false_positives"] for x in ss)
    ratio100 = (board_cost + 100 * per_task) / (100 * cm_ops)
    den = 1.10 * cm_ops - per_task
    be = math.ceil(board_cost / den) if den > 0 else None
    passed = bool(m >= 0.03 and m - 2.010 * se > 0 and per_task / cm_ops <= 1.10 and fp == 0)
    payload["confirm"] = {
        "selected": selected, "mean_diff": round(m, 6),
        "ci95": [round(m - 2.010 * se, 6), round(m + 2.010 * se, 6)],
        "wins": sum(1 for x in d if x > 0), "losses": sum(1 for x in d if x < 0),
        "per_task_ops_ratio": round(per_task / cm_ops, 4), "fp": fp,
        "lifecycle_ratio_N100": round(ratio100, 4), "break_even_N": be,
        "rfc3161_verified": cts_ok, "tsa": ctsa,
        "verdict": "SBAB_SUPPORTED" if passed else "SBAB_NOT_SUPPORTED",
    }
    payload["raw_confirm_rows"] = crow
    (OUT / "RSI_HO7_SBAB_ROUND7.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload["confirm"], indent=1))


if __name__ == "__main__":
    main()
