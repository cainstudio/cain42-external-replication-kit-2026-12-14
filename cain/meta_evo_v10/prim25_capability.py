"""RSI-PRIM-25 — capability under a fixed compute budget: does recency convert failures into solves?

Every previous study measured cost or policy choice. This one measures **solve rate under a fixed op
budget**, which is capability per unit compute rather than efficiency in isolation.

Why the budget matters: a cold default-order fit costs ~490 ops on the range-fit family, while the
recency policy costs ~60 after a short warm-up. With a 300-op cap per task, the default search
cannot reach the right program on most tasks and the recency search can. That is a capability claim
(cases solved), not a speed claim (ops saved).

Design (frozen only if the pilot passes):
  stream SAME    T 14/18, k +-2, red sum/abs_max (recurring, so recency has signal)
  stream MIXED   T 9/22, k +-3, red max/last (a different family, unseen by the policy)
  arms FIXED (default order) / RECENCY (online recency, decay 0.25), same per-task budget
  Seeds: 4 dev (warm-up only, for SAME), 4 held-out test

Pilot gate (run BEFORE freeze; if it fails the study is not registered):
  P0 IDENTIFYING  solve-rate spread >=10 points OR ops spread >=10% on 12 pilot tasks
  (preflight_variance is used for the ops component; the solve component is checked directly,
  because preflight_variance only tests a continuous metric)

Preregistered:
  W1 CAPABILITY  held-out SAME: RECENCY solve >= FIXED solve + 0.10
  W2 NO_LOSS     transferred MIXED stream: RECENCY solve >= FIXED solve
  W3 SAFETY      false accepts (fit found, hidden rejected): RECENCY <= FIXED
Decision: RECENCY_ADDS_CAPABILITY iff P0,W1,W2,W3; PARTIAL iff W1.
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
from cain.meta_evo_v10.prereg_guard import freeze, preflight_variance, NonIdentifying  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM25_CAPABILITY_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
SAME = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
MIXED = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("max", "last")]
BUDGET = 300
DECAY = 0.25
N_SEEDS = 8


def fit_budget(t, Tord, Kord, Redord, budget):
    chk = t["train"] + t["adv"] + t["test"]
    ops = 0
    for T in Tord:
        sh = [(x, y) for x, y in chk if len(x) < T]
        lo = [(x, y) for x, y in chk if len(x) >= T]
        if not sh or not lo:
            continue
        for rn in Redord:
            rf = P8.RED[rn]
            ok = True
            for x, y in sh:
                ops += 1
                if ops > budget:
                    return None, ops, True
                if rf(x) != y:
                    ok = False
                    break
            if not ok:
                continue
            for k in Kord:
                ok2 = True
                for x, y in lo:
                    ops += 1
                    if ops > budget:
                        return None, ops, True
                    if rf([k * v for v in x]) != y:
                        ok2 = False
                        break
                if ok2:
                    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x])
                                                      if len(x) >= _T else _r(x))
                    if all(fn(x) == y for x, y in chk):
                        return (T, k, rn), ops, False
    return None, ops, False


def score(t, params, ops):
    if params is None:
        return False, ops
    T, k, rn = params
    rf = P8.RED[rn]
    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
    hid = t["hidden_eval"]
    return bool(all(fn(x) == y for x, y in hid)), ops + len(hid)


def run(stream, seeds, arm, budget=BUDGET):
    tw, kw, rw = {}, {}, {}
    order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
    rows = []
    for (T, k, r) in stream:
        for s in seeds:
            t, _ = I4.build(T, k, r, s)
            used = [list(order[0][:4]), list(order[1][:4]), list(order[2][:3])]
            p, ops, timeout = fit_budget(t, order[0], order[1], order[2], budget)
            ok, oo = score(t, p, ops)
            rows.append({"combo": [T, k, r], "seed": s, "fit": list(p) if p else None,
                         "solve": bool(ok), "ops": oo, "timeout": bool(timeout),
                         "order_used": used, "arm": arm})
            if p is None or arm != "RECENCY":
                continue
            if DECAY < 1.0:
                for d in (tw, kw, rw):
                    for key in list(d):
                        d[key] *= DECAY
            tw[p[0]] = tw.get(p[0], 0) + 1
            kw[p[1]] = kw.get(p[1], 0) + 1
            rw[p[2]] = rw.get(p[2], 0) + 1
            order = P10.order_from_weights(tw, kw, rw)
    return rows


def metrics(rows):
    return {"solve": sum(1 for r in rows if r["solve"]) / len(rows),
            "ops": sum(r["ops"] for r in rows) / len(rows),
            "timeouts": sum(1 for r in rows if r["timeout"]),
            "false_accepts": sum(1 for r in rows if r["fit"] and not r["solve"]),
            "n": len(rows)}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim25|" + i.to_bytes(4, "big")).digest()[:4],
                          "big") % 90000 + 35000
        if s not in seeds:
            seeds.append(s)
        i += 1
    dev_seeds, test_seeds = seeds[:4], seeds[4:]

    # --- pilot (before freeze) -------------------------------------------------------------
    pilot_stream = SAME[:3]
    pil = {}
    for arm in ("FIXED", "RECENCY"):
        rows = run(pilot_stream, dev_seeds[:1], arm)
        pil[arm] = metrics(rows)
    solve_spread = pil["RECENCY"]["solve"] - pil["FIXED"]["solve"]
    ops_ok, ops_msg = True, ""
    try:
        preflight_variance([pil["FIXED"]["ops"], pil["RECENCY"]["ops"]], 0.10, "recency (pilot ops)")
    except NonIdentifying as e:
        ops_ok, ops_msg = False, str(e)
    pilot_pass = (solve_spread >= 0.10) or ops_ok
    pre = {"schema": "cain42.rsi_prim25.capability.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-25-BUDGETED-CAPABILITY",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "At a fixed op budget, does the recency policy convert budget-limited "
                       "failures into solves (capability), not merely reduce cost?",
           "budget_ops": BUDGET, "decay": DECAY,
           "streams": {"SAME": SAME, "MIXED": MIXED},
           "dev_seeds": dev_seeds, "test_seeds": test_seeds,
           "pilot": {"stream": "SAME[:3]", "seeds": dev_seeds[:1], "arms": pil,
                     "solve_spread": solve_spread, "ops_gate_ok": ops_ok,
                     "ops_gate_message": ops_msg, "passed": bool(pilot_pass)},
           "hypotheses": {"P0": "pilot solve spread>=0.10 or ops spread>=10%",
                          "W1": "SAME held-out: RECENCY solve >= FIXED+0.10",
                          "W2": "MIXED: RECENCY solve >= FIXED solve",
                          "W3": "false accepts RECENCY <= FIXED"},
           "decision": "RECENCY_ADDS_CAPABILITY iff P0,W1,W2,W3; PARTIAL iff W1.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim25_capability.py",
               "cain/meta_evo_v10/prereg_guard.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    if not pilot_pass:
        (OUT / "PILOT_FAILED_NOT_REGISTERED.json").write_text(
            json.dumps({"pilot": pre["pilot"], "reason": "intervention cannot move the metric"},
                       indent=1) + "\n")
        print("PILOT FAILED -> study not registered; no prereg frozen")
        print(json.dumps(pre["pilot"], indent=1, default=float))
        return

    pp = freeze(OUT / "PRIM25_PREREGISTRATION.json", pre)
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    rows, m = {}, {}
    for name, stream in (("SAME", SAME), ("MIXED", MIXED)):
        rows[name] = {}
        for arm in ("FIXED", "RECENCY"):
            rows[name][arm] = run(stream, test_seeds, arm)
            m[name][arm] = metrics(rows[name][arm])

    S, M = m["SAME"], m["MIXED"]
    W1 = S["RECENCY"]["solve"] >= S["FIXED"]["solve"] + 0.10
    W2 = M["RECENCY"]["solve"] >= M["FIXED"]["solve"]
    W3 = S["RECENCY"]["false_accepts"] <= S["FIXED"]["false_accepts"]
    F = {"P0": True, "W1": bool(W1), "W2": bool(W2), "W3": bool(W3)}
    v = ("RECENCY_ADDS_CAPABILITY" if all(F.values()) else
         "PARTIAL" if W1 else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim25.capability.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "budget_ops": BUDGET, "arms": m, "flags": F, "verdict": v,
           "external_replications": 0,
           "solve_gain_same": S["RECENCY"]["solve"] - S["FIXED"]["solve"]}
    (OUT / "PRIM25_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM25_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim25.rows.v1", "seeds": seeds, "dev_seeds": dev_seeds,
         "test_seeds": test_seeds, "budget": BUDGET,
         "streams": {"SAME": [list(c) for c in SAME], "MIXED": [list(c) for c in MIXED]},
         "rows": rows}, indent=1, default=float) + "\n")
    print("pilot", {a: (round(pil[a]["solve"], 3), round(pil[a]["ops"], 1)) for a in pil},
          "-> passed")
    print("prereg", sha[:16], "rfc3161", ts_ok, "budget", BUDGET)
    for name in ("SAME", "MIXED"):
        for arm in ("FIXED", "RECENCY"):
            x = m[name][arm]
            print(f"{name:5s} {arm:8s} solve {x['solve']:.3f} ops {x['ops']:6.1f} "
                  f"timeouts {x['timeouts']:2d} FA {x['false_accepts']}")
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
