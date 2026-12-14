"""RSI-PRIM-26 — partial-credit recency: bootstrapping learning when the budget forbids success.

PRIM-25's pilot failed its own identifying gate and was therefore never registered. The cause is
structural, not statistical: at a 300-op budget the cold default order costs ~490 ops, so **no task
succeeds**, recency receives no updates, and both arms time out on everything. Full-success recency
has a cold-start deadlock: it needs successes to learn an order that produces successes.

This study tests the fix the failure implies. When a task times out, the search has still *examined*
candidates: some passed the short-example check (and possibly part of the long-example check) before
the budget ran out. That partial progress identifies likely components even with no success. Credit
them.

Arms (same stream, same budget 300, same seed set):
  FIXED     default order, no learning
  RECENCY   updates only on full success (the PRIM-17 policy; cannot bootstrap here)
  PARTIAL   updates from the most advanced candidate reached before timeout
            (T and reducer always; k only when the long-example check was reached)

Pilot gate (before freeze; if it fails, the study is not registered):
  P0  PARTIAL solve - FIXED solve >= 0.10 on a 16-task pilot (SAME family, 2 dev seeds)

Preregistered:
  C1 BOOTSTRAP  held-out SAME: PARTIAL solve >= FIXED solve + 0.10
  C2 MECHANISM  PARTIAL solve > RECENCY solve (the gain comes from partial credit, not just recency)
  C3 SAFETY     false accepts: PARTIAL <= FIXED
  C4 TRANSFER   MIXED stream: PARTIAL solve >= FIXED solve (no regression out of family)
Decision: PARTIAL_CREDIT_BOOTSTRAPS iff P0,C1,C2,C3; PARTIAL iff C1.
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
from cain.meta_evo_v10.prereg_guard import freeze  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM26_PARTIAL_CREDIT_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
SAME = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
MIXED = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("max", "last")]
BUDGET = 300
DECAY = 0.25
N_SEEDS = 8


def fit_budget(t, Tord, Kord, Redord, budget):
    """Budget-limited search that also reports the most advanced candidate it reached."""
    chk = t["train"] + t["adv"] + t["test"]
    ops = 0
    credit = None
    best_credit = None
    for T in Tord:
        sh = [(x, y) for x, y in chk if len(x) < T]
        lo = [(x, y) for x, y in chk if len(x) >= T]
        if not sh or not lo:
            continue
        for rn in Redord:
            rf = P8.RED[rn]
            ok = True
            passed_sh = 0
            for x, y in sh:
                ops += 1
                if ops > budget:
                    return None, ops, True, best_credit
                if rf(x) != y:
                    ok = False
                    break
                passed_sh += 1
            if not ok:
                continue
            credit = (T, rn, None)
            if passed_sh == len(sh):
                best_credit = credit
            for k in Kord:
                ok2 = True
                progressed = 0
                for x, y in lo:
                    ops += 1
                    if ops > budget:
                        return None, ops, True, best_credit
                    if rf([k * v for v in x]) != y:
                        ok2 = False
                        break
                    progressed += 1
                if progressed > 0:
                    best_credit = (T, rn, k)
                if ok2:
                    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x])
                                                      if len(x) >= _T else _r(x))
                    if all(fn(x) == y for x, y in chk):
                        return (T, k, rn), ops, False, (T, rn, k)
    return None, ops, False, best_credit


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
            p, ops, timeout, credit = fit_budget(t, order[0], order[1], order[2], budget)
            ok, oo = score(t, p, ops)
            rows.append({"combo": [T, k, r], "seed": s, "fit": list(p) if p else None,
                         "solve": bool(ok), "ops": oo, "timeout": bool(timeout),
                         "credit": list(credit) if credit else None,
                         "order_used": used, "arm": arm})
            update = None
            if arm == "RECENCY" and p is not None:
                update = (p[0], p[2], p[1])
            elif arm == "PARTIAL":
                if p is not None:
                    update = (p[0], p[2], p[1])
                elif credit is not None:
                    update = credit
            if update is None:
                continue
            if DECAY < 1.0:
                for d in (tw, kw, rw):
                    for key in list(d):
                        d[key] *= DECAY
            tT, rn, kk = update
            tw[tT] = tw.get(tT, 0) + 1
            rw[rn] = rw.get(rn, 0) + 1
            if kk is not None:
                kw[kk] = kw.get(kk, 0) + 1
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
        s = int.from_bytes(hashlib.sha256(bb + b"|prim26|" + i.to_bytes(4, "big")).digest()[:4],
                          "big") % 90000 + 36000
        if s not in seeds:
            seeds.append(s)
        i += 1
    dev_seeds, test_seeds = seeds[:4], seeds[4:]

    # pilot: 16 tasks (8 combos x 2 dev seeds) with warm-up included, since cold tasks cannot solve
    pilot = {a: metrics(run(SAME, dev_seeds[:2], a)) for a in ("FIXED", "RECENCY", "PARTIAL")}
    spread = pilot["PARTIAL"]["solve"] - pilot["FIXED"]["solve"]
    pilot_pass = spread >= 0.10
    pilot_rec = {"arms": pilot, "spread_partial_minus_fixed": spread,
                 "passed": bool(pilot_pass)}
    (OUT / "PILOT.json").write_text(json.dumps(pilot_rec, indent=1, default=float) + "\n")
    if not pilot_pass:
        (OUT / "PILOT_FAILED_NOT_REGISTERED.json").write_text(
            json.dumps(pilot_rec, indent=1, default=float) + "\n")
        print("PILOT FAILED -> not registered")
        for a in pilot:
            print(a, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in pilot[a].items()})
        return

    pre = {"schema": "cain42.rsi_prim26.partial_credit.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-26-PARTIAL-CREDIT-RECENCY",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Can crediting partial progress on timed-out tasks bootstrap the recency "
                       "policy where full-success updates cannot?",
           "motivation": "PRIM-25's pilot showed a cold-start deadlock: at 300 ops no task "
                         "succeeds, so success-only recency never updates.",
           "budget_ops": BUDGET, "decay": DECAY,
           "streams": {"SAME": SAME, "MIXED": MIXED},
           "dev_seeds": dev_seeds, "test_seeds": test_seeds,
           "pilot": pilot_rec,
           "hypotheses": {"P0": "pilot spread >=0.10",
                          "C1": "SAME: PARTIAL solve >= FIXED+0.10",
                          "C2": "SAME: PARTIAL solve > RECENCY solve",
                          "C3": "false accepts PARTIAL <= FIXED",
                          "C4": "MIXED: PARTIAL solve >= FIXED solve"},
           "decision": "PARTIAL_CREDIT_BOOTSTRAPS iff P0,C1,C2,C3; PARTIAL iff C1.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim26_partial_credit.py",
               "cain/meta_evo_v10/prereg_guard.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = freeze(OUT / "PRIM26_PREREGISTRATION.json", pre)
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    rows, m = {}, {}
    for name, stream in (("SAME", SAME), ("MIXED", MIXED)):
        rows[name] = {}
        for arm in ("FIXED", "RECENCY", "PARTIAL"):
            rows[name][arm] = run(stream, test_seeds, arm)
            m[name][arm] = metrics(rows[name][arm])

    S, M = m["SAME"], m["MIXED"]
    C1 = S["PARTIAL"]["solve"] >= S["FIXED"]["solve"] + 0.10
    C2 = S["PARTIAL"]["solve"] > S["RECENCY"]["solve"]
    C3 = S["PARTIAL"]["false_accepts"] <= S["FIXED"]["false_accepts"]
    C4 = M["PARTIAL"]["solve"] >= M["FIXED"]["solve"]
    F = {"P0": True, "C1": bool(C1), "C2": bool(C2), "C3": bool(C3), "C4": bool(C4)}
    v = ("PARTIAL_CREDIT_BOOTSTRAPS" if (C1 and C2 and C3) else
         "PARTIAL" if C1 else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim26.partial_credit.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "budget_ops": BUDGET, "arms": m, "flags": F, "verdict": v,
           "external_replications": 0}
    (OUT / "PRIM26_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM26_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim26.rows.v1", "seeds": seeds, "dev_seeds": dev_seeds,
         "test_seeds": test_seeds, "budget": BUDGET, "decay": DECAY,
         "streams": {"SAME": [list(c) for c in SAME], "MIXED": [list(c) for c in MIXED]},
         "rows": rows}, indent=1, default=float) + "\n")
    print("pilot", {a: (round(pilot[a]["solve"], 3), round(pilot[a]["ops"], 1)) for a in pilot})
    print("prereg", sha[:16], "rfc3161", ts_ok, "budget", BUDGET)
    for name in ("SAME", "MIXED"):
        for arm in ("FIXED", "RECENCY", "PARTIAL"):
            x = m[name][arm]
            print(f"{name:5s} {arm:8s} solve {x['solve']:.3f} ops {x['ops']:6.1f} "
                  f"timeouts {x['timeouts']:2d} FA {x['false_accepts']}")
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
