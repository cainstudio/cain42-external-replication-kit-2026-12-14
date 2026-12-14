"""RSI-PRIM-12 — is the forgetting rate learnable and does it generalize across shifts?

PRIM-11 found decay 0.8 beat no-forget and reset on A->B, but the rate was fixed a priori.
This study learns the decay on one shift and tests it on a DIFFERENT shift:

  dev  A (T 14/18) -> B (T 9/22)
  test A (T 14/18) -> C (T 5/24)

Decay grid: {1.0, 0.95, 0.9, 0.8, 0.6}. Learned decay = best dev post-shift last-8 subject to
home cost <=1.10x no-forget.

Arms on test:
  LEARNED     decay chosen on dev
  BEST_FIXED  best decay on the test shift itself (oracle over the grid)
  FIXED_0.8   PRIM-11's rate
  NO_FORGET   1.0
  RESET       clear at switch
  DEFAULT     fixed order
  OFFLINE_A   home order

Preregistered:
  D1 HEADROOM  BEST_FIXED C last8 <=0.80*NO_FORGET C last8
  D2 GENERAL   LEARNED C last8 <=1.15*BEST_FIXED C last8
  D3 HOME      LEARNED A <=1.10*NO_FORGET A
  D4           0 false accepts
Decision: ADAPTIVE_DECAY_SUPPORTED iff D1-D4; PARTIAL iff D1,D2.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402
from cain.meta_evo_v10 import prim10_online_order as P10  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM12_ADAPTIVE_DECAY_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
A = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
B = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("sum", "abs_max")]
C = [(T, k, r) for T in (5, 24) for k in (4, -4) for r in ("sum", "abs_max")]
DECAYS = (1.0, 0.95, 0.9, 0.8, 0.6)
DEV = (21001, 21002, 21003)
N_SEEDS = 3


def run(A_, B_, seeds, mode, decay=1.0, offline=None):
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
                             "order_used": used, "mode": mode, "decay": decay})
                if p is not None and mode in ("DECAY", "NO_FORGET", "RESET"):
                    if mode == "DECAY" and decay < 1.0:
                        for d in (tw, kw, rw):
                            for key in list(d):
                                d[key] *= decay
                    tw[p[0]] = tw.get(p[0], 0) + 1
                    kw[p[1]] = kw.get(p[1], 0) + 1
                    rw[p[2]] = rw.get(p[2], 0) + 1
                    order = P10.order_from_weights(tw, kw, rw)
    return rows


def mean(xs): return sum(xs) / len(xs) if xs else 0.0


def metrics(rows):
    a = [r for r in rows if r["phase"] == "A"]; b = [r for r in rows if r["phase"] == "B"]
    return {"A": mean([r["ops"] for r in a]), "B_first8": mean([r["ops"] for r in b[:8]]),
            "B_last8": mean([r["ops"] for r in b[-8:]]), "B": mean([r["ops"] for r in b]),
            "solveA": sum(1 for r in a if r["solve"]) / len(a),
            "solveB": sum(1 for r in b if r["solve"]) / len(b),
            "visible_only": sum(1 for r in rows if r["fit"] and not r["solve"])}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim12|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 21000
        if s not in seeds and s not in DEV:
            seeds.append(s)
        i += 1
    Tord, Kord, Redord, _ = P8.learn_order(A, DEV)
    offline = (Tord, Kord, Redord)
    # dev: learn decay on A->B
    dev = {d: metrics(run(A, B, DEV, "DECAY", d)) for d in DECAYS}
    baseA = dev[1.0]["A"]
    eligible = [d for d in DECAYS if dev[d]["A"] <= 1.10 * baseA]
    learned = min(eligible, key=lambda d: dev[d]["B_last8"]) if eligible else 1.0
    pre = {"schema": "cain42.rsi_prim12.adaptive_decay.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-12-ADAPTIVE-DECAY",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Is the forgetting rate learnable on one shift and transferable to a "
                       "different shift?",
           "dev_shift": {"A": A, "B": B}, "test_shift": {"A": A, "C": C},
           "decays": list(DECAYS), "dev_seeds": list(DEV), "test_seeds": seeds,
           "dev_metrics": {str(d): dev[d] for d in DECAYS},
           "learned_decay": learned,
           "hypotheses": {"D1": "BEST_FIXED C last8 <=0.80*NO_FORGET C last8",
                          "D2": "LEARNED C last8 <=1.15*BEST_FIXED C last8",
                          "D3": "LEARNED A <=1.10*NO_FORGET A",
                          "D4": "0 false accepts"},
           "decision": "ADAPTIVE_DECAY_SUPPORTED iff D1-D4; PARTIAL iff D1,D2.",
           "prediction": "0.8 should be near-best on both shifts; if the new shift prefers a "
                         "much stronger or weaker decay, D2 fails.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim12_adaptive_decay.py", "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py", "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM12_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    # test on A->C
    test = {d: metrics(run(A, C, seeds, "DECAY", d)) for d in DECAYS}
    best_fixed = min(DECAYS, key=lambda d: test[d]["B_last8"])
    noforget = test[1.0]
    learned_m = test[learned]
    reset_m = metrics(run(A, C, seeds, "RESET"))
    default_m = metrics(run(A, C, seeds, "DEFAULT"))
    offline_m = metrics(run(A, C, seeds, "OFFLINE_A", offline=offline))
    D1 = best_fixed != 1.0 and test[best_fixed]["B_last8"] <= 0.80 * noforget["B_last8"]
    D2 = learned_m["B_last8"] <= 1.15 * test[best_fixed]["B_last8"]
    D3 = learned_m["A"] <= 1.10 * noforget["A"]
    D4 = learned_m["visible_only"] == 0
    F = {"D1": bool(D1), "D2": bool(D2), "D3": bool(D3), "D4": bool(D4)}
    v = ("ADAPTIVE_DECAY_SUPPORTED" if all(F.values()) else
         "PARTIAL" if (D1 and D2) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim12.adaptive_decay.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "dev_metrics": {str(d): dev[d] for d in DECAYS}, "learned_decay": learned,
           "test_metrics": {str(d): test[d] for d in DECAYS}, "best_fixed_test": best_fixed,
           "arms": {"LEARNED": learned_m, "BEST_FIXED": test[best_fixed], "NO_FORGET": noforget,
                    "RESET": reset_m, "DEFAULT": default_m, "OFFLINE_A": offline_m},
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM12_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok, "learned decay", learned, "best test", best_fixed)
    print("dev", {d: round(dev[d]["B_last8"], 1) for d in DECAYS})
    print("test", {d: round(test[d]["B_last8"], 1) for d in DECAYS})
    print("arms", {k: (round(v["solveB"], 3), round(v["B_last8"], 1)) for k, v in res["arms"].items()})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
