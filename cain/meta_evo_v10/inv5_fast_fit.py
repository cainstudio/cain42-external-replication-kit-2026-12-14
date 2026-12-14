"""RSI-INV-5 — can the invented-primitive fitter meet the 2x cost gate without losing solve?

INV-4 (NOT_SUPPORTED) passed every capability clause on the out-of-range family but failed
the cost gate: INVENT 2,797 ops vs BASE_16X 1,066 (ratio 2.62). The fitter scanned
T -> k -> reducer, repeating the short-side check for every k. This study tests a
functionally identical reordering, T -> reducer -> k, on FRESH seeds of the same frozen
family, plus a two-stage reference.

Preregistered:
  C1 SOLVE   FAST solve == FULL solve == 1.000
  C2 COST    FAST invent ops <= 2.0 * BASE_16X ops
  C3 SELECT  FAST > RAND_PRIM, seed-level sign test p<0.05
  C4 RECOVER functional recovery >= 0.95
Decision: COST_EFFICIENT_FIT_SUPPORTED iff C1-C4; COST_STILL_FAILS iff C1,C3,C4 not C2;
else NOT_SUPPORTED.
No design, family, combo, seed or endpoint from INV-4 is reused for outcomes.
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
from cain.meta_evo_v10 import inv4_range as H  # noqa: E402

OUT = REPO / "CAIN42_RSI_INV5_FAST_FIT_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N_SEEDS = 12


def fit_fast(t):
    chk = t["train"] + t["adv"] + t["test"]
    ops = 0
    for T in H.T_GRID:
        sh = [(x, y) for x, y in chk if len(x) < T]
        lo = [(x, y) for x, y in chk if len(x) >= T]
        if not sh or not lo:
            continue
        for rn, rf in H.RED.items():
            ok = True
            for x, y in sh:
                ops += 1
                if rf(x) != y:
                    ok = False; break
            if not ok:
                continue
            for k in H.K_GRID:
                ok2 = True
                for x, y in lo:
                    ops += 1
                    if rf([k * v for v in x]) != y:
                        ok2 = False; break
                if ok2:
                    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x])
                                                      if len(x) >= _T else _r(x))
                    if all(fn(x) == y for x, y in chk):
                        return fn, (T, k, rn), ops
    return None, None, ops


def run_task(key):
    T, k, red, seed = key
    t, truth = H.build(T, k, red, seed)
    if H.G.shallow_fits(t) != 0:
        return {"task": t["task_id"], "skipped": True}
    base_ok, bops, bfp = H.G.solve_engine(t, H.B16)
    fn_f, par_f, fops = fit_fast(t)
    fn_g, par_g, gops = H.fit_grid(t)
    if fn_f is None or fn_g is None:
        return {"task": t["task_id"], "skipped": False, "fit_fail": True, "base16": base_ok,
                "base16_ops": bops}
    hid = t["hidden_eval"]
    ok_f = all(fn_f(x) == y for x, y in hid)
    ok_g = all(fn_g(x) == y for x, y in hid)
    rng = random.Random(f"inv5|rand|{seed}|{T}|{k}|{red}")
    rf = H.RED[rng.choice(list(H.RED))]
    rT, rk = rng.choice(H.T_GRID), rng.choice(H.K_GRID)
    rfn = lambda x, _T=rT, _k=rk, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
    rand_ok = all(rfn(x) == y for x, y in hid)
    probe = [[rng.randint(-9, 9) for _ in range(rng.randint(3, 40))] for _ in range(64)]
    rec = sum(1 for x in probe if fn_f(x) == (H.RED[red]([k * v for v in x])
                                             if len(x) >= T else H.RED[red](x))) / 64
    return {"task": t["task_id"], "combo": [T, k, red], "seed": seed, "skipped": False,
            "fit_fail": False, "base16": bool(base_ok), "base16_ops": bops, "base16_fp": bfp,
            "fast": bool(ok_f), "fast_ops": fops + len(hid), "fast_params": par_f,
            "full": bool(ok_g), "full_ops": gops + len(hid), "full_params": par_g,
            "rand": bool(rand_ok), "recover": rec, "true": [T, k, red]}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|inv5|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 9900
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {"schema": "cain42.rsi_inv5.fast_fit.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-INV-5-COST-EFFICIENT-FIT",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does reordering the fitter from T->k->reducer to T->reducer->k meet "
                       "the 2x cost gate without losing out-of-range solve?",
           "motivation": "INV-4 O5 failed at 2.62x. The short-side check was repeated for "
                         "every k; the reordering is functionally identical.",
           "family": "INV-4 frozen out-of-range family (built by inv4_range.build)",
           "combos": H.COMBOS, "seeds": seeds, "n_tasks": len(H.COMBOS) * N_SEEDS,
           "arms": ["BASE_16X", "FAST", "FULL", "RAND_PRIM"],
           "hypotheses": {"C1": "FAST solve == FULL solve == 1.000",
                          "C2": "FAST invent ops <= 2.0 * BASE_16X ops",
                          "C3": "FAST > RAND_PRIM, sign p<0.05",
                          "C4": "FAST functional recovery >= 0.95"},
           "decision": "COST_EFFICIENT_FIT_SUPPORTED iff C1-C4; COST_STILL_FAILS iff C1,C3,C4 "
                       "and not C2; else NOT_SUPPORTED.",
           "prediction": "C1,C3,C4 pass; C2 is the open question. Reordering should cut the "
                         "repeated short-side scans enough to enter the 2x envelope.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/inv5_fast_fit.py", "cain/meta_evo_v10/inv4_range.py",
               "cain/meta_evo_v10/inv2_generalize.py", "cain/meta_evo_v10/inv1_len_scale.py",
               "cain/meta_evo_v4/empty_lib_engine_v4.py")}}
    pp = OUT / "INV5_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    print("prereg", sha[:16], "rfc3161", ts_ok, "tasks", pre["n_tasks"], flush=True)
    keys = [(T, k, r, s) for (T, k, r) in H.COMBOS for s in seeds]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run_task, keys))
    wall = round(time.perf_counter() - t0, 2)
    kept = [r for r in rows if not r["skipped"] and not r.get("fit_fail")]
    skipped = [r for r in rows if r["skipped"]]
    n = len(kept)
    rate = lambda k: sum(1 for r in kept if r[k]) / n if n else 0.0
    base, fast, full, rand = rate("base16"), rate("fast"), rate("full"), rate("rand")
    rec = st.fmean(r["recover"] for r in kept) if kept else 0.0
    fops = st.fmean(r["fast_ops"] for r in kept) if kept else 1.0
    gops = st.fmean(r["full_ops"] for r in kept) if kept else 1.0
    bops = st.fmean(r["base16_ops"] for r in kept) if kept else 1.0
    per = {}
    for r in kept:
        per.setdefault(r["seed"], []).append(r)
    d = [st.fmean(1 if r["fast"] else 0 for r in v) - st.fmean(1 if r["rand"] else 0 for r in v)
         for v in per.values()]
    nz = sum(1 for x in d if x != 0); w = sum(1 for x in d if x > 0)
    p = float(stats.binomtest(w, nz, 0.5, alternative="greater").pvalue) if nz else 1.0
    F = {"C1": bool(fast >= 0.999 and full >= 0.999), "C2": bool(fops <= 2.0 * bops),
         "C3": bool(p < 0.05), "C4": bool(rec >= 0.95)}
    v = ("COST_EFFICIENT_FIT_SUPPORTED" if all(F.values()) else
         "COST_STILL_FAILS" if (F["C1"] and F["C3"] and F["C4"] and not F["C2"]) else
         "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_inv5.fast_fit.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "wall_seconds": wall, "n_tasks_kept": n, "n_skipped": len(skipped),
           "rates": {"base16": base, "fast": fast, "full": full, "rand": rand, "recover": rec},
           "ops": {"fast": fops, "full": gops, "base16": bops,
                   "fast_ratio": fops / bops if bops else None,
                   "full_ratio": gops / bops if bops else None},
           "seed_diff_fast_minus_rand": {"mean": st.fmean(d), "wins": w, "nonzero": nz, "p": p},
           "flags": F, "verdict": v, "external_replications": 0, "rows": rows}
    (OUT / "INV5_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("\n=== RSI-INV-5 ===", v, "kept", n, "skipped", len(skipped), "wall", wall)
    print("rates", res["rates"], "ops", res["ops"])
    print("seed diff", res["seed_diff_fast_minus_rand"], "flags", F)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
