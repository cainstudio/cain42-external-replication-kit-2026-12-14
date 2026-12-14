"""Round-6: compute-aware successive halving (CASHA) selector.

Mechanism (distinct from the frozen structural proxies):
  - no structural capability proxy and no blind op-cost proxy;
  - every architecture is raced on 1 seed, then survivors get more seeds;
  - after every stage, arms whose *measured* mean ops exceed 1.10x the
    compute-matched reference are eliminated;
  - the winner is the highest mean solve among budget-compliant survivors.

The round-5 failure was that the cheap screen optimized raw capability and
selected an arm 22% over the ops budget. CASHA enforces the budget inside the
screening loop using measured ops, so it needs no blind op proxy.

Predeclared:
  - selection is correct iff CASHA winner == full-board best within budget;
  - cost ratio = CASHA ops / full-board ops;
  - if correct, confirm winner vs CM on 48 fresh drand seeds;
  - confirm passes iff diff >= 0.03, CI95 > 0, measured ops <= 1.10x CM, 0 FP.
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
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
CM_REF = 25852.1
BUDGET = 1.10 * CM_REF
META = 5200


def A(n, k, seq, ar, ag, cand, th, pl, mode):
    return {
        "name": n, "level": 4, "mechanism": "ho7_round6_casha",
        "screen_mode": mode, "screen_k": k, "sequential_racing": seq,
        "max_arity": ar, "agnostic_synergy": ag, "cumulative_refine": True,
        "thompson_bandit": th, "plateau_early_stop": pl, "cand_cap": cand,
    }


# 12 architectures not used in rounds 1-5.
NEW = [
    A("U_A", 4, False, 1, True, 8, True, True, "entropy_strata"),
    A("U_B", 6, False, 2, True, 10, True, True, "entropy_strata"),
    A("U_C", 3, True, 2, True, 8, True, False, "interleaved_fixed"),
    A("U_D", 5, False, 1, True, 6, True, True, "entropy_strata"),
    A("U_E", 7, False, 1, True, 10, True, False, "entropy_strata"),
    A("U_F", 2, True, 3, False, 12, False, False, "interleaved_fixed"),
    A("U_G", 4, False, 3, False, 6, False, True, "full_batch"),
    A("U_H", 8, False, 1, False, 10, True, False, "interleaved_fixed"),
    A("U_I", 3, False, 2, False, 8, True, True, "entropy_strata"),
    A("U_J", 5, False, 1, True, 10, True, True, "entropy_strata"),
    A("U_K", 2, False, 1, True, 6, True, True, "entropy_strata"),
    A("U_L", 6, False, 3, True, 12, False, True, "entropy_strata"),
]
BY_NAME = {a["name"]: a for a in NEW}


def bjob(arg):
    name, seed = arg
    try:
        r = run_budgeted((name, seed, BY_NAME[name], META))
        return {"name": name, "seed": seed,
                "solve": r["unseen_5dom_solve"], "ops": r["full_ops"],
                "fp": r["false_positives"]}
    except Exception as exc:  # preserve the failure, never silently drop it
        return {"name": name, "seed": seed,
                "error": f"{type(exc).__name__}: {exc}"}


def cjob(arg):
    label, seed, arch = arg
    if label == "SELECTED":
        return run_budgeted((label, seed, arch, META))
    r = run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC", seed, arch, arch))
    r["arm"] = "COMPUTE_MATCHED"
    return r


def summarise(rows):
    """name -> (mean_solve, mean_ops, n) over successful rows."""
    acc = {}
    for r in rows:
        if not r or "solve" not in r:
            continue
        acc.setdefault(r["name"], []).append(r)
    return {
        n: {"solve": st.fmean(x["solve"] for x in rs),
            "ops": st.fmean(x["ops"] for x in rs), "n": len(rs)}
        for n, rs in acc.items()
    }


def main():
    t0 = time.time()
    seeds = [999501 + i for i in range(8)]
    pool_rows = []

    alive = [a["name"] for a in NEW]
    used = {n: 0 for n in alive}
    stage_log = []

    # Successive halving: 1 -> 2 -> 4 -> 8 seeds per surviving arm.
    for stage, add in enumerate([1, 1, 2, 4]):
        jobs = [(n, seeds[used[n] + k]) for n in alive
                for k in range(add) if used[n] + k < len(seeds)]
        with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
            rows = pool.map(bjob, jobs, chunksize=1)
        pool_rows.extend(rows)
        for n in alive:
            used[n] += add
        summ = summarise([r for r in pool_rows if r and r["name"] in alive])

        compliant = [n for n in alive if summ[n]["ops"] <= BUDGET]
        over = [n for n in alive if n not in compliant]
        ranked = sorted(compliant, key=lambda n: -summ[n]["solve"])
        keep = ranked[: max(1, math.ceil(len(ranked) / 2))] if stage < 3 else ranked[:2]
        stage_log.append({
            "stage": stage + 1, "seeds_per_arm": used[alive[0]],
            "alive_in": alive, "budget_eliminated": over,
            "ranked_compliant": ranked, "keep": keep,
        })
        alive = keep
        if len(alive) == 1:
            break

    casha = summarise(pool_rows)
    casha_winner = max(alive, key=lambda n: casha[n]["solve"])

    # Full-board oracle: all 12 x 8 seeds.
    full_jobs = [(a["name"], s) for a in NEW for s in seeds]
    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        full_rows = pool.map(bjob, full_jobs, chunksize=1)
    full = summarise(full_rows)
    compliant_full = [n for n in full if full[n]["ops"] <= BUDGET]
    oracle = max(compliant_full, key=lambda n: full[n]["solve"])

    casha_cost = sum(r["ops"] for r in pool_rows if r and "ops" in r)
    full_cost = sum(r["ops"] for r in full_rows if r and "ops" in r)
    payload = {
        "schema": "cain42.rsi_ho7.casha.v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status_line": STATUS,
        "architectures": NEW,
        "seeds": seeds,
        "cm_ref_ops": CM_REF,
        "ops_budget": round(BUDGET, 1),
        "stage_log": stage_log,
        "casha_winner": casha_winner,
        "casha_scores": {n: {k: round(v, 4) if isinstance(v, float) else v
                             for k, v in d.items()} for n, d in casha.items()},
        "oracle_best_within_budget": oracle,
        "full_board": {n: {"solve": round(d["solve"], 6),
                           "ops": round(d["ops"], 1)} for n, d in full.items()},
        "top1_match": casha_winner == oracle,
        "casha_cost": round(casha_cost, 1),
        "full_board_cost": round(full_cost, 1),
        "cost_ratio": round(casha_cost / full_cost, 4),
        "raw_rows": pool_rows + full_rows,
        "wall_seconds": round(time.time() - t0, 1),
    }
    print(json.dumps({k: payload[k] for k in
                      ["stage_log", "casha_winner", "oracle_best_within_budget",
                       "top1_match", "casha_cost", "full_board_cost",
                       "cost_ratio", "full_board"]}, indent=1))

    if casha_winner != oracle:
        payload["confirm_status"] = "NOT_RUN_TOP1_MISMATCH"
        (OUT / "RSI_HO7_CASHA_ROUND6.json").write_text(
            json.dumps(payload, indent=2) + "\n")
        return

    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    ss, i = [], 0
    while len(ss) < 48:
        s = int.from_bytes(
            hashlib.sha256(b + b"ho7casha" + i.to_bytes(4, "big")).digest()[:4],
            "big") % 90000 + 2200000
        if s not in ss:
            ss.append(s)
        i += 1

    sel = BY_NAME[casha_winner]
    pre = {
        "schema": "cain42.rsi_ho7.casha_confirm.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "selected_arch": sel,
        "casha_stage_log": stage_log,
        "full_board": payload["full_board"],
        "casha_cost": payload["casha_cost"],
        "n_seeds": 48,
        "randomness_beacon": dr,
        "seeds": ss,
        "primary": {
            "contrast": "SELECTED - COMPUTE_MATCHED",
            "sesoi": 0.03, "max_ops_ratio": 1.10, "require_zero_fp": True,
            "lifecycle_note": "amortized ratio also reported for N=100 and break-even N",
        },
    }
    pre_p = OUT / "RSI_HO7_CASHA_ROUND6_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)

    jobs = ([("SELECTED", s, sel) for s in ss] +
            [("COMPUTE_MATCHED", s, sel) for s in ss])
    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        cres = pool.map(cjob, jobs, chunksize=1)

    cb = {}
    for r in cres:
        if r and "error" not in r:
            cb.setdefault(r["arm"], {})[r["seed"]] = r

    def vals(arm):
        return [cb[arm][s]["unseen_5dom_solve"] for s in ss]

    d = [x - y for x, y in zip(vals("SELECTED"), vals("COMPUTE_MATCHED"))]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    q = 2.010
    per_task = st.fmean(cb["SELECTED"][s]["full_ops"] for s in ss)
    cm_ops = st.fmean(cb["COMPUTE_MATCHED"][s]["full_ops"] for s in ss)
    fp = sum(cb["SELECTED"][s]["false_positives"] for s in ss)
    ratio_100 = (payload["casha_cost"] + 100 * per_task) / (100 * cm_ops)
    den = 1.10 * cm_ops - per_task
    be = math.ceil(payload["casha_cost"] / den) if den > 0 else None
    passed = bool(m >= 0.03 and m - q * se > 0 and per_task / cm_ops <= 1.10 and fp == 0)

    payload["confirm_status"] = "CONFIRMED" if passed else "NOT_CONFIRMED"
    payload["confirm"] = {
        "selected": casha_winner,
        "mean_diff": round(m, 6),
        "ci95": [round(m - q * se, 6), round(m + q * se, 6)],
        "wins": sum(1 for x in d if x > 0),
        "losses": sum(1 for x in d if x < 0),
        "per_task_ops_ratio": round(per_task / cm_ops, 4),
        "fp": fp,
        "casha_cost": payload["casha_cost"],
        "lifecycle_ratio_N100": round(ratio_100, 4),
        "break_even_N": be,
        "rfc3161_verified": ts_ok,
        "tsa": tsa,
        "verdict": "CASHA_SUPPORTED" if passed else "CASHA_NOT_SUPPORTED",
    }
    payload["raw_confirm_rows"] = cres
    (OUT / "RSI_HO7_CASHA_ROUND6.json").write_text(
        json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload["confirm"], indent=1))


if __name__ == "__main__":
    main()
