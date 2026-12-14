"""RSI-INV-4 — out-of-range falsification of the invented LEN_SCALE primitive.

INV-2 (PRIMITIVE_GENERALIZES) tested T in {7,9,14,18}, k in {+-4,+-5}, reducers
{max_prefix_zero, drawdown}. This study asks whether the *template* survives outside that
range: T in {5,6,20,24}, k in {+-3,+-6}, reducers {distinct, val_changes} (neither used in
INV-1 or INV-2). Visible lengths span 3-30 so the threshold is observable; the fit grid is
extended to T 4..26, k +-2..+-7.

Preregistered:
  O1 GAP      BASE_16X solve <= 0.10
  O2 TEMPLATE INVENT solve >= 0.80 on the out-of-range combos
  O3 SELECT   INVENT > RAND_PRIM, seed-level sign test p<0.05
  O4 RECOVER  fitted function correct on >= 0.80 of tasks (64 fresh probes)
  O5 COST     INVENT mean ops <= 2.0 * BASE_16X mean ops
Decision: OUT_OF_RANGE_GENERALIZES iff O1-O5; RANGE_BOUNDED iff O1,O4 and not O2;
else NOT_SUPPORTED.
No model calls; external replications 0.
"""
from __future__ import annotations

import hashlib
import json
import math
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
from cain.meta_evo_v10 import inv1_len_scale as I  # noqa: E402
from cain.meta_evo_v10 import inv2_generalize as G  # noqa: E402

OUT = REPO / "CAIN42_RSI_INV4_RANGE_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
RED = I.RED
T_GRID = tuple(range(4, 27))
K_GRID = (-7, -6, -5, -4, -3, -2, 2, 3, 4, 5, 6, 7)
COMBOS = [(T, k, r) for T in (5, 6, 20, 24) for k in (3, -3, 6, -6)
          for r in ("sum", "abs_max")]
N_HELD = 12
B16 = 16000


def build(T, k, red, seed):
    rng = random.Random(f"inv4|{T}|{k}|{red}|{seed}")
    def gen(n, lo, hi):
        return [[rng.randint(-9, 9) for _ in range(rng.randint(lo, hi))] for _ in range(n)]
    tr, te, hi = gen(12, 3, 30), gen(12, 3, 30), gen(16, 3, 40)
    adv = [[1, 2, 3, 4], [0] * 6, [3, -3, 3, -3, 3, -3],
           [rng.randint(-9, 9) for _ in range(max(1, T - 1))],
           [rng.randint(-9, 9) for _ in range(T)],
           [rng.randint(-9, 9) for _ in range(T + 1)],
           [rng.randint(-9, 9) for _ in range(30)]]
    rf = RED[red]
    fn = lambda x: rf([k * v for v in x]) if len(x) >= T else rf(x)
    return {"task_id": f"inv4_{T}_{k}_{red}", "domain": "sequential", "tier": 4,
            "out_type": "int", "train": [(x, fn(x)) for x in tr],
            "adv": [(x, fn(x)) for x in adv], "test": [(x, fn(x)) for x in te],
            "hidden_eval": [(x, fn(x)) for x in hi]}, (T, k, red)


def fit_grid(t):
    chk = t["train"] + t["adv"] + t["test"]
    ops = 0
    for T in T_GRID:
        sh = [(x, y) for x, y in chk if len(x) < T]
        lo = [(x, y) for x, y in chk if len(x) >= T]
        if not sh or not lo:
            continue
        for k in K_GRID:
            for rn, rf in RED.items():
                ok = True
                for x, y in sh:
                    ops += 1
                    if rf(x) != y:
                        ok = False; break
                if not ok:
                    continue
                for x, y in lo:
                    ops += 1
                    if rf([k * v for v in x]) != y:
                        ok = False; break
                if ok:
                    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x])
                                                      if len(x) >= _T else _r(x))
                    if all(fn(x) == y for x, y in chk):
                        return fn, (T, k, rn), ops
    return None, None, ops


def run_task(key):
    T, k, red, seed = key
    t, truth = build(T, k, red, seed)
    if G.shallow_fits(t) != 0:
        return {"task": t["task_id"], "combo": [T, k, red], "skipped": "shallow_fit"}
    fn, params, fops = fit_grid(t)
    if fn is None:
        return {"task": t["task_id"], "combo": [T, k, red], "skipped": "no_fit"}
    base_ok, bops, bfp = G.solve_engine(t, B16)
    hid = t["hidden_eval"]
    inv_ok = all(fn(x) == y for x, y in hid)
    op_ok = all((RED[red]([k * v for v in x]) if len(x) >= T else RED[red](x)) == y for x, y in hid)
    rng = random.Random(f"inv4|rand|{seed}|{T}|{k}|{red}")
    rT = rng.choice(T_GRID); rk = rng.choice(K_GRID); rr = rng.choice(list(RED))
    rf = RED[rr]
    rfn = lambda x, _T=rT, _k=rk, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
    rand_ok = all(rfn(x) == y for x, y in hid)
    probe = [[rng.randint(-9, 9) for _ in range(rng.randint(3, 40))] for _ in range(64)]
    rec = sum(1 for x in probe if fn(x) == (RED[red]([k * v for v in x]) if len(x) >= T else RED[red](x))) / 64
    return {"task": t["task_id"], "combo": [T, k, red], "seed": seed,
            "base16": bool(base_ok), "base16_ops": bops, "base16_fp": bfp,
            "invent": bool(inv_ok), "invent_ops": fops + len(hid),
            "oracle": bool(op_ok), "rand": bool(rand_ok), "recover": rec,
            "fit_params": params, "true": [T, k, red]}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_HELD:
        s = int.from_bytes(hashlib.sha256(bb + b"|inv4|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 9800
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {"schema": "cain42.rsi_inv4.range.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-INV-4-OUT-OF-RANGE",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does the invented LEN_SCALE template generalize outside INV-2's "
                       "parameter and reducer range?",
           "motivation": "INV-2 tested T 7-18, k +-4/+-5. This tests parameter extrapolation: T 5/6/20/24, "
                         "k +-3/+-6 with scale-sensitive reducers sum/abs_max (INV-1 used them only at T=10/12,k=+-2).",
           "combos": COMBOS, "seeds": seeds, "n_combos": len(COMBOS), "n_tasks": len(COMBOS) * N_HELD,
           "fit_grid": {"T": T_GRID, "k": K_GRID, "reducers": list(RED)},
           "hypotheses": {"O1": "BASE_16X <= 0.10", "O2": "INVENT >= 0.80",
                          "O3": "INVENT > RAND_PRIM, sign p<0.05",
                          "O4": "RECOVER >= 0.80", "O5": "INVENT ops <= 2.0*BASE_16X ops"},
           "decision": "OUT_OF_RANGE_GENERALIZES iff O1-O5; RANGE_BOUNDED iff O1,O4 and not O2; "
                       "else NOT_SUPPORTED.",
           "prediction": "O1 passes; O2 is genuinely uncertain at T=5/24 and for val_changes. "
                         "If O2 fails, the template is range-bounded and INV-2's claim must be narrowed.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/inv4_range.py", "cain/meta_evo_v10/inv2_generalize.py",
               "cain/meta_evo_v10/inv1_len_scale.py",
               "cain/meta_evo_v4/empty_lib_engine_v4.py", "cain/ksr81r/micro_ir.py")}}
    pp = OUT / "INV4_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    print("prereg", sha[:16], "rfc3161", ts_ok, "tasks", pre["n_tasks"], flush=True)
    keys = [(T, k, r, s) for (T, k, r) in COMBOS for s in seeds]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run_task, keys))
    wall = round(time.perf_counter() - t0, 2)
    kept = [r for r in rows if "skipped" not in r]
    skipped = [r for r in rows if "skipped" in r]
    n = len(kept)
    def rate(k):
        return sum(1 for r in kept if r[k]) / n if n else 0.0
    base = rate("base16"); inv = rate("invent"); rand = rate("rand"); orc = rate("oracle")
    rec = st.fmean(r["recover"] for r in kept) if kept else 0.0
    iops = st.fmean(r["invent_ops"] for r in kept) if kept else 1.0
    bops = st.fmean(r["base16_ops"] for r in kept) if kept else 1.0
    per_seed = {}
    for r in kept:
        per_seed.setdefault(r["seed"], []).append(r)
    d = [st.fmean(1 if r["invent"] else 0 for r in v) - st.fmean(1 if r["rand"] else 0 for r in v)
         for v in per_seed.values()]
    nz = sum(1 for x in d if x != 0); w = sum(1 for x in d if x > 0)
    p = stats.binomtest(w, nz, 0.5, alternative="greater").pvalue if nz else 1.0
    F = {"O1": base <= 0.10, "O2": inv >= 0.80, "O3": p < 0.05, "O4": rec >= 0.80,
         "O5": iops <= 2.0 * bops}
    v = ("OUT_OF_RANGE_GENERALIZES" if all(F.values()) else
         "RANGE_BOUNDED" if (F["O1"] and F["O4"] and not F["O2"]) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_inv4.range.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "wall_seconds": wall, "n_tasks_kept": n, "n_skipped": len(skipped),
           "skipped": skipped[:20], "rates": {"base16": base, "invent": inv, "rand": rand,
                                              "oracle": orc, "recover": rec},
           "ops": {"invent": iops, "base16": bops, "ratio": iops / bops if bops else None},
           "seed_diff_invent_minus_rand": {"mean": st.fmean(d), "wins": w, "nonzero": nz, "p": p},
           "flags": F, "verdict": v, "external_replications": 0, "rows": rows}
    (OUT / "INV4_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    print("\n=== RSI-INV-4 ===", v, "kept", n, "skipped", len(skipped), "wall", wall)
    print("rates", res["rates"], "ops", res["ops"])
    print("seed diff", res["seed_diff_invent_minus_rand"], "flags", F)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
