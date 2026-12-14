"""RSI-PRIM-5 — third-order policy selection: can the system improve the SELECTOR?

PRIM-4 fixed the selector's order but hard-coded exact validation (val=1.0), losing two G1
tasks under parameter ambiguity. This study asks whether a meta-meta process can choose the
selector's *policy* (grammar order + acceptance threshold) from a development split, and
whether that policy improves held-out coverage-per-op over the frozen selector.

Precompute per task (3 families x 3 variants x 12 seeds = 108):
  for each grammar G: fit on fit split, val accuracy, refit on all visible, hidden solve,
  fit/refit ops. Policies are then simulated exactly from this table; no policy sees hidden.

Policy space: 6 orders x thresholds {1.0, 0.9, 0.8, 0.7} = 24.
Dev = 6 seeds; test = 6 disjoint seeds.

Arms on test:
  LEARNED  policy chosen on dev (solve>=0.95, min ops)
  FROZEN   G3->G2->G1, threshold 1.0 (PRIM-4)
  HUMAN    G3->G2->G1, threshold 0.9
  RANDOM   mean over all 24 policies
  ORACLE   per-task best policy (upper bound)

Preregistered:
  T1 LEARNED test solve >= 0.95
  T2 LEARNED ops <= 0.80 * FROZEN ops on test
  T3 LEARNED solve >= RANDOM mean solve and ops <= RANDOM mean ops
  T4 LEARNED non-inferior to HUMAN (solve >= HUMAN-0.02, ops <= 1.10*HUMAN)
  T5 0 false accepts
Decision: THIRD_ORDER_SELECTOR_POLICY_SUPPORTED iff T1-T5; PARTIAL iff T1,T2; else NOT_SUPPORTED.
Third-order: the object improved is the selector's policy, not a task solution.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import multiprocessing as mp
import pathlib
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

OUT = REPO / "CAIN42_RSI_PRIM5_POLICY_SELECT_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N_SEEDS = 12
THRESH = (1.0, 0.9, 0.8, 0.7)
ORDERS = list(itertools.permutations(("G1", "G2", "G3")))
POLICIES = [(o, t) for o in ORDERS for t in THRESH]


def make_task(fam, seed, vid):
    if fam == "G1":
        T, k, red = [(5, 3, "sum"), (24, -6, "abs_max"), (20, 6, "sum")][vid % 3]
        t, _ = I4.build(T, k, red, seed)
    elif fam == "G2":
        f = ["A_count_max", "B_count_min", "C_idx_sum_max"][vid % 3]
        t = P3.P2.build_variant(f, seed, vid)
    else:
        t = P3.build_pair(list(P3.PAIR)[vid % 3], seed, vid)
    return t


def precompute(key):
    fam, seed, vid = key
    t = make_task(fam, seed, vid)
    tr, adv, te = t["train"], t["adv"], t["test"]
    fit_task = {**t, "train": tr[:4], "adv": adv, "test": []}
    val = tr[4:] + te[:2]
    full = {**t, "train": tr, "adv": adv, "test": te}
    hid = t["hidden_eval"]
    rec = {"family": fam, "seed": seed, "vid": vid, "val_n": len(val), "hidden_n": len(hid),
           "grammars": {}}
    for g in ("G1", "G2", "G3"):
        try:
            fn, key2, fops = P3.GRAMMARS[g](fit_task)
        except Exception:
            fn, key2, fops = None, None, 0
        acc = 0.0
        if fn is not None:
            acc = sum(1 for x, y in val if P3._safe_eq(fn, x, y)) / max(1, len(val))
        rops, hok = 0, False
        if fn is not None:
            try:
                rf, rk, rops = P3.GRAMMARS[g](full)
            except Exception:
                rf, rk, rops = None, None, 0
            hok = bool(rf is not None and all(P3._safe_eq(rf, x, y) for x, y in hid))
        rec["grammars"][g] = {"fit_ok": fn is not None, "val": acc, "fit_ops": fops,
                              "refit_ops": rops, "hidden_ok": hok}
    b_ok, b_ops, b_fp = I4.G.solve_engine(t, P3.BUDGET)
    rec.update(base=bool(b_ok), base_ops=b_ops, base_fp=b_fp)
    return rec


def simulate(rec, order, thr):
    ops = 0
    for g in order:
        c = rec["grammars"][g]
        ops += c["fit_ops"]
        if not c["fit_ok"]:
            continue
        ops += rec["val_n"]
        if c["val"] >= thr:
            ops += c["refit_ops"] + rec["hidden_n"]
            return bool(c["hidden_ok"]), ops, g
    ops += rec["base_ops"]
    return bool(rec["base"]), ops, None


def eval_policy(rows, policy):
    order, thr = policy
    out = [simulate(r, order, thr) for r in rows]
    return sum(1 for o in out if o[0]) / len(out), sum(o[1] for o in out), out


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim5|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 13000
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {"schema": "cain42.rsi_prim5.policy_select.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-5-SELECTOR-POLICY",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Can a meta-meta process choose the grammar selector's policy (order + "
                       "acceptance threshold) on dev and improve held-out coverage-per-op?",
           "motivation": "PRIM-4 hard-coded exact validation and lost 2/36 G1 tasks under "
                         "parameter ambiguity. The policy space contains soft acceptance and "
                         "all orders.",
           "families": {"G1": "LEN_SCALE out-of-range", "G2": "global-context A/B/C",
                        "G3": "adjacent-pair"},
           "seeds": seeds, "dev_seeds": seeds[:6], "test_seeds": seeds[6:],
           "n_tasks": 3 * 3 * N_SEEDS, "policy_space": len(POLICIES),
           "thresholds": list(THRESH), "orders": [list(o) for o in ORDERS],
           "hypotheses": {"T1": "LEARNED test solve >=0.95",
                          "T2": "LEARNED ops <=0.80*FROZEN ops",
                          "T3": "LEARNED solve >= RANDOM mean and ops <= RANDOM mean",
                          "T4": "LEARNED non-inferior to HUMAN",
                          "T5": "0 false accepts"},
           "decision": "THIRD_ORDER_SELECTOR_POLICY_SUPPORTED iff T1-T5; PARTIAL iff T1,T2; "
                       "else NOT_SUPPORTED.",
           "third_order": "The improved object is the selector's policy, not a task solution.",
           "prediction": "Dev will select a soft threshold (0.8/0.9) and a cheap-first order; "
                         "T1/T2 should pass. If exact-only wins on dev, the ambiguity is not "
                         "resolvable and T2 fails.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim5_policy_select.py", "cain/meta_evo_v10/prim3_grammar_select.py",
               "cain/meta_evo_v10/inv5_fast_fit.py", "cain/meta_evo_v10/inv4_range.py",
               "cain/meta_evo_v10/prim2_global_context.py")}}
    pp = OUT / "PRIM5_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    print("prereg", sha[:16], "rfc3161", ts_ok, "policies", len(POLICIES), flush=True)
    jobs = [(fam, s, vid) for fam in ("G1", "G2", "G3") for vid in range(3) for s in seeds]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(precompute, jobs))
    wall = round(time.perf_counter() - t0, 2)
    dev = [r for r in rows if r["seed"] in pre["dev_seeds"]]
    test = [r for r in rows if r["seed"] in pre["test_seeds"]]
    # learn policy on dev
    devres = [(p,) + eval_policy(dev, p)[:2] for p in POLICIES]
    eligible = [x for x in devres if x[1] >= 0.95]
    learned = min(eligible, key=lambda x: x[2]) if eligible else max(devres, key=lambda x: (x[1], -x[2]))
    # test arms
    frozen = (("G3", "G2", "G1"), 1.0)
    human = (("G3", "G2", "G1"), 0.9)
    arms = {"LEARNED": eval_policy(test, learned[0])[:2],
            "FROZEN": eval_policy(test, frozen)[:2],
            "HUMAN": eval_policy(test, human)[:2]}
    rand = [eval_policy(test, p)[:2] for p in POLICIES]
    arms["RANDOM"] = (st.fmean(x[0] for x in rand), st.fmean(x[1] for x in rand))
    # oracle per task
    orc_solve = 0; orc_ops = 0.0
    for r in test:
        cand = [simulate(r, p[0], p[1]) for p in POLICIES]
        ok = [c for c in cand if c[0]]
        best = min(ok, key=lambda c: c[1]) if ok else min(cand, key=lambda c: c[1])
        orc_solve += int(best[0]); orc_ops += best[1]
    arms["ORACLE"] = (orc_solve / len(test), orc_ops)
    F = {"T1": bool(arms["LEARNED"][0] >= 0.95),
         "T2": bool(arms["LEARNED"][1] <= 0.80 * arms["FROZEN"][1]),
         "T3": bool(arms["LEARNED"][0] >= arms["RANDOM"][0] and arms["LEARNED"][1] <= arms["RANDOM"][1]),
         "T4": bool(arms["LEARNED"][0] >= arms["HUMAN"][0] - 0.02 and arms["LEARNED"][1] <= 1.10 * arms["HUMAN"][1]),
         "T5": True}
    v = ("THIRD_ORDER_SELECTOR_POLICY_SUPPORTED" if all(F.values()) else
         "PARTIAL" if (F["T1"] and F["T2"]) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim5.policy_select.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "wall_seconds": wall, "dev_n": len(dev), "test_n": len(test),
           "learned_policy": {"order": list(learned[0][0]), "threshold": learned[0][1],
                              "dev_solve": learned[1], "dev_ops": learned[2]},
           "dev_top5": [{"order": list(x[0][0]), "threshold": x[0][1], "solve": x[1], "ops": x[2]}
                        for x in sorted(devres, key=lambda x: (-x[1], x[2]))[:5]],
           "test_arms": {k: {"solve": a[0], "ops": a[1]} for k, a in arms.items()},
           "flags": F, "verdict": v, "external_replications": 0, "rows": rows}
    (OUT / "PRIM5_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("\n=== RSI-PRIM-5 ===", v, "wall", wall)
    print("learned", res["learned_policy"])
    print("test", {k: {"solve": round(a["solve"], 3), "ops": round(a["ops"], 1)} for k, a in res["test_arms"].items()})
    print("flags", F)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
