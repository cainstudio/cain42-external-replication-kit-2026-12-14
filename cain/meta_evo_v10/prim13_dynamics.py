"""RSI-PRIM-13 — is the learned forgetting rate an artifact of the abrupt-shift dynamic?

PRIM-12 learned decay 0.6 on an abrupt A->B shift and found it optimal on a second abrupt shift.
But the decay curve was nearly identical across shifts, suggesting the rate may be a property of
the learner/stream length rather than of the shift. This study changes the DYNAMIC:

  dev   abrupt: 24 A tasks, then 24 B tasks
  test  gradual: 48 tasks in four 12-task blocks with B proportion 0, 1/4, 1/2, 3/4

On a gradual shift old A tasks remain useful, so over-forgetting should hurt. The decay learned
on the abrupt dev shift is tested against the gradual-best decay.

Preregistered:
  F1 DIAGNOSTIC  gradual-best decay differs from the learned decay
  F2 TRANSFER    learned gradual last-12 ops <=1.15*gradual-best last-12
  F3             0 false accepts
Decision: RATE_TRANSFERS_ACROSS_DYNAMICS iff F2,F3; RATE_SHIFT_SPECIFIC otherwise.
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
from cain.meta_evo_v10 import prim12_adaptive_decay as P12  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM13_DYNAMICS_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
A = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
B = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("sum", "abs_max")]
DECAYS = (1.0, 0.95, 0.9, 0.8, 0.6)
DEV = (22001, 22002, 22003)
N_SEEDS = 3


def cycle(xs, n):
    return [xs[i % len(xs)] for i in range(n)]


STREAM = (cycle(A, 12) + cycle(A, 9) + cycle(B, 3) +
          cycle(A, 6) + cycle(B, 6) + cycle(A, 3) + cycle(B, 9))


def run_stream(stream, seeds, decay):
    tw, kw, rw = {}, {}, {}
    order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
    rows = []
    for ci, (T, k, r) in enumerate(stream):
        for s in seeds:
            t, _ = I4.build(T, k, r, s)
            used = [list(order[0][:4]), list(order[1][:4]), list(order[2][:3])]
            p, ops = P8.fit_order(t, order[0], order[1], order[2])
            ok, oo = P8.score(t, p, ops)
            rows.append({"idx": ci, "combo": [T, k, r], "seed": s,
                         "fit": list(p) if p else None, "solve": bool(ok), "ops": oo,
                         "order_used": used, "decay": decay})
            if p is not None:
                if decay < 1.0:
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
    last = [r for r in rows if r["idx"] >= len(STREAM) - 12]
    return {"last12": mean([r["ops"] for r in last]),
            "solve": sum(1 for r in last if r["solve"]) / len(last),
            "total": mean([r["ops"] for r in rows]),
            "visible_only": sum(1 for r in rows if r["fit"] and not r["solve"])}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim13|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 22000
        if s not in seeds and s not in DEV:
            seeds.append(s)
        i += 1
    dev = {d: P12.metrics(P12.run(A, B, DEV, "DECAY", d)) for d in DECAYS}
    baseA = dev[1.0]["A"]
    elig = [d for d in DECAYS if dev[d]["A"] <= 1.10 * baseA]
    learned = min(elig, key=lambda d: dev[d]["B_last8"]) if elig else 1.0
    pre = {"schema": "cain42.rsi_prim13.dynamics.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-13-DYNAMICS",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does the decay learned on an abrupt shift transfer to a gradual shift, "
                       "or is the rate an artifact of the abrupt dynamic?",
           "dev_shift": {"kind": "abrupt", "A": A, "B": B},
           "test_stream": {"kind": "gradual", "blocks": "12 A | 9A+3B | 6A+6B | 3A+9B",
                           "combos": [list(c) for c in STREAM]},
           "decays": list(DECAYS), "dev_seeds": list(DEV), "test_seeds": seeds,
           "dev_metrics": {str(d): dev[d] for d in DECAYS}, "learned_decay": learned,
           "hypotheses": {"F1": "gradual-best decay differs from learned (diagnostic)",
                          "F2": "learned gradual last12 <=1.15*gradual-best last12",
                          "F3": "0 false accepts"},
           "decision": "RATE_TRANSFERS_ACROSS_DYNAMICS iff F2,F3; RATE_SHIFT_SPECIFIC otherwise.",
           "prediction": "Gradual shift keeps A tasks useful; if 0.6 over-forgets, a weaker "
                         "decay wins and F2 may fail, bounding PRIM-12's rate to abrupt shifts.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim13_dynamics.py", "cain/meta_evo_v10/prim12_adaptive_decay.py",
               "cain/meta_evo_v10/prim10_online_order.py", "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM13_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    test = {d: metrics(run_stream(STREAM, seeds, d)) for d in DECAYS}
    best = min(DECAYS, key=lambda d: test[d]["last12"])
    F1 = best != learned
    F2 = test[learned]["last12"] <= 1.15 * test[best]["last12"]
    F3 = test[learned]["visible_only"] == 0
    F = {"F1": bool(F1), "F2": bool(F2), "F3": bool(F3)}
    v = ("RATE_TRANSFERS_ACROSS_DYNAMICS" if (F2 and F3) else "RATE_SHIFT_SPECIFIC")
    res = {"schema": "cain42.rsi_prim13.dynamics.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "dev_metrics": {str(d): dev[d] for d in DECAYS}, "learned_decay": learned,
           "test_metrics": {str(d): test[d] for d in DECAYS}, "gradual_best": best,
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM13_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok, "learned", learned, "gradual best", best)
    print("dev B_last8", {d: round(dev[d]["B_last8"], 1) for d in DECAYS})
    print("gradual last12", {d: round(test[d]["last12"], 1) for d in DECAYS})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
