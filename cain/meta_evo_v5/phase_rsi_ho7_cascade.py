"""Anytime budget cascade: run a cheap pass first; only unsolved tasks get the
full pass. The full pass uses the same RNG as the direct arm, so its outcome is
reproduced exactly; the cascade is therefore a capability superset of the direct
arm by construction, and costs less whenever the cheap pass solves a task for
less than the full pass would.

Arms (same meta phase, same seeds, same protected tasks):
  DIRECT600  : one pass at task budget 600
  CASCADE    : pass at 300; unsolved tasks re-run at 600 (same RNG as DIRECT600)
  CM         : universal nonrecursive control

Primary:
  P1 non-inferiority: CASCADE - DIRECT600 >= 0
  P2 efficiency:      ops(CASCADE) / ops(DIRECT600) <= 0.85
  P3 vs control:      CASCADE - CM >= 0.03, ops <= 1.10, 0 FP
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import multiprocessing as mp
import pathlib
import random
import statistics as st
import time

from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp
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
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    V5_BASE_ARCHITECTURES,
    draw_probes_v5,
    run_v5_meta_step,
)
from cain.meta_evo_v5.universal_nonrec_control_v5 import run_universal_nonrecursive_search

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
META, TB_HI, TB_LO, N = 5200, 600, 300, 32
M2 = V5_BASE_ARCHITECTURES["L4_M2_CURRICULUM_RACING"]


def learn_map(seed, ev, bid):
    gate = GovernanceGate()
    cur_m = copy.deepcopy(M0_EL_WEAK)
    bstate = {}
    ops = fps = 0
    for gen in range(1, 4):
        probes = draw_probes_v5(seed, gen, UNSEEN_5_DOMAINS, n_probes=8,
                                tag="ho7_budget_meta")
        rec = run_v5_meta_step(
            copy.deepcopy(M2), cur_m, probes, TB_HI, META, seed, gen,
            random.Random(f"ho7b|M2|{META}|{seed}|g{gen}"),
            gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
        )
        ops += rec["meta_ops"]
        fps += rec["false_positives"]
        if rec["adopted"] is not None:
            cur_m = rec["adopted"]
    return cur_m, ops, fps


def run_arm(arg):
    label, seed = arg
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(label)
    cur_m, meta_ops, fps = learn_map(seed, ev, bid)

    eval_ops = solved = total = 0
    low_only = 0
    for dom in UNSEEN_5_DOMAINS:
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7_final_5unseen")
            hi_rng = random.Random(f"ho7c|hi|{seed}|{dom}|{sp['id']}")
            if label == "CM":
                r = run_universal_nonrecursive_search(
                    inst, budget_ops=760,
                    rng=random.Random(f"ho7c|cm|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid)
                eval_ops += r["total_ops"]
                fps += r["false_positives"]
                solved += 1 if r["solved"] else 0
                total += 1
                continue

            if label == "DIRECT600":
                r = attempt_empty_library_discovery_v4(
                    inst, cur_m, TB_HI, hi_rng, evaluator=ev, blind_id=bid)
                eval_ops += r["total_ops"]
                fps += r["false_positives"]
                solved += 1 if r["solved"] else 0
                total += 1
                continue

            # CASCADE
            r_lo = attempt_empty_library_discovery_v4(
                inst, cur_m, TB_LO,
                random.Random(f"ho7c|lo|{seed}|{dom}|{sp['id']}"),
                evaluator=ev, blind_id=bid)
            eval_ops += r_lo["total_ops"]
            fps += r_lo["false_positives"]
            if r_lo["solved"]:
                solved += 1
                low_only += 1
                total += 1
                continue
            r_hi = attempt_empty_library_discovery_v4(
                inst, cur_m, TB_HI, hi_rng, evaluator=ev, blind_id=bid)
            eval_ops += r_hi["total_ops"]
            fps += r_hi["false_positives"]
            solved += 1 if r_hi["solved"] else 0
            total += 1

    return {"arm": label, "seed": seed, "solve": round(solved / max(1, total), 6),
            "low_only": low_only, "meta_ops": meta_ops, "eval_ops": eval_ops,
            "full_ops": meta_ops + eval_ops, "false_positives": fps,
            "wall_seconds": round(time.perf_counter() - t0, 3)}


def main():
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < N:
        s = int.from_bytes(hashlib.sha256(b + b"ho7cascade" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 4300000
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {
        "schema": "cain42.rsi_ho7.cascade.v1",
        "status_line": STATUS,
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hypothesis": (
            "A 300->600 budget cascade is non-inferior to a direct 600 pass and "
            "uses <= 0.85x its operations, while still beating CM by >=0.03 at "
            "<=1.10x ops."
        ),
        "arms": ["DIRECT600", "CASCADE", "CM"],
        "meta_budget": META, "tb_low": TB_LO, "tb_high": TB_HI,
        "n_seeds": N, "randomness_beacon": dr, "seeds": seeds,
        "primary": {"P1": "CASCADE - DIRECT600 >= 0",
                    "P2": "ops(CASCADE)/ops(DIRECT600) <= 0.85",
                    "P3": "CASCADE - CM >= 0.03 and ops <= 1.10 and FP=0"},
    }
    pp = OUT / "RSI_HO7_CASCADE_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pp)

    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(run_arm, [(l, s) for l in pre["arms"] for s in seeds], chunksize=1)
    by = {}
    for r in rows:
        if r and "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    v = lambda a, k: [by[a][s][k] for s in seeds]

    def paired(a, c):
        d = [x - y for x, y in zip(v(a, "solve"), v(c, "solve"))]
        m, sd = st.fmean(d), st.stdev(d)
        se = sd / math.sqrt(len(d))
        return {"n": len(d), "mean": round(m, 6),
                "ci95": [round(m - 2.042 * se, 6), round(m + 2.042 * se, 6)],
                "wins": sum(1 for x in d if x > 0), "losses": sum(1 for x in d if x < 0)}

    p1 = paired("CASCADE", "DIRECT600")
    p3 = paired("CASCADE", "CM")
    ops_cascade = st.fmean(v("CASCADE", "full_ops"))
    ops_direct = st.fmean(v("DIRECT600", "full_ops"))
    ops_cm = st.fmean(v("CM", "full_ops"))
    fp = sum(v("CASCADE", "false_positives")) + sum(v("DIRECT600", "false_positives"))
    p2 = ops_cascade / ops_direct
    passed = bool(p1["mean"] >= -1e-9 and p2 <= 0.85 and
                  p3["mean"] >= 0.03 and p3["ci95"][0] > 0 and
                  ops_cascade / ops_cm <= 1.10 and fp == 0)

    res = {
        "schema": "cain42.rsi_ho7.cascade.results.v1",
        "status_line": STATUS,
        "prereg_sha256": hashlib.sha256(pp.read_bytes()).hexdigest(),
        "rfc3161_verified": ts_ok, "tsa": tsa, "n_seeds": N,
        "arms": {
            a: {"n": len(rs),
                "solve": round(st.fmean(r["solve"] for r in rs.values()), 6),
                "full_ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                "eval_ops": round(st.fmean(r["eval_ops"] for r in rs.values()), 1),
                "low_only_mean": round(st.fmean(r["low_only"] for r in rs.values()), 2),
                "fp": sum(r["false_positives"] for r in rs.values())}
            for a, rs in by.items()
        },
        "P1_cascade_vs_direct": p1,
        "P2_ops_ratio_cascade_direct": round(p2, 4),
        "P3_cascade_vs_cm": p3,
        "ops_ratio_cascade_cm": round(ops_cascade / ops_cm, 4),
        "fp": fp,
        "verdict": "CASCADE_SUPPORTED" if passed else "CASCADE_NOT_SUPPORTED",
        "raw_rows": rows,
    }
    (OUT / "RSI_HO7_CASCADE_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in
                      ("arms", "P1_cascade_vs_direct", "P2_ops_ratio_cascade_direct",
                       "P3_cascade_vs_cm", "ops_ratio_cascade_cm", "fp", "verdict")}, indent=1))


if __name__ == "__main__":
    main()
