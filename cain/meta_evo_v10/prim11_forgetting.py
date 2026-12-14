"""RSI-PRIM-11 — strategic forgetting under distribution shift in the fitter order.

PRIM-10's online bandit never forgets. A stream that switches families should expose stale
prior weights: on the new family the fitter keeps trying the old T/k first. This study tests
three memory policies on a two-phase stream:

  Phase A: T in {14,18}, k in {+-2}   (24 tasks)
  Phase B: T in {9,22},  k in {+-3}   (24 tasks, same seeds)

Arms:
  NO_FORGET  accumulate weights
  DECAY      multiply all weights by 0.8 before each update
  RESET      clear weights at the phase switch (oracle-detected shift, upper bound)
  DEFAULT    fixed default order
  OFFLINE_A  order learned on separate Phase-A dev seeds

Preregistered:
  S1 ADAPT   NO_FORGET last-8 Phase-B ops <=0.25*DEFAULT last-8 Phase-B ops
  S2 FORGET  DECAY first-8 Phase-B ops <=0.80*NO_FORGET first-8 Phase-B ops
  S3 HOME    DECAY Phase-A ops <=1.10*NO_FORGET Phase-A ops
  S4         0 false accepts
Decision: STRATEGIC_FORGETTING_SUPPORTED iff S1-S4; PARTIAL iff S2.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import time
import sys

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402
from cain.meta_evo_v10 import prim10_online_order as P10  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM11_FORGETTING_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
A = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
B = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("sum", "abs_max")]
DEV = (20001, 20002, 20003)
N_SEEDS = 3
DECAY = 0.8


def run(A_, B_, seeds, mode, offline=None):
    tw, kw, rw = {}, {}, {}
    order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED)) if mode != "OFFLINE_A" else offline
    rows = []
    for phase, combos in (("A", A_), ("B", B_)):
        if phase == "B" and mode == "RESET":
            tw, kw, rw = {}, {}, {}
            order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
        for (T, k, r) in combos:
            for s in seeds:
                t, _ = I4.build(T, k, r, s)
                used = [list(order[0][:4]), list(order[1][:4]), list(order[2][:3])]
                p, ops = P8.fit_order(t, order[0], order[1], order[2])
                ok, oo = P8.score(t, p, ops)
                rows.append({"phase": phase, "combo": [T, k, r], "seed": s,
                             "fit": list(p) if p else None, "solve": bool(ok), "ops": oo,
                             "order_used": used, "mode": mode})
                if mode in ("NO_FORGET", "DECAY", "RESET") and p is not None:
                    if mode == "DECAY":
                        for d in (tw, kw, rw):
                            for key in list(d):
                                d[key] *= DECAY
                    tw[p[0]] = tw.get(p[0], 0) + 1
                    kw[p[1]] = kw.get(p[1], 0) + 1
                    rw[p[2]] = rw.get(p[2], 0) + 1
                    order = P10.order_from_weights(tw, kw, rw)
    return rows


def mean(rows):
    return sum(r["ops"] for r in rows) / len(rows) if rows else 0.0


def solve(rows):
    return sum(1 for r in rows if r["solve"]) / len(rows) if rows else 0.0


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim11|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 20000
        if s not in seeds and s not in DEV:
            seeds.append(s)
        i += 1
    Tord, Kord, Redord, seen = P8.learn_order(A, DEV)
    offline = (Tord, Kord, Redord)
    pre = {"schema": "cain42.rsi_prim11.forgetting.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-11-STRATEGIC-FORGETTING",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does decaying or resetting stale fitter-order weights speed recovery "
                       "after a family switch without materially hurting the home family?",
           "phase_A": A, "phase_B": B, "dev_seeds": list(DEV), "test_seeds": seeds,
           "decay": DECAY, "offline_A_order": [list(Tord), list(Kord), list(Redord)],
           "hypotheses": {"S1": "NO_FORGET last-8 B <=0.25*DEFAULT last-8 B",
                          "S2": "DECAY first-8 B <=0.80*NO_FORGET first-8 B",
                          "S3": "DECAY A <=1.10*NO_FORGET A",
                          "S4": "0 false accepts"},
           "decision": "STRATEGIC_FORGETTING_SUPPORTED iff S1-S4; PARTIAL iff S2.",
           "prediction": "NO_FORGET adapts but pays a stale-prior cost in the first B tasks; "
                         "DECAY recovers faster at a small A cost. RESET is the B upper bound.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim11_forgetting.py", "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py", "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM11_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    rows = {"NO_FORGET": run(A, B, seeds, "NO_FORGET"),
            "DECAY": run(A, B, seeds, "DECAY"),
            "RESET": run(A, B, seeds, "RESET"),
            "DEFAULT": run(A, B, seeds, "DEFAULT"),
            "OFFLINE_A": run(A, B, seeds, "OFFLINE_A", offline)}
    stats = {}
    for k, R in rows.items():
        rb = [r for r in R if r["phase"] == "B"]
        stats[k] = {"A_ops": mean([r for r in R if r["phase"] == "A"]),
                    "A_solve": solve([r for r in R if r["phase"] == "A"]),
                    "B_first8": mean(rb[:8]), "B_last8": mean(rb[-8:]),
                    "B_solve": solve(rb), "B_ops": mean(rb),
                    "visible_only": sum(1 for r in R if r["fit"] and not r["solve"])}
    S1 = stats["NO_FORGET"]["B_last8"] <= 0.25 * stats["DEFAULT"]["B_last8"]
    S2 = stats["DECAY"]["B_first8"] <= 0.80 * stats["NO_FORGET"]["B_first8"]
    S3 = stats["DECAY"]["A_ops"] <= 1.10 * stats["NO_FORGET"]["A_ops"]
    S4 = all(stats[k]["visible_only"] == 0 for k in ("NO_FORGET", "DECAY", "RESET"))
    F = {"S1": bool(S1), "S2": bool(S2), "S3": bool(S3), "S4": bool(S4)}
    v = ("STRATEGIC_FORGETTING_SUPPORTED" if all(F.values()) else
         "PARTIAL" if S2 else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim11.forgetting.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "stats": stats, "flags": F, "verdict": v, "external_replications": 0,
           "rows": {k: v for k, v in rows.items()}}
    (OUT / "PRIM11_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok)
    for k, s in stats.items():
        print(k, {kk: (round(vv, 1) if isinstance(vv, float) else vv) for kk, vv in s.items()})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
