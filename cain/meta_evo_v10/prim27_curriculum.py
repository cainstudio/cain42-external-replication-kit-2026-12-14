"""RSI-PRIM-27 — the capability window: warm-up on cheap tasks, then solve ones the budget forbids.

PRIM-25 and PRIM-26 both refused their pilot gates, and the reason is now clear and structural:

  * at 300 ops on a 31-example task the cold search never reaches the true T, so neither success
    nor partial credit carries any signal (PRIM-26 pilot: 0/16 in all arms);
  * at a budget large enough to reach it, the default order also succeeds, so there is no spread.

On a homogeneous stream, recency therefore has **no capability window**: it changes the cost of
tasks that are reachable, never the set of reachable tasks. That is consistent with PRIM-22's null
on decision quality.

The window should exist when the stream itself supplies cheap warm-up. Curriculum design:

  EASY phase   6 examples per task ("short" tasks); cold cost fits inside the budget
  HARD phase   40 examples per task; cold cost exceeds the budget, warm cost does not

A fixed order pays the cold cost on every hard task and fails; a learner that warmed on the easy
phase reaches hard tasks within budget. This is the deployment shape too: cheap traffic first, then
expensive traffic.

Arms (same budget 150 ops per task):
  FIXED     default order, no learning
  RECENCY   update only on full success (recency policy)
  PARTIAL   update on success else on the most advanced candidate reached (PRIM-26 mechanism)

Pilot gate (before freeze; the study is not registered if it fails):
  P0  EASY-phase solve >=0.80 for FIXED  (the budget really is adequate there)
      and HARD-phase spread (best arm - FIXED) >=0.10

Preregistered:
  C1 WINDOW      HARD held-out: RECENCY solve >= FIXED solve + 0.10
  C2 NO_LOSS     EASY held-out: RECENCY solve >= FIXED solve - 0.05
  C3 SAFETY      false accepts: RECENCY <= FIXED
  C4 PARTIAL     PARTIAL hard-phase solve >= RECENCY hard-phase solve (mechanism comparison)
Decision: CURRICULUM_CAPABILITY iff P0,C1,C2,C3; PARTIAL iff C1.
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
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402
from cain.meta_evo_v10 import prim10_online_order as P10  # noqa: E402
from cain.meta_evo_v10.prereg_guard import freeze  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM27_CURRICULUM_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
RED = P8.RED
SAME = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
MIXED = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("max", "last")]
BUDGET = 150
DECAY = 0.25
N_SEEDS = 8
N_EASY = 6
N_HARD = 40


def build_n(T, k, red, seed, nvis):
    """Same range-fit task as inv4_range, with a controllable number of visible examples."""
    rng = random.Random(f"prim27|{T}|{k}|{red}|{seed}|{nvis}")
    gen = lambda n: [[rng.randint(-9, 9) for _ in range(rng.randint(3, 30))] for _ in range(n)]
    tr, te = gen(nvis // 2), gen(nvis - nvis // 2)
    adv = [[1, 2, 3, 4], [0] * 6, [3, -3, 3, -3, 3, -3],
           [rng.randint(-9, 9) for _ in range(max(1, T - 1))],
           [rng.randint(-9, 9) for _ in range(T)],
           [rng.randint(-9, 9) for _ in range(T + 1)]]
    hi = gen(16)
    rf = RED[red]
    fn = lambda x: rf([k * v for v in x]) if len(x) >= T else rf(x)
    return {"train": [(x, fn(x)) for x in tr], "adv": [(x, fn(x)) for x in adv],
            "test": [(x, fn(x)) for x in te], "hidden_eval": [(x, fn(x)) for x in hi]}


def fit_budget(t, Tord, Kord, Redord, budget):
    chk = t["train"] + t["adv"] + t["test"]
    ops = 0
    best_credit = None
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
                if ops > budget:
                    return None, ops, True, best_credit
                if rf(x) != y:
                    ok = False
                    break
            if not ok:
                continue
            best_credit = (T, rn, None)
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
                if progressed:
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
    rf = RED[rn]
    fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
    hid = t["hidden_eval"]
    return bool(all(fn(x) == y for x, y in hid)), ops + len(hid)


def stream(n_easy=N_EASY):
    return [("EASY", c) for c in SAME] * 1 + [("EASY", c) for c in SAME[:n_easy - len(SAME)]]


def make_stream(combos, n_easy_tasks=8):
    easy = [(("EASY", combos[i % len(combos)])) for i in range(n_easy_tasks)]
    hard = [(("HARD", combos[i % len(combos)])) for i in range(16)]
    return easy + hard


def run(tasks, seeds, arm, budget=BUDGET):
    tw, kw, rw = {}, {}, {}
    order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
    rows = []
    for (phase, (T, k, r)) in tasks:
        nvis = N_EASY if phase == "EASY" else N_HARD
        for s in seeds:
            t = build_n(T, k, r, (s * 4 + nvis) % 100000, nvis)
            p, ops, timeout, credit = fit_budget(t, order[0], order[1], order[2], budget)
            ok, oo = score(t, p, ops)
            rows.append({"phase": phase, "combo": [T, k, r], "seed": s,
                         "fit": list(p) if p else None, "solve": bool(ok), "ops": oo,
                         "timeout": bool(timeout), "nvis": nvis, "arm": arm})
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


def metrics(rows, phase=None):
    rr = [r for r in rows if phase is None or r["phase"] == phase]
    return {"solve": sum(1 for r in rr if r["solve"]) / len(rr),
            "ops": sum(r["ops"] for r in rr) / len(rr),
            "timeouts": sum(1 for r in rr if r["timeout"]),
            "false_accepts": sum(1 for r in rr if r["fit"] and not r["solve"]),
            "n": len(rr)}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim27|" + i.to_bytes(4, "big")).digest()[:4],
                          "big") % 90000 + 37000
        if s not in seeds:
            seeds.append(s)
        i += 1
    dev_seeds, test_seeds = seeds[:4], seeds[4:]
    tasks = make_stream(SAME)

    pilot = {a: run(tasks, dev_seeds[:2], a) for a in ("FIXED", "RECENCY", "PARTIAL")}
    pil = {a: {"easy": metrics(pilot[a], "EASY"), "hard": metrics(pilot[a], "HARD")}
           for a in pilot}
    hard_spread = max(pil[a]["hard"]["solve"] for a in pil) - pil["FIXED"]["hard"]["solve"]
    pilot_pass = pil["FIXED"]["easy"]["solve"] >= 0.80 and hard_spread >= 0.10
    pilot_rec = {"arms": pil, "hard_spread": hard_spread, "passed": bool(pilot_pass)}
    (OUT / "PILOT.json").write_text(json.dumps(pilot_rec, indent=1, default=float) + "\n")
    if not pilot_pass:
        (OUT / "PILOT_FAILED_NOT_REGISTERED.json").write_text(
            json.dumps(pilot_rec, indent=1, default=float) + "\n")
        print("PILOT FAILED -> not registered")
        for a in pil:
            print(a, "easy", round(pil[a]["easy"]["solve"], 3), pil[a]["easy"]["ops"],
                  "hard", round(pil[a]["hard"]["solve"], 3), pil[a]["hard"]["ops"])
        return

    pre = {"schema": "cain42.rsi_prim27.curriculum.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-27-CURRICULUM-CAPABILITY",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does warm-up on cheap tasks let the recency policy solve expensive tasks "
                       "that a fixed order cannot reach within budget?",
           "budget_ops": BUDGET, "decay": DECAY, "n_easy": N_EASY, "n_hard": N_HARD,
           "stream": [{"phase": p, "combo": list(c)} for p, c in tasks],
           "dev_seeds": dev_seeds, "test_seeds": test_seeds, "pilot": pilot_rec,
           "hypotheses": {"P0": "FIXED easy solve>=0.80 and hard spread>=0.10",
                          "C1": "HARD: RECENCY solve >= FIXED+0.10",
                          "C2": "EASY: RECENCY solve >= FIXED-0.05",
                          "C3": "false accepts RECENCY <= FIXED",
                          "C4": "PARTIAL hard solve >= RECENCY hard solve"},
           "decision": "CURRICULUM_CAPABILITY iff P0,C1,C2,C3; PARTIAL iff C1.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim27_curriculum.py",
               "cain/meta_evo_v10/prereg_guard.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py")}}
    pp = freeze(OUT / "PRIM27_PREREGISTRATION.json", pre)
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    rows, m = {}, {}
    for name, combos in (("SAME", SAME), ("MIXED", MIXED)):
        rows[name] = {}
        for arm in ("FIXED", "RECENCY", "PARTIAL"):
            rows[name][arm] = run(make_stream(combos), test_seeds, arm)
            m[name][arm] = {"easy": metrics(rows[name][arm], "EASY"),
                            "hard": metrics(rows[name][arm], "HARD")}

    S, M = m["SAME"], m["MIXED"]
    C1 = S["RECENCY"]["hard"]["solve"] >= S["FIXED"]["hard"]["solve"] + 0.10
    C2 = S["RECENCY"]["easy"]["solve"] >= S["FIXED"]["easy"]["solve"] - 0.05
    C3 = S["RECENCY"]["hard"]["false_accepts"] <= S["FIXED"]["hard"]["false_accepts"]
    C4 = M["PARTIAL"]["hard"]["solve"] >= M["RECENCY"]["hard"]["solve"]
    F = {"P0": True, "C1": bool(C1), "C2": bool(C2), "C3": bool(C3), "C4": bool(C4)}
    v = ("CURRICULUM_CAPABILITY" if (C1 and C2 and C3) else
         "PARTIAL" if C1 else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim27.curriculum.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "budget_ops": BUDGET, "arms": m, "flags": F, "verdict": v,
           "external_replications": 0}
    (OUT / "PRIM27_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM27_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim27.rows.v1", "seeds": seeds, "dev_seeds": dev_seeds,
         "test_seeds": test_seeds, "budget": BUDGET, "decay": DECAY,
         "n_easy": N_EASY, "n_hard": N_HARD,
         "streams": {"SAME": [{"phase": p, "combo": list(c)} for p, c in make_stream(SAME)],
                     "MIXED": [{"phase": p, "combo": list(c)} for p, c in make_stream(MIXED)]},
         "rows": rows}, indent=1, default=float) + "\n")
    print("pilot", {a: (round(pil[a]["easy"]["solve"], 3), round(pil[a]["hard"]["solve"], 3))
                    for a in pil}, "-> passed")
    print("prereg", sha[:16], "rfc3161", ts_ok, "budget", BUDGET)
    for name in ("SAME", "MIXED"):
        for arm in ("FIXED", "RECENCY", "PARTIAL"):
            e, h = m[name][arm]["easy"], m[name][arm]["hard"]
            print(f"{name:5s} {arm:8s} easy {e['solve']:.3f} @{e['ops']:5.1f} | "
                  f"hard {h['solve']:.3f} @{h['ops']:5.1f} timeouts {h['timeouts']:2d} "
                  f"FA {h['false_accepts']}")
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
