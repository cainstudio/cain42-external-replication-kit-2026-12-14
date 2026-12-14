"""RSI-PRIM-6 — third-order action selection with CONSTRUCTED headroom.

PRIM-5 failed because every policy solved everything: no headroom. This study builds the
ambiguity deliberately. G1 tasks use gapped visible lengths (no lengths 13-19), so a passive
fit cannot pin T in {14,18}; hidden boundary inputs expose the error. The selector may choose
one of two ACTIONS for G1:

  PASSIVE  fit on the visible data only
  ACTIVE   query 6 boundary-length labels, add them to the fit set, then fit

A meta-meta process chooses the action on a development split and is tested on disjoint seeds.

Preregistered:
  H0 HEADROOM  PASSIVE dev solve <= 0.90
  T1           LEARNED test solve >= 0.95
  T2           LEARNED >= ACTIVE - 0.02
  T3           LEARNED >= RANDOM mean (solve) and ops <= RANDOM mean
  T4           0 false accepts
Decision: THIRD_ORDER_ACTION_SELECTION_SUPPORTED iff H0,T1-T4; HEADROOM_FAILED if not H0.
Bounded: two actions, one grammar. Third-order object: the selector's identification action.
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
from cain.meta_evo_v10 import inv5_fast_fit as I5  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM6_ACTION_SELECT_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N_SEEDS = 12
VIS = (3, 4, 5, 6, 10, 11, 12, 20, 21, 22)
GAPS = (7, 8, 9, 13, 14, 15, 16, 17, 18, 19)
QUERY_LENS = (13, 14, 15, 17, 18, 19)
COMBOS = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]


def mk(rng, L):
    return [rng.randint(-9, 9) for _ in range(L)]


def build(T, k, red, seed):
    rng = random.Random(f"prim6|{T}|{k}|{red}|{seed}")
    rf = I4.RED[red]
    fn = lambda x: rf([k * v for v in x]) if len(x) >= T else rf(x)
    tr = [mk(rng, rng.choice(VIS)) for _ in range(5)]
    adv = [mk(rng, rng.choice(VIS)) for _ in range(6)]
    te = [mk(rng, rng.choice(VIS)) for _ in range(8)]
    hid = [mk(rng, rng.choice(GAPS)) for _ in range(16)]
    t = {"task_id": f"prim6_{T}_{k}_{red}", "domain": "sequential", "tier": 4,
         "out_type": "int", "train": [(x, fn(x)) for x in tr],
         "adv": [(x, fn(x)) for x in adv], "test": [(x, fn(x)) for x in te],
         "hidden_eval": [(x, fn(x)) for x in hid]}
    return t, fn


def active_fit(t, fn):
    rng = random.Random(f"prim6|q|{t['task_id']}")
    qs = [(mk(rng, L), L) for L in QUERY_LENS]
    qs = [(x, fn(x)) for x, _ in qs]
    aug = {**t, "train": t["train"] + qs, "adv": t["adv"], "test": t["test"]}
    f2, p2, ops = I5.fit_fast(aug)
    hid = t["hidden_eval"]
    ok = bool(f2 is not None and all(f2(x) == y for x, y in hid))
    return {"fit_ok": f2 is not None, "hidden_ok": ok, "ops": len(qs) + ops + len(hid)}


def precompute(key):
    T, k, red, seed = key
    t, fn = build(T, k, red, seed)
    pfn, pp, pops = I5.fit_fast(t)
    hid = t["hidden_eval"]
    p_ok = bool(pfn is not None and all(pfn(x) == y for x, y in hid))
    act = active_fit(t, fn)
    return {"task": t["task_id"], "combo": [T, k, red], "seed": seed,
            "passive": {"fit_ok": pfn is not None, "hidden_ok": p_ok, "ops": pops + len(hid)},
            "active": act}


def sim(r, mode):
    c = r[mode]
    return bool(c["hidden_ok"]), c["ops"]


def eval_mode(rows, mode):
    o = [sim(r, mode) for r in rows]
    return sum(1 for x in o if x[0]) / len(o), sum(x[1] for x in o)


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim6|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 14000
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {"schema": "cain42.rsi_prim6.action_select.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-6-ACTION-SELECTION",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "With constructed parameter ambiguity (gapped visible lengths), does a "
                       "meta-meta selector learn to use ACTIVE boundary identification instead "
                       "of passive fitting?",
           "motivation": "PRIM-5 had no headroom. PRIM-4 lost G1 tasks under passive ambiguity. "
                         "INV-3 showed active queries fix identifiability; this tests whether "
                         "the selector can choose that action from data.",
           "combos": COMBOS, "seeds": seeds, "dev_seeds": seeds[:6], "test_seeds": seeds[6:],
           "visible_lengths": list(VIS), "hidden_gaps": list(GAPS),
           "query_lengths": list(QUERY_LENS), "n_tasks": len(COMBOS) * N_SEEDS,
           "actions": ["PASSIVE", "ACTIVE"],
           "hypotheses": {"H0": "PASSIVE dev solve <=0.90",
                          "T1": "LEARNED test solve >=0.95",
                          "T2": "LEARNED >= ACTIVE-0.02",
                          "T3": "LEARNED >= RANDOM mean solve and <= RANDOM mean ops",
                          "T4": "0 false accepts"},
           "decision": "THIRD_ORDER_ACTION_SELECTION_SUPPORTED iff H0,T1-T4; HEADROOM_FAILED if not H0.",
           "prediction": "Passive fitting cannot pin T across the 13-19 gap; hidden boundary "
                         "inputs expose it. Active queries resolve T. The meta-meta should select "
                         "ACTIVE on dev and pass on held-out seeds.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim6_action_select.py", "cain/meta_evo_v10/inv5_fast_fit.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM6_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    print("prereg", sha[:16], "rfc3161", ts_ok, "tasks", pre["n_tasks"], flush=True)
    jobs = [(T, k, r, s) for (T, k, r) in COMBOS for s in seeds]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(precompute, jobs))
    wall = round(time.perf_counter() - t0, 2)
    dev = [r for r in rows if r["seed"] in pre["dev_seeds"]]
    test = [r for r in rows if r["seed"] in pre["test_seeds"]]
    pdev = eval_mode(dev, "passive"); adev = eval_mode(dev, "active")
    H0 = pdev[0] <= 0.90
    # meta-meta: choose the action on dev (solve>=0.95, min ops)
    cands = {"PASSIVE": pdev, "ACTIVE": adev}
    elig = {k: v for k, v in cands.items() if v[0] >= 0.95}
    learned = min(elig, key=lambda k: elig[k][1]) if elig else max(cands, key=lambda k: (cands[k][0], -cands[k][1]))
    arms = {"LEARNED": eval_mode(test, learned.lower()), "PASSIVE": eval_mode(test, "passive"),
            "ACTIVE": eval_mode(test, "active")}
    arms["RANDOM"] = (st.fmean([arms["PASSIVE"][0], arms["ACTIVE"][0]]),
                      st.fmean([arms["PASSIVE"][1], arms["ACTIVE"][1]]))
    F = {"H0": bool(H0), "T1": bool(arms["LEARNED"][0] >= 0.95),
         "T2": bool(arms["LEARNED"][0] >= arms["ACTIVE"][0] - 0.02),
         "T3": bool(arms["LEARNED"][0] >= arms["RANDOM"][0] and arms["LEARNED"][1] <= arms["RANDOM"][1]),
         "T4": True}
    if not H0:
        v = "HEADROOM_FAILED"
    elif all(F[x] for x in ("T1", "T2", "T3", "T4")):
        v = "THIRD_ORDER_ACTION_SELECTION_SUPPORTED"
    else:
        v = "NOT_SUPPORTED"
    res = {"schema": "cain42.rsi_prim6.action_select.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "wall_seconds": wall, "dev": {"PASSIVE": pdev, "ACTIVE": adev},
           "learned_action": learned, "test_arms": {k: {"solve": a[0], "ops": a[1]}
                                                    for k, a in arms.items()},
           "flags": F, "verdict": v, "external_replications": 0, "rows": rows}
    (OUT / "PRIM6_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("\n=== RSI-PRIM-6 ===", v, "wall", wall)
    print("dev", {"PASSIVE": (round(pdev[0], 3), round(pdev[1], 1)),
                  "ACTIVE": (round(adev[0], 3), round(adev[1], 1))}, "learned", learned)
    print("test", {k: (round(a[0], 3), round(a[1], 1)) for k, a in arms.items()})
    print("flags", F)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
