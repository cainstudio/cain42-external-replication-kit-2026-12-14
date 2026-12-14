"""RSI-PRIM-19 (Attempt 2) — cheaper verification: learn which examples to check first.

PRIM-18 put the search order within 1.3-1.6x of the oracle: with recency ranking the fitter costs
~73 ops/task against a 47-op floor (the cost of a perfect candidate). The residual is spent
checking *wrong* candidates against visible examples until one disagrees. Nothing about
correctness depends on example order — final acceptance is an `all()` over every example — so the
only lever is the position of the first falsifying example.

Attempt 1 was INVALID for this claim: it held the search order at the default, where search costs
441 of 488 ops, so example ordering was bounded to ~5% of total cost by construction (see
ATTEMPT1_INVALID/NOTE.md). Attempt 2 holds search at the recency policy (the current best), which
is the regime where verification is 47/73 of the cost.

Arms (identical search order throughout, so only verification changes):
  FIXED      current example order
  ADAPTIVE   online per-example failure counts; check the most historically-informative first
  RANDOM     fresh random permutation per task (noise control)

Preregistered:
  V1 GAIN     ADAPTIVE <=0.80*FIXED ops on held-out SAME
  V2 CONTROL  RANDOM within [0.95,1.05]*FIXED
  V3 SOLVE    ADAPTIVE solve >= FIXED solve
  V4 TRANSFER (diagnostic) ADAPTIVE <=0.95*FIXED on TRANS
Decision: VERIFICATION_ORDERING_SUPPORTED iff V1-V3; PARTIAL iff V1.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402
from cain.meta_evo_v10 import prim10_online_order as P10  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM19_VERIFY_COST_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
RED = P8.RED
T_GRID = P8.T_GRID
K_GRID = P8.K_GRID
SAME = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
TRANS = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("sum", "abs_max")]
DEV = (28001, 28002, 28003)
TEST = (28101, 28102, 28103)
DECAY = 0.25


def fit_ordered(t, Tord, Kord, Redord, order=None, fail_counts=None):
    """fit_order with an explicit example order; returns which examples falsified candidates."""
    chk = t["train"] + t["adv"] + t["test"]
    idx = list(range(len(chk))) if order is None else list(order)
    seq = [chk[i] for i in idx]
    ops = 0
    fails = []
    for T in Tord:
        sh = [(i, x, y) for i, (x, y) in enumerate(seq) if len(x) < T]
        lo = [(i, x, y) for i, (x, y) in enumerate(seq) if len(x) >= T]
        if not sh or not lo:
            continue
        for rn in Redord:
            rf = RED[rn]
            ok = True
            for i, x, y in sh:
                ops += 1
                if rf(x) != y:
                    if fail_counts is not None:
                        fail_counts[idx[i]] += 1
                    fails.append(idx[i])
                    ok = False
                    break
            if not ok:
                continue
            for k in Kord:
                ok2 = True
                for i, x, y in lo:
                    ops += 1
                    if rf([k * v for v in x]) != y:
                        if fail_counts is not None:
                            fail_counts[idx[i]] += 1
                        fails.append(idx[i])
                        ok2 = False
                        break
                if ok2:
                    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x])
                                                      if len(x) >= _T else _r(x))
                    if all(fn(x) == y for x, y in chk):
                        return (T, k, rn), ops, fails
    return None, ops, fails


def score(t, params, ops):
    if params is None:
        return False, ops
    T, k, rn = params
    rf = RED[rn]
    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
    hid = t["hidden_eval"]
    return bool(all(fn(x) == y for x, y in hid)), ops + len(hid)


def run(combos, seeds, arm, bb):
    tw, kw, rw = {}, {}, {}
    sorder = (list(T_GRID), list(K_GRID), list(RED))
    counts = None
    rows = []
    for ci, (T, k, r) in enumerate(combos):
        for si, s in enumerate(seeds):
            t, _ = I4.build(T, k, r, s)
            nvis = len(t["train"] + t["adv"] + t["test"])
            exorder = None
            if arm in ("ADAPTIVE", "ADAPTIVE_T"):
                if counts is None:
                    counts = [0] * nvis
                exorder = sorted(range(nvis), key=lambda i: (-counts[i], i))
            elif arm == "RANDOM":
                sd = int.from_bytes(hashlib.sha256(
                    bb + b"|p19b|" + str(ci).encode() + b"|" + str(si).encode()).digest()[:8], "big")
                exorder = list(range(nvis))
                random.Random(sd).shuffle(exorder)
            search_used = [list(sorder[0][:4]), list(sorder[1][:4]), list(sorder[2][:3])]
            counts_before = list(counts) if counts is not None else None
            p, ops, fails = fit_ordered(t, sorder[0], sorder[1], sorder[2], exorder, counts)
            ok, oo = score(t, p, ops)
            rows.append({"combo": [T, k, r], "seed": s, "fit": list(p) if p else None,
                         "solve": bool(ok), "ops": oo, "floor": nvis + len(t["hidden_eval"]),
                         "arm": arm, "search_used": search_used,
                         "ex_used": (exorder if exorder is not None else list(range(nvis))),
                         "failed_at": fails, "counts_before": counts_before})
            if p is None:
                continue
            if DECAY < 1.0:
                for d in (tw, kw, rw):
                    for key in list(d):
                        d[key] *= DECAY
            tw[p[0]] = tw.get(p[0], 0) + 1
            kw[p[1]] = kw.get(p[1], 0) + 1
            rw[p[2]] = rw.get(p[2], 0) + 1
            sorder = P10.order_from_weights(tw, kw, rw)
    return rows


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def metrics(rows):
    return {"ops": mean([r["ops"] for r in rows]),
            "floor": mean([r["floor"] for r in rows]),
            "solve": sum(1 for r in rows if r["solve"]) / len(rows),
            "visible_only": sum(1 for r in rows if r["fit"] and not r["solve"]),
            "overhead": mean([r["ops"] - r["floor"] for r in rows])}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    arms = ("FIXED", "ADAPTIVE", "RANDOM")
    dev = {a: metrics(run(SAME, DEV, a, bb)) for a in arms}
    pre = {"schema": "cain42.rsi_prim19.verify_cost.preregistration.v2",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-19-VERIFICATION-ORDER", "attempt": 2,
           "supersedes_invalid_attempt": {
               "sha256": hashlib.sha256(
                   (OUT / "ATTEMPT1_INVALID" / "PRIM19_PREREGISTRATION.json").read_bytes()
               ).hexdigest(),
               "defect": "attempt 1 held search at the default order (search = 441 of 488 ops), "
                         "so example ordering was bounded to ~5% of cost by construction"},
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "With search held at the current-best recency policy, can learning which "
                       "visible examples to check first reduce verification cost?",
           "mechanism": "ops = examples checked before a mismatch breaks the loop; correct "
                        "candidate costs the full visible list, wrong candidate costs the "
                        "position of its first falsifying example",
           "search_policy": f"recency ranking, decay {DECAY}",
           "families": {"SAME": SAME, "TRANS": TRANS},
           "dev_seeds": list(DEV), "test_seeds": list(TEST), "arms": list(arms),
           "dev_metrics": dev,
           "hypotheses": {"V1": "ADAPTIVE<=0.80*FIXED ops on held-out SAME",
                          "V2": "RANDOM within [0.95,1.05]*FIXED on held-out SAME",
                          "V3": "ADAPTIVE solve >= FIXED solve",
                          "V4": "diagnostic: ADAPTIVE<=0.95*FIXED on TRANS"},
           "decision": "VERIFICATION_ORDERING_SUPPORTED iff V1,V2,V3; PARTIAL iff V1.",
           "prediction": "the residual is only ~26 ops over the floor, so the achievable gain is "
                         "bounded near 35%; a real gain must be visible against the RANDOM control.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim19_verify_cost.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM19_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    rows = {"SAME": {}, "TRANS": {}}
    m = {"SAME": {}, "TRANS": {}}
    for fam, combos in (("SAME", SAME), ("TRANS", TRANS)):
        for a in arms:
            rows[fam][a] = run(combos, TEST, a, bb)
            m[fam][a] = metrics(rows[fam][a])

    S, T = m["SAME"], m["TRANS"]
    V1 = S["ADAPTIVE"]["ops"] <= 0.80 * S["FIXED"]["ops"]
    V2 = 0.95 * S["FIXED"]["ops"] <= S["RANDOM"]["ops"] <= 1.05 * S["FIXED"]["ops"]
    V3 = S["ADAPTIVE"]["solve"] >= S["FIXED"]["solve"]
    V4 = T["ADAPTIVE"]["ops"] <= 0.95 * T["FIXED"]["ops"]
    F = {"V1": bool(V1), "V2": bool(V2), "V3": bool(V3), "V4": bool(V4)}
    v = ("VERIFICATION_ORDERING_SUPPORTED" if (V1 and V2 and V3) else
         "PARTIAL" if V1 else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim19.verify_cost.v2", "status_line": STATUS,
           "study_id": pre["study_id"], "attempt": 2, "prereg_sha256": sha,
           "rfc3161_verified": ts_ok, "arms": m, "flags": F, "verdict": v,
           "external_replications": 0,
           "ratios": {"same_adaptive_over_fixed": S["ADAPTIVE"]["ops"] / S["FIXED"]["ops"],
                      "same_random_over_fixed": S["RANDOM"]["ops"] / S["FIXED"]["ops"],
                      "same_fixed_over_floor": S["FIXED"]["ops"] / S["FIXED"]["floor"],
                      "same_adaptive_over_floor": S["ADAPTIVE"]["ops"] / S["ADAPTIVE"]["floor"],
                      "trans_adaptive_over_fixed": T["ADAPTIVE"]["ops"] / T["FIXED"]["ops"]}}
    (OUT / "PRIM19_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM19_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim19.rows.v2", "seeds": list(TEST),
         "families": {"SAME": [list(c) for c in SAME], "TRANS": [list(c) for c in TRANS]},
         "rows": rows}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok)
    for fam in ("SAME", "TRANS"):
        for a in arms:
            x = m[fam][a]
            print(f"{fam:5s} {a:8s} ops {x['ops']:6.1f} floor {x['floor']:5.1f} "
                  f"overhead {x['overhead']:5.1f} solve {x['solve']:.3f} vo {x['visible_only']}")
    print("ratios", {k: round(x, 3) for k, x in res["ratios"].items()})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
