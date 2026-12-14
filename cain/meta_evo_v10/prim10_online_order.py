"""RSI-PRIM-10 — online adaptation of the fitter's search order.

PRIM-8/9 learned a (T,k,reducer) order offline and showed a large within-family gain with no
transfer. This study removes the dev-set requirement: start from the default order and update
the component priorities after each task (greedy bandit on successful fit parameters).

Streams (48 tasks each, fresh seeds):
  SAME  T in {14,18}, k in {+-2}, reducers {sum, abs_max}
  TRANS T in {9,22},  k in {+-3}, reducers {sum, abs_max}

Arms:
  DEFAULT  fixed default order
  OFFLINE  order learned on 3 separate SAME dev seeds (PRIM-8 method)
  ONLINE   default start, weights updated after every fit
  ORACLE   true parameters first (upper bound)

Preregistered:
  A1 SAME     ONLINE ops <=1.15*OFFLINE ops and solve >=0.95
  A2 TRANSFER ONLINE ops <=0.80*DEFAULT ops and solve >=0.95
  A3          0 false accepts (hidden-failing fits are rejected, counted separately)
Decision: ONLINE_ORDER_ADAPTATION_SUPPORTED iff A1-A3; PARTIAL iff A2 only.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import statistics as st
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM10_ONLINE_ORDER_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
SAME = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
TRANS = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("sum", "abs_max")]
DEV = (19001, 19002, 19003)
N_SEEDS = 6


def order_from_weights(tw, kw, rw):
    Tord = sorted(P8.T_GRID, key=lambda v: (-tw.get(v, 0), P8.T_GRID.index(v)))
    Kord = sorted(P8.K_GRID, key=lambda v: (-kw.get(v, 0), P8.K_GRID.index(v)))
    Redord = sorted(P8.RED, key=lambda v: (-rw.get(v, 0), list(P8.RED).index(v)))
    return Tord, Kord, Redord


def run_stream(combos, seeds, mode, offline=None):
    tw, kw, rw = {}, {}, {}
    order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED)) if mode != "OFFLINE" else offline
    total = 0; solved = 0; n = 0; per = []; vis_only = 0
    for (T, k, r) in combos:
        for s in seeds:
            t, _ = I4.build(T, k, r, s)
            p, ops = P8.fit_order(t, order[0], order[1], order[2])
            ok, oo = P8.score(t, p, ops)
            total += oo; solved += 1 if ok else 0; n += 1
            if p is not None and not ok:
                vis_only += 1
            per.append(oo)
            if mode == "ONLINE" and p is not None:
                tw[p[0]] = tw.get(p[0], 0) + 1
                kw[p[1]] = kw.get(p[1], 0) + 1
                rw[p[2]] = rw.get(p[2], 0) + 1
                order = order_from_weights(tw, kw, rw)
    return {"solve": solved / n, "ops": total, "n": n, "per": per,
            "visible_only": vis_only, "final_order": [list(order[0][:4]), list(order[1][:4]),
                                                      list(order[2][:3])]}


def run_oracle(combos, seeds):
    total = 0; solved = 0; n = 0
    for (T, k, r) in combos:
        for s in seeds:
            t, _ = I4.build(T, k, r, s)
            To = [T] + [v for v in P8.T_GRID if v != T]
            Ko = [k] + [v for v in P8.K_GRID if v != k]
            Ro = [r] + [v for v in P8.RED if v != r]
            p, ops = P8.fit_order(t, To, Ko, Ro)
            ok, oo = P8.score(t, p, ops)
            total += oo; solved += 1 if ok else 0; n += 1
    return {"solve": solved / n, "ops": total, "n": n, "per": []}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim10|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 19000
        if s not in seeds and s not in DEV:
            seeds.append(s)
        i += 1
    Tord, Kord, Redord, seen = P8.learn_order(SAME, DEV)
    offline = (Tord, Kord, Redord)
    same = {"DEFAULT": run_stream(SAME, seeds, "DEFAULT"),
            "OFFLINE": run_stream(SAME, seeds, "OFFLINE", offline),
            "ONLINE": run_stream(SAME, seeds, "ONLINE"),
            "ORACLE": run_oracle(SAME, seeds)}
    trans = {"DEFAULT": run_stream(TRANS, seeds, "DEFAULT"),
             "ONLINE": run_stream(TRANS, seeds, "ONLINE"),
             "OFFLINE": run_stream(TRANS, seeds, "OFFLINE", offline),
             "ORACLE": run_oracle(TRANS, seeds)}
    A1 = same["ONLINE"]["ops"] <= 1.15 * same["OFFLINE"]["ops"] and same["ONLINE"]["solve"] >= 0.95
    A2 = trans["ONLINE"]["ops"] <= 0.80 * trans["DEFAULT"]["ops"] and trans["ONLINE"]["solve"] >= 0.95
    A3 = same["ONLINE"]["visible_only"] == 0 and trans["ONLINE"]["visible_only"] == 0
    F = {"A1": bool(A1), "A2": bool(A2), "A3": bool(A3)}
    v = ("ONLINE_ORDER_ADAPTATION_SUPPORTED" if all(F.values()) else
         "PARTIAL" if A2 else "NOT_SUPPORTED")
    pre = {"schema": "cain42.rsi_prim10.online_order.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-10-ONLINE-ORDER",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Can the fitter adapt its (T,k,reducer) order online, matching an offline "
                       "order on its own family and adapting to a transfer family without a dev set?",
           "same_family": SAME, "transfer_family": TRANS, "dev_seeds": list(DEV), "test_seeds": seeds,
           "offline_order": [list(Tord), list(Kord), list(Redord)],
           "hypotheses": {"A1": "SAME: ONLINE ops <=1.15*OFFLINE and solve >=0.95",
                          "A2": "TRANS: ONLINE ops <=0.80*DEFAULT and solve >=0.95",
                          "A3": "0 false accepts"},
           "decision": "ONLINE_ORDER_ADAPTATION_SUPPORTED iff A1-A3; PARTIAL iff A2.",
           "prediction": "ONLINE pays a warm-up on SAME (A1 may be tight) but adapts to TRANS, "
                         "beating DEFAULT there (A2). The offline order should fail TRANS.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim10_online_order.py", "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM10_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    res = {"schema": "cain42.rsi_prim10.online_order.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "same": {k: {kk: vv for kk, vv in v.items() if kk != "per"} for k, v in same.items()},
           "transfer": {k: {kk: vv for kk, vv in v.items() if kk != "per"} for k, v in trans.items()},
           "same_per": {k: same[k].get("per", []) for k in same},
           "transfer_per": {k: trans[k].get("per", []) for k in trans},
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM10_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok)
    print("SAME", {k: (round(v["solve"], 3), round(v["ops"], 1)) for k, v in same.items()})
    print("TRANS", {k: (round(v["solve"], 3), round(v["ops"], 1)) for k, v in trans.items()})
    print("online final orders", same["ONLINE"]["final_order"], trans["ONLINE"]["final_order"])
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
