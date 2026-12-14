"""RSI-PRIM-20 — risk-calibrated verification: is a bounded false-accept rate cheaper?

PRIM-19 closed the ordering line: with recency search the fitter costs ~82 ops = 47 (perfect
candidate, full visible check) + 35 (refutations), and neither term is compressible by reordering.
The only remaining way to cut cost is to check *fewer* examples and accept the risk.

This study maps that frontier explicitly. The fitter is run on a fraction f of the visible examples
and the resulting program is scored on the hidden set, which the fitter never sees. A "false
accept" is a fit that the hidden set rejects — the exact quantity a risk budget would have to
cover.

Arms:
  FULL      f = 1.00 (current behaviour, zero false accepts by construction)
  GATE_85   f = 0.85, prefix sample
  GATE_70   f = 0.70, prefix sample
  GATE_50   f = 0.50, prefix sample
  RANDOM_85 f = 0.85, beacon-random sample (is a prefix biased toward easy examples?)

Search order is the recency policy for every arm, so only the number of checked examples changes.

Preregistered:
  W1 SAVING    GATE_70 ops <=0.80*FULL ops on SAME
  W2 SAFETY    GATE_70 false-accept rate <=0.01 with a 95% Clopper-Pearson upper bound <=0.02
  W3 MONOTONE  false-accept rate non-decreasing in aggressiveness (50 >= 70 >= 85 >= FULL)
  W4 TRANSFER  GATE_70 satisfies W1 and W2 on TRANS
Decision: RISK_CALIBRATED_GATE_SUPPORTED iff W1-W4; PARTIAL iff W1,W2.
This is a measured tradeoff, not a promotion: a gate that buys speed with false accepts does not
satisfy the standing zero-false-accept norm outside an explicit budget.
"""
from __future__ import annotations

import hashlib
import json
import math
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
from cain.meta_evo_v10.prereg_guard import freeze  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM20_RISK_GATE_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
RED = P8.RED
T_GRID = P8.T_GRID
K_GRID = P8.K_GRID
SAME = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
TRANS = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("sum", "abs_max")]
SEEDS = (29101, 29102, 29103, 29104, 29105, 29106)
ARMS = {"FULL": (1.00, "prefix"), "GATE_85": (0.85, "prefix"), "GATE_70": (0.70, "prefix"),
        "GATE_50": (0.50, "prefix"), "RANDOM_85": (0.85, "random")}
DECAY = 0.25


def cp_upper(k, n, alpha=0.05):
    """Exact Clopper-Pearson one-sided upper bound for a binomial rate (bisection)."""
    if n == 0:
        return 1.0
    if k == n:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        # P(X <= k | n, mid) for the binomial CDF via logs
        cdf = 0.0
        for i in range(k + 1):
            cdf += math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                            + i * math.log(mid) + (n - i) * math.log(1 - mid)) if mid > 0 else 0.0
        if cdf > alpha:
            lo = mid
        else:
            hi = mid
    return hi


def fit_on(t, Tord, Kord, Redord, sample):
    """fit_order restricted to a subset of the visible examples."""
    chk = sample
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
                    ok = False
                    break
            if not ok:
                continue
            for k in Kord:
                ok2 = True
                for x, y in lo:
                    ops += 1
                    if rf([k * v for v in x]) != y:
                        ok2 = False
                        break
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


def run(combos, arm, bb):
    frac, mode = ARMS[arm]
    tw, kw, rw = {}, {}, {}
    sorder = (list(T_GRID), list(K_GRID), list(RED))
    rows = []
    for ci, (T, k, r) in enumerate(combos):
        for si, s in enumerate(SEEDS):
            t, _ = I4.build(T, k, r, s)
            vis = t["train"] + t["adv"] + t["test"]
            n = len(vis)
            nchk = max(2, min(n, int(round(frac * n))))
            if mode == "prefix":
                sel = list(range(nchk))
            else:
                sd = int.from_bytes(hashlib.sha256(
                    bb + b"|p20|" + str(ci).encode() + b"|" + str(si).encode()).digest()[:8], "big")
                sel = sorted(random.Random(sd).sample(range(n), nchk))
            sample = [vis[i] for i in sel]
            search_used = [list(sorder[0][:4]), list(sorder[1][:4]), list(sorder[2][:3])]
            p, ops = fit_on(t, sorder[0], sorder[1], sorder[2], sample)
            ok, oo = score(t, p, ops)
            rows.append({"combo": [T, k, r], "seed": s, "fit": list(p) if p else None,
                         "solve": bool(ok), "ops": oo, "n_vis": n, "n_check": nchk,
                         "sel": sel, "arm": arm, "search_used": search_used})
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
    fa = sum(1 for r in rows if r["fit"] and not r["solve"])
    nofit = sum(1 for r in rows if r["fit"] is None)
    return {"ops": mean([r["ops"] for r in rows]),
            "solve": sum(1 for r in rows if r["solve"]) / len(rows),
            "n": len(rows), "false_accepts": fa,
            "false_accept_rate": fa / len(rows), "cp95_upper": cp_upper(fa, len(rows)),
            "no_fit": nofit,
            "mean_checked": mean([r["n_check"] for r in rows])}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    pre = {"schema": "cain42.rsi_prim20.risk_gate.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-20-RISK-CALIBRATED-GATE",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "What does it cost in false accepts to verify only a fraction of the "
                       "visible examples, and is a 1% budget achievable at a useful saving?",
           "search_policy": f"recency ranking, decay {DECAY}",
           "arms": {k: {"fraction": v[0], "mode": v[1]} for k, v in ARMS.items()},
           "families": {"SAME": SAME, "TRANS": TRANS}, "seeds": list(SEEDS),
           "statistics": "false-accept rate with exact Clopper-Pearson 95% one-sided bound",
           "hypotheses": {"W1": "GATE_70 ops <=0.80*FULL on SAME",
                          "W2": "GATE_70 false-accept rate <=0.01 and CP95 upper <=0.02",
                          "W3": "rate monotone in aggressiveness (50>=70>=85>=FULL)",
                          "W4": "GATE_70 satisfies W1 and W2 on TRANS"},
           "decision": "RISK_CALIBRATED_GATE_SUPPORTED iff W1-W4; PARTIAL iff W1,W2.",
           "prediction": "ops fall roughly with the checked fraction; false accepts are rare but "
                         "non-zero, and the 1% budget is the binding constraint.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim20_risk_gate.py",
               "cain/meta_evo_v10/prereg_guard.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = freeze(OUT / "PRIM20_PREREGISTRATION.json", pre)
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    rows, m = {"SAME": {}, "TRANS": {}}, {"SAME": {}, "TRANS": {}}
    for fam, combos in (("SAME", SAME), ("TRANS", TRANS)):
        for a in ARMS:
            rows[fam][a] = run(combos, a, bb)
            m[fam][a] = metrics(rows[fam][a])

    S, T = m["SAME"], m["TRANS"]
    W1 = S["GATE_70"]["ops"] <= 0.80 * S["FULL"]["ops"]
    W2 = S["GATE_70"]["false_accept_rate"] <= 0.01 and S["GATE_70"]["cp95_upper"] <= 0.02
    W3 = (S["GATE_50"]["false_accept_rate"] >= S["GATE_70"]["false_accept_rate"] >=
          S["GATE_85"]["false_accept_rate"] >= S["FULL"]["false_accept_rate"])
    W4 = (T["GATE_70"]["ops"] <= 0.80 * T["FULL"]["ops"] and
          T["GATE_70"]["false_accept_rate"] <= 0.01 and T["GATE_70"]["cp95_upper"] <= 0.02)
    F = {"W1": bool(W1), "W2": bool(W2), "W3": bool(W3), "W4": bool(W4)}
    v = ("RISK_CALIBRATED_GATE_SUPPORTED" if all(F.values()) else
         "PARTIAL" if (W1 and W2) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim20.risk_gate.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "arms": m, "flags": F, "verdict": v, "external_replications": 0,
           "frontier": {fam: {a: {"fraction": ARMS[a][0], "ops": m[fam][a]["ops"],
                                  "fa_rate": m[fam][a]["false_accept_rate"]} for a in ARMS}
                        for fam in ("SAME", "TRANS")}}
    (OUT / "PRIM20_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM20_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim20.rows.v1", "seeds": list(SEEDS),
         "families": {"SAME": [list(c) for c in SAME], "TRANS": [list(c) for c in TRANS]},
         "rows": rows}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok)
    for fam in ("SAME", "TRANS"):
        for a in ARMS:
            x = m[fam][a]
            print(f"{fam:5s} {a:9s} ops {x['ops']:6.1f} checked {x['mean_checked']:4.1f} "
                  f"solve {x['solve']:.3f} FA {x['false_accepts']:2d}/{x['n']} "
                  f"rate {x['false_accept_rate']:.4f} cp95 {x['cp95_upper']:.3f}")
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
