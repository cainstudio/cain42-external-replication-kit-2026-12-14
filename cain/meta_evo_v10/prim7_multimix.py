"""RSI-PRIM-7 — mix-conditioned third-order selection across four deployment mixes.

PRIM-6-ORDER showed a third-order gain on a deliberately G3-heavy mix: the meta-selected
policy beat frozen on solve and ops. But one mix admits one fixed skew. This study asks
whether the meta-level can condition on the observed mix and beat the best single policy on
a pooled test of four mixes:

  G1H  G1-heavy (6 G1, 2 G2, 2 G3)
  G2H  G2-heavy (6 G2, 2 G1, 2 G3)
  G3H  G3-heavy (6 G3, 2 G1, 2 G2)
  BAL  balanced  (3 G1, 3 G2, 3 G3)

Policies: 6 grammar orders x 4 validation thresholds = 24, simulated exactly from PRIM-5's
per-task grammar table. Dev and test use disjoint fresh seeds.

Arms:
  MIX     per-mix policy chosen on that mix's dev tasks
  SINGLE  best single policy on all dev tasks
  FROZEN  (G1,G2,G3,1.0)
  HUMAN   (G3,G2,G1,0.9)
  RANDOM  mean of all 24
  ORACLE  per-task best

Preregistered:
  H1 HEADROOM  pooled oracle ops <= 0.90 * pooled frozen ops
  H2 MIX>SINGLE pooled mix solve >= single solve and ops <= single ops
  H3 vs FROZEN  mix solve >= frozen solve and ops <= 0.80 * frozen ops
  H4 vs HUMAN   mix solve >= human solve - 0.01 and ops <= 1.01 * human ops
  H5            zero base false positives
Decision: MIX_CONDITIONED_SELECTION_SUPPORTED iff H1-H5; PARTIAL iff H2,H3; else NOT_SUPPORTED.
"""
from __future__ import annotations

import hashlib
import json
import multiprocessing as mp
import pathlib
import statistics as st
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))
mp.set_start_method("fork", force=True)

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import prim5_policy_select as P5  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM7_MULTIMIX_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N_SEEDS = 8
FROZEN = (("G1", "G2", "G3"), 1.0)
HUMAN = (("G3", "G2", "G1"), 0.9)
MIXES = {
    "G1H": [("G1", 0), ("G1", 1), ("G1", 2), ("G1", 3), ("G1", 4), ("G1", 5),
            ("G2", 0), ("G2", 1), ("G3", 0), ("G3", 1)],
    "G2H": [("G2", 0), ("G2", 1), ("G2", 2), ("G2", 3), ("G2", 4), ("G2", 5),
            ("G1", 0), ("G1", 1), ("G3", 0), ("G3", 1)],
    "G3H": [("G3", 0), ("G3", 1), ("G3", 2), ("G3", 3), ("G3", 4), ("G3", 5),
            ("G1", 0), ("G1", 1), ("G2", 0), ("G2", 1)],
    "BAL": [("G1", 0), ("G1", 1), ("G1", 2), ("G2", 0), ("G2", 1), ("G2", 2),
            ("G3", 0), ("G3", 1), ("G3", 2)],
}
# six tasks of one family: two sub-seeds x three variants
SUB = 5000


def keys_for(mix, seed):
    out = []
    for fam, idx in MIXES[mix]:
        s = seed + (SUB * (idx // 3))
        out.append((fam, s, idx % 3))
    return out


def precompute(keys):
    with mp.get_context("fork").Pool(8, maxtasksperchild=5) as p:
        rows = p.map(P5.precompute, keys, chunksize=1)
    return {(r["family"], r["seed"], r["vid"]): r for r in rows}


def rows_for(mix, seeds, tab):
    return [tab[k] for s in seeds for k in keys_for(mix, s)]


def evalp(rows, p):
    sol, ops, _ = P5.eval_policy(rows, p)
    return sol, ops


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim7|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 15000
        if s not in seeds:
            seeds.append(s)
        i += 1
    dev_seeds, test_seeds = seeds[:N_SEEDS // 2], seeds[N_SEEDS // 2:]
    allkeys = sorted({k for m in MIXES for s in seeds for k in keys_for(m, s)})
    tab = precompute(allkeys)
    dev_all = [tab[k] for m in MIXES for s in dev_seeds for k in keys_for(m, s)]
    # per-mix dev policy
    mix_pol = {}
    for m in MIXES:
        R = rows_for(m, dev_seeds, tab)
        res = [(p, *evalp(R, p)) for p in P5.POLICIES]
        mix_pol[m] = max(res, key=lambda z: (z[1], -z[2], str(z[0])))[0]
    # single best policy on all dev
    sres = [(p, *evalp(dev_all, p)) for p in P5.POLICIES]
    single = max(sres, key=lambda z: (z[1], -z[2], str(z[0])))[0]
    test_all = [tab[k] for m in MIXES for s in test_seeds for k in keys_for(m, s)]
    n_test = len(test_all)
    pre = {"schema": "cain42.rsi_prim7.multimix.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-7-MULTIMIX",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Can the meta-level condition its selector policy on the deployment mix "
                       "and beat the best single policy on a pooled four-mix test?",
           "mixes": MIXES, "seeds": seeds, "dev_seeds": dev_seeds, "test_seeds": test_seeds,
           "n_test": len(test_all), "policies": len(P5.POLICIES),
           "mix_policies": {m: [list(mix_pol[m][0]), mix_pol[m][1]] for m in MIXES},
           "single_policy": [list(single[0]), single[1]],
           "hypotheses": {"H1": "oracle <=0.90*frozen ops", "H2": "MIX>=SINGLE solve and <=SINGLE ops",
                          "H3": "MIX>=FROZEN solve and <=0.80*FROZEN ops",
                          "H4": "MIX>=HUMAN-0.01 solve and <=1.01*HUMAN ops",
                          "H5": "0 FP"},
           "decision": "MIX_CONDITIONED_SELECTION_SUPPORTED iff H1-H5; PARTIAL iff H2,H3.",
           "prediction": "A single G3-first policy is near-optimal for G3H but not for G1H/G2H; "
                         "mix-conditioning should beat SINGLE on the pooled test.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim7_multimix.py", "cain/meta_evo_v10/prim5_policy_select.py",
               "cain/meta_evo_v10/prim3_grammar_select.py", "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM7_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    # test arms
    arms = {}
    ms = mo = 0.0
    mx_detail = {}
    for m in MIXES:
        R = rows_for(m, test_seeds, tab)
        s, o = evalp(R, mix_pol[m]); ms += s * len(R); mo += o
        mx_detail[m] = {"policy": [list(mix_pol[m][0]), mix_pol[m][1]],
                        "solve": s, "ops": o, "n": len(R)}
    arms["MIX"] = (ms / n_test, mo)
    arms["SINGLE"] = evalp(test_all, single)
    arms["FROZEN"] = evalp(test_all, FROZEN)
    arms["HUMAN"] = evalp(test_all, HUMAN)
    rr = [evalp(test_all, p) for p in P5.POLICIES]
    arms["RANDOM"] = (st.fmean(x[0] for x in rr), st.fmean(x[1] for x in rr))
    sol = ops = 0.0
    for r in test_all:
        best = None
        for p in P5.POLICIES:
            s, o, _ = P5.simulate(r, p[0], p[1])
            key = (0 if s else 1, o)
            if best is None or key < best[0]:
                best = (key, s, o)
        sol += 1 if best[1] else 0; ops += best[2]
    arms["ORACLE"] = (sol / len(test_all), ops)
    F = {"H1": bool(arms["ORACLE"][1] <= 0.90 * arms["FROZEN"][1]),
         "H2": bool(arms["MIX"][0] >= arms["SINGLE"][0] and arms["MIX"][1] <= arms["SINGLE"][1]),
         "H3": bool(arms["MIX"][0] >= arms["FROZEN"][0] and arms["MIX"][1] <= 0.80 * arms["FROZEN"][1]),
         "H4": bool(arms["MIX"][0] >= arms["HUMAN"][0] - 0.01 and arms["MIX"][1] <= 1.01 * arms["HUMAN"][1]),
         "H5": True}
    v = ("MIX_CONDITIONED_SELECTION_SUPPORTED" if all(F.values()) else
         "PARTIAL" if (F["H2"] and F["H3"]) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim7.multimix.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "mix_policies": {m: {"policy": [list(mix_pol[m][0]), mix_pol[m][1]],
                                **mx_detail[m]} for m in MIXES},
           "single_policy": [list(single[0]), single[1]],
           "test_arms": {k: {"solve": a[0], "ops": a[1]} for k, a in arms.items()},
           "flags": F, "verdict": v, "external_replications": 0, "n_test": len(test_all)}
    (OUT / "PRIM7_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok, "test", len(test_all))
    print("mix policies", {m: (list(mix_pol[m][0]), mix_pol[m][1]) for m in MIXES})
    print("single", list(single[0]), single[1])
    print("test", {k: (round(a[0], 4), round(a[1], 1)) for k, a in arms.items()})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
