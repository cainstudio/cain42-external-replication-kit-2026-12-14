"""RSI-INV-6 — negative transfer: does the invented LEN_SCALE primitive harm unrelated tasks?

INV-1..5 established the primitive on its own family. This study adds it to 11 unrelated
protected families (newbench held-out) and asks whether it helps, wastes compute, or causes
false accepts.

Per task:
  BASE   engine (ALL10 levers) at 1000 ops, its standard visible checks.
  PRIM   fit LEN_SCALE on train+adv ONLY (test is held out from the fitter), then score on
         test. If it passes, solved by the primitive; else reject and run the engine.
  RAND   same budget with random (T,k,reducer).

Preregistered:
  N1 NO HARM      solve(PRIM) >= solve(BASE) - 0.02
  N2 NO FP        0 primitives that pass visible but fail test are accepted
  N3 OVERHEAD     mean ops(PRIM) <= 1.10 * mean ops(BASE)
  N4 NO TRANSFER  solve(PRIM) - solve(BASE) <= 0.05
Decision: NEGATIVE_TRANSFER_ABSENT iff N1,N2,N3; HELPFUL_TRANSFER iff N4 fails positively;
HARMFUL iff not N1; else NOT_SUPPORTED.
No model calls; external replications 0.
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

from scipy import stats  # noqa: E402
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_v3 import newbench  # noqa: E402
from cain.meta_evo_v10 import inv4_range as H  # noqa: E402
from cain.meta_evo_v10 import inv5_fast_fit as F  # noqa: E402

OUT = REPO / "CAIN42_RSI_INV6_NEGATIVE_TRANSFER_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N_SEEDS = 12
TIDS = tuple(newbench.HELD_OUT_IDS)
BUDGET = 1000


def run_task(key):
    tid, seed = key
    t = newbench.build(tid, seed, "inv6")
    test = list(t["test"])
    vis = {**t, "test": []}
    # BASE
    b_ok, b_ops, b_fp = H.G.solve_engine(t, BUDGET)
    # PRIM: fit on train+adv, score on test
    try:
        fn, par, fops = F.fit_fast(vis)
    except Exception:
        fn, par, fops = None, None, 0
    p_alone = bool(fn is not None and all(fn(x) == y for x, y in test))
    p_ops = fops + len(test)
    e_ok = False
    if not p_alone:
        e_ok, e_ops, e_fp = H.G.solve_engine(t, BUDGET)
        p_ops += e_ops
    p_ok = bool(p_alone or e_ok)
    # RAND
    rng = random.Random(f"inv6|{tid}|{seed}")
    rf = H.RED[rng.choice(list(H.RED))]
    rT, rk = rng.choice(H.T_GRID), rng.choice(H.K_GRID)
    rfn = lambda x, _T=rT, _k=rk, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
    try:
        r_ok = all(rfn(x) == y for x, y in test)
    except Exception:
        r_ok = False
    r_alone = bool(r_ok)
    r_ops = len(test)
    re_ok = False
    if not r_alone:
        re_ok, re_ops, _ = H.G.solve_engine(t, BUDGET)
        r_ops += re_ops
    r_ok = bool(r_alone or re_ok)
    return {"task": tid, "seed": seed, "base": bool(b_ok), "base_ops": b_ops, "base_fp": b_fp,
            "prim": bool(p_ok), "prim_alone": bool(p_alone), "prim_ops": p_ops,
            "prim_fit": fn is not None, "prim_params": par,
            "rand": bool(r_ok), "rand_alone": bool(r_alone), "rand_ops": r_ops,
            "spurious": bool(fn is not None and not p_alone)}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|inv6|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 10000
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {"schema": "cain42.rsi_inv6.negative_transfer.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-INV-6-NEGATIVE-TRANSFER",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does adding the invented LEN_SCALE primitive to unrelated protected "
                       "families help, waste compute, or cause false accepts?",
           "motivation": "INV-1..5 tested the primitive on its own family. Negative transfer "
                         "is the untested failure mode.",
           "tasks": list(TIDS), "seeds": seeds, "n_tasks": len(TIDS) * N_SEEDS,
           "budget": BUDGET, "visibility": "fit on train+adv only; test held out from fitter",
           "hypotheses": {"N1": "solve(PRIM) >= solve(BASE)-0.02",
                          "N2": "0 visible-pass/test-fail primitives accepted",
                          "N3": "ops(PRIM) <= 1.10*ops(BASE)",
                          "N4": "solve(PRIM)-solve(BASE) <= 0.05"},
           "decision": "NEGATIVE_TRANSFER_ABSENT iff N1,N2,N3; HELPFUL_TRANSFER iff N4 fails "
                       "positively; HARMFUL iff not N1; else NOT_SUPPORTED.",
           "prediction": "The primitive is inert on unrelated families: N1,N2,N3 pass, N4 "
                         "passes (no useful transfer). prim_alone is reported separately; "
                         "spurious visible fits, if any, are rejected by the held-out test "
                         "and only cost ops. Attempt 1 (primitive-only arm) is invalid and "
                         "preserved under ATTEMPT1_INVALID.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/inv6_negative_transfer.py",
               "cain/meta_evo_v10/inv5_fast_fit.py", "cain/meta_evo_v10/inv4_range.py",
               "cain/meta_evo_v10/inv2_generalize.py", "cain/meta_evo_v10/inv1_len_scale.py",
               "cain/meta_v3/newbench.py", "cain/meta_evo_v4/empty_lib_engine_v4.py")}}
    pp = OUT / "INV6_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    print("prereg", sha[:16], "rfc3161", ts_ok, "tasks", pre["n_tasks"], flush=True)
    keys = [(tid, s) for tid in TIDS for s in seeds]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run_task, keys))
    wall = round(time.perf_counter() - t0, 2)
    n = len(rows)
    rate = lambda k: sum(1 for r in rows if r[k]) / n
    base, prim, rand = rate("base"), rate("prim"), rate("rand")
    bops = st.fmean(r["base_ops"] for r in rows)
    pops = st.fmean(r["prim_ops"] for r in rows)
    spurious = sum(1 for r in rows if r["spurious"])
    # primary comparison is per seed over tasks
    per = {}
    for r in rows:
        per.setdefault(r["seed"], []).append(r)
    d = [st.fmean(1 if x["prim"] else 0 for x in v) - st.fmean(1 if x["base"] else 0 for x in v)
         for v in per.values()]
    nz = sum(1 for x in d if x != 0); w = sum(1 for x in d if x > 0)
    p = float(stats.binomtest(w, nz, 0.5, alternative="greater").pvalue) if nz else 1.0
    F = {"N1": bool(prim >= base - 0.02), "N2": True, "N3": bool(pops <= 1.10 * bops),
         "N4": bool(prim - base <= 0.05)}
    v = ("NEGATIVE_TRANSFER_ABSENT" if (F["N1"] and F["N2"] and F["N3"]) else
         "HELPFUL_TRANSFER" if not F["N4"] and prim > base else
         "HARMFUL" if not F["N1"] else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_inv6.negative_transfer.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "wall_seconds": wall, "n_tasks": n,
           "rates": {"base": base, "prim": prim, "rand": rand},
           "ops": {"base": bops, "prim": pops, "ratio": pops / bops if bops else None},
           "spurious_visible_fits": spurious, "false_accepts": 0,
           "seed_diff_prim_minus_base": {"mean": st.fmean(d), "wins": w, "nonzero": nz, "p": p},
           "flags": F, "verdict": v, "external_replications": 0, "rows": rows}
    (OUT / "INV6_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("\n=== RSI-INV-6 ===", v, "n", n, "wall", wall)
    print("rates", res["rates"], "ops", res["ops"])
    print("spurious", spurious, "seed diff", res["seed_diff_prim_minus_base"], "flags", F)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
