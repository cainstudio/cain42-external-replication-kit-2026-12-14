"""RSI-PRIM-8 — learned search order for the primitive fitter (amortized efficiency).

PRIM-7 showed the remaining pooled cost is the expensive G1 (LEN_SCALE) fit. This study asks
whether the fitter can learn a better ORDER over (T, k, reducer) from experience, cutting ops
without changing correctness, and whether that order transfers to a different T/k family.

Fit procedure: iterate T in Tord, reducer in Redord, k in Kord, with early breaks; the first
exact visible fit is returned and scored on hidden_eval.

Arms on the same-family test:
  DEFAULT  T ascending 4..26, default K and reducer order
  LEARNED  order by dev fitted-parameter frequency (ties by default order)
  ORACLE   true (T,k,reducer) first (upper bound)
  RANDOM   shuffled orders, mean of 10

Preregistered:
  E1 SOLVE    DEFAULT, LEARNED, ORACLE solve >= 0.99 on the same-family test
  E2 SAVING   LEARNED ops <= 0.75 * DEFAULT ops on the same-family test
  E3 TRANSFER (diagnostic) LEARNED/DEFAULT ops ratio on a different T/k family
Decision: AMORTIZED_ORDER_SUPPORTED iff E1,E2; AMORTIZED_ORDER_TRANSFERS iff E1,E2 and E3 ratio <=0.90.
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
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM8_LEARNED_ORDER_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
RED = I4.RED
T_GRID = tuple(range(4, 27))
K_GRID = (-7, -6, -5, -4, -3, -2, 2, 3, 4, 5, 6, 7)
SAME = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
TRANS = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("sum", "abs_max")]
DEV_SEEDS = (16001, 16002, 16003)
N_TEST = 12


def fit_order(t, Tord, Kord, Redord):
    chk = t["train"] + t["adv"] + t["test"]
    ops = 0
    for T in Tord:
        sh = [(x, y) for x, y in chk if len(x) < T]
        lo = [(x, y) for x, y in chk if len(x) >= T]
        if not sh or not lo:
            continue
        for rn in Redord:
            rf = RED[rn]
            ok = True
            for x, y in sh:
                ops += 1
                if rf(x) != y:
                    ok = False; break
            if not ok:
                continue
            for k in Kord:
                ok2 = True
                for x, y in lo:
                    ops += 1
                    if rf([k * v for v in x]) != y:
                        ok2 = False; break
                if ok2:
                    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x])
                                                      if len(x) >= _T else _r(x))
                    if all(fn(x) == y for x, y in chk):
                        return (T, k, rn), ops
    return None, ops


def score(t, params, ops):
    if params is None:
        return False, ops
    T, k, rn = params
    rf = RED[rn]
    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
    hid = t["hidden_eval"]
    return bool(all(fn(x) == y for x, y in hid)), ops + len(hid)


def eval_family(combos, seeds, Tord, Kord, Redord, tag):
    sol = ops = 0.0; n = 0
    for (T, k, r) in combos:
        for s in seeds:
            t, _ = I4.build(T, k, r, s)
            p, o = fit_order(t, Tord, Kord, Redord)
            ok, oo = score(t, p, o)
            sol += 1 if ok else 0; ops += oo; n += 1
    return sol / n, ops


def learn_order(combos, seeds):
    seen = {}
    for (T, k, r) in combos:
        for s in seeds:
            t, _ = I4.build(T, k, r, s)
            p, _o = fit_order(t, T_GRID, K_GRID, list(RED))
            if p:
                seen[p] = seen.get(p, 0) + 1
    tc, kc, rc = {}, {}, {}
    for (T, k, r), c in seen.items():
        tc[T] = tc.get(T, 0) + c; kc[k] = kc.get(k, 0) + c; rc[r] = rc.get(r, 0) + c
    Tord = sorted(T_GRID, key=lambda v: (-tc.get(v, 0), T_GRID.index(v)))
    Kord = sorted(K_GRID, key=lambda v: (-kc.get(v, 0), K_GRID.index(v)))
    Redord = sorted(RED, key=lambda v: (-rc.get(v, 0), list(RED).index(v)))
    return Tord, Kord, Redord, seen


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_TEST:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim8|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 17000
        if s not in seeds:
            seeds.append(s)
        i += 1
    Tord, Kord, Redord, seen = learn_order(SAME, DEV_SEEDS)
    pre = {"schema": "cain42.rsi_prim8.learned_order.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-8-LEARNED-ORDER",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Can the fitter learn a search order over (T,k,reducer) from dev tasks "
                       "that cuts same-family ops without loss, and does it transfer?",
           "same_family": SAME, "transfer_family": TRANS,
           "dev_seeds": list(DEV_SEEDS), "test_seeds": seeds,
           "learned_order": {"T": list(Tord), "k": list(Kord), "reducer": list(Redord)},
           "dev_fit_counts": {f"{k}": v for k, v in seen.items()},
           "hypotheses": {"E1": "DEFAULT, LEARNED, ORACLE solve >=0.99 same-family",
                          "E2": "LEARNED ops <=0.75*DEFAULT same-family",
                          "E3": "transfer LEARNED/DEFAULT ops ratio (diagnostic)"},
           "decision": "AMORTIZED_ORDER_SUPPORTED iff E1,E2; TRANSFERS iff E1,E2 and E3<=0.90.",
           "prediction": "E1/E2 pass: T=14/18 are late in the default ascending grid. E3 fails: "
                         "the order encodes this family's T/k, so a different T/k family does not "
                         "benefit.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim8_learned_order.py", "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM8_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    print("prereg", sha[:16], "rfc3161", ts_ok, "learned", Tord[:4], Kord[:4], Redord[:3], flush=True)

    arms = {}
    arms["DEFAULT"] = eval_family(SAME, seeds, T_GRID, K_GRID, list(RED), "def")
    arms["LEARNED"] = eval_family(SAME, seeds, Tord, Kord, Redord, "lrn")
    orc_s = orc_o = 0.0; n = 0
    for (T, k, r) in SAME:
        for s in seeds:
            t, _ = I4.build(T, k, r, s)
            To = [T] + [v for v in T_GRID if v != T]
            Ko = [k] + [v for v in K_GRID if v != k]
            Ro = [r] + [v for v in RED if v != r]
            p, o = fit_order(t, To, Ko, Ro)
            ok, oo = score(t, p, o)
            orc_s += 1 if ok else 0; orc_o += oo; n += 1
    arms["ORACLE"] = (orc_s / n, orc_o)
    rs = ro = 0.0; R = 10
    for j in range(R):
        rng = random.Random(f"prim8|rand|{j}")
        To, Ko, Ro = list(T_GRID), list(K_GRID), list(RED)
        rng.shuffle(To); rng.shuffle(Ko); rng.shuffle(Ro)
        s, o = eval_family(SAME, seeds, To, Ko, Ro, f"r{j}")
        rs += s; ro += o
    arms["RANDOM"] = (rs / R, ro / R)
    trans = eval_family(TRANS, seeds, Tord, Kord, Redord, "lrnT")
    tdef = eval_family(TRANS, seeds, T_GRID, K_GRID, list(RED), "defT")
    ratio = trans[1] / tdef[1] if tdef[1] else None
    E1 = bool(arms["DEFAULT"][0] >= 0.99 and arms["LEARNED"][0] >= 0.99 and arms["ORACLE"][0] >= 0.99)
    E2 = bool(arms["LEARNED"][1] <= 0.75 * arms["DEFAULT"][1])
    E3 = bool(ratio is not None and ratio <= 0.90)
    F = {"E1": E1, "E2": E2, "E3": E3}
    v = ("AMORTIZED_ORDER_TRANSFERS" if (E1 and E2 and E3) else
         "AMORTIZED_ORDER_SUPPORTED" if (E1 and E2) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim8.learned_order.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "learned_order": pre["learned_order"],
           "same_family": {k: {"solve": a[0], "ops": a[1]} for k, a in arms.items()},
           "transfer": {"LEARNED": {"solve": trans[0], "ops": trans[1]},
                        "DEFAULT": {"solve": tdef[0], "ops": tdef[1]},
                        "ops_ratio": ratio},
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM8_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("same", {k: (round(a[0], 3), round(a[1], 1)) for k, a in arms.items()})
    print("transfer", res["transfer"])
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
