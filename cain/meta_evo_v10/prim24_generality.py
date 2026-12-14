"""RSI-PRIM-24 — does recency ranking generalize to a structurally different search space?

PRIM-17..23 characterised recency inside the G1 fitter (23 T x 12 k x 11 reducers, exhaustive with
early break). The remaining question is whether it is a *general search principle* or a property of
that grid.

Out-of-family space: basis invention (HO-32). 57 candidate terms (6 base, 6 squares, 15 products,
30 guarded ratios), greedy forward selection by least-squares residual, max 4 terms, hard 600-op
budget. Nothing here is (T, k, reducer): candidates are functions, the signal is residual error, and
the budget truncates the search rather than the search being exhaustive.

Mechanism under test: order the candidate list by recency of last *selection* into a successful fit.
Precondition test (the point of the design): recency can only help when the same basis terms recur
across tasks, so it is tested on two stream shapes:

  GROUPED      the four spec families in blocks (same terms recur consecutively)
  INTERLEAVED  specs round-robin (terms rarely recur consecutively)

Arms: FIXED (candidate order as declared), RECENCY (order by selection recency), RANDOM (control).

Preregistered:
  P0' IDENTIFYING  fewer than 50% of FIXED tasks hit the op cap (else NON_IDENTIFYING)
  U1 GAIN        GROUPED: RECENCY solve >= FIXED solve and ops <=0.90*FIXED
  U2 SPECIFICITY INTERLEAVED: RECENCY ops >=0.95*FIXED (no gain where terms do not recur)
  U3 SAFETY      solve not lower in either stream
Decision: RECENCY_GENERALIZES iff U1,U2,U3; RECENCY_UNSPECIFIC if U1 and not U2;
NOT_SUPPORTED otherwise.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import sys
import time

import numpy as np

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10.basis_invention import CANDS  # noqa: E402
from cain.meta_evo_v10.ho32_basis_eval import SPECS  # noqa: E402
from cain.meta_evo_v10.prereg_guard import freeze  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM24_GENERALITY_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
LIMIT = 1500
MAX_TERMS = 4
N_SEEDS = 8
DECAY = 0.25


def _div(a, b):
    return a // b if b else 0


def build(spec, seed):
    r1 = random.Random(f"bi|tr|{spec['id']}|{seed}")
    r2 = random.Random(f"bi|te|{spec['id']}|{seed}")
    r3 = random.Random(f"bi|HI|{spec['id']}|{seed + 321}")
    g = lambda r, n: [[r.randint(-9, 9) for _ in range(r.randint(8, 16))] for _ in range(n)]
    tr, te, hi = g(r1, 6), g(r2, 6), g(r3, 8)
    adv = [[0, 0, 0, 0], [1, 2, 3, 4, 5, 6], [6, 5, 4, 3, 2, 1], [2, 2, 2, 3, 3, 1, 1, 1],
           [-9, 9, -9, 9], [0, 1, 4, 9, 16], [7] * 9, [-1, 3, -5, 7, -9, 11]]
    fn = spec["fn"]
    return {"task_id": spec["id"], "train": [(x, fn(x)) for x in tr],
            "adv": [(x, fn(x)) for x in adv], "test": [(x, fn(x)) for x in te],
            "hidden_eval": [(x, fn(x)) for x in hi]}


class Orderer:
    def __init__(self, arm, bb):
        self.arm = arm
        self.bb = bb
        self.w = [0.0] * len(CANDS)
        self.t = 0

    def order(self, n):
        self.t += 1
        if self.arm == "FIXED":
            return list(range(n))
        if self.arm == "RANDOM":
            sd = int.from_bytes(hashlib.sha256(self.bb + b"|p24|" +
                                               str(self.t).encode()).digest()[:8], "big")
            o = list(range(n))
            random.Random(sd).shuffle(o)
            return o
        return sorted(range(n), key=lambda i: (-self.w[i], i))

    def update(self, selected):
        if self.arm != "RECENCY":
            return
        for i in range(len(self.w)):
            self.w[i] *= DECAY
        for i in selected:
            self.w[i] += 1.0


def attempt_ordered(full_task, orderer):
    """Greedy basis selection with a supplied candidate order (mirrors attempt_with_basis)."""
    task = {k: v for k, v in full_task.items() if k != "hidden_eval"}
    visible = list(task["train"]) + list(task["adv"]) + list(task["test"])
    y = np.array([yy for _, yy in visible], dtype=float)
    ops = 0
    selected, best_coef = [], None
    order = orderer.order(len(CANDS))
    remaining = list(order)
    head = list(order[:8])
    for _ in range(MAX_TERMS):
        best = None
        for idx in remaining:
            cols = selected + [idx]
            X = np.array([[CANDS[k][1](x) for k in cols] for x, _ in visible], dtype=float)
            ops += len(visible)
            if ops >= LIMIT:
                break
            try:
                coef, *_ = np.linalg.lstsq(X, y, rcond=None)
            except Exception:
                continue
            ci = np.rint(coef).astype(int)
            pred = np.rint(X @ ci).astype(int)
            err = int(np.abs(pred - y).sum())
            if best is None or err < best[0] or (err == best[0] and
                                                 len(str(CANDS[idx][0])) < len(str(CANDS[best[1]][0]))):
                best = (err, idx, ci, cols)
        if best is None:
            break
        err, idx, ci, cols = best
        selected = cols
        remaining = [k for k in remaining if k not in selected]
        best_coef = ci
        if err == 0:
            break
        if ops >= LIMIT:
            break
    if best_coef is None or not selected:
        return {"solved": False, "ops": ops, "selected": selected, "head": head, "fp": 0}
    terms = [(CANDS[k][1], int(c)) for k, c in zip(selected, best_coef) if int(c) != 0]
    if not terms:
        return {"solved": False, "ops": ops, "selected": selected, "head": head, "fp": 0}
    fn = lambda x, _t=terms: int(sum(c * f(x) for f, c in _t))
    for x, yy in visible:
        ops += 1
        try:
            if fn(x) != yy:
                return {"solved": False, "ops": ops, "selected": selected, "head": head, "fp": 0}
        except Exception:
            return {"solved": False, "ops": ops, "selected": selected, "head": head, "fp": 0}
    hid = full_task["hidden_eval"]
    ok = all(fn(x) == yy for x, yy in hid)
    return {"solved": bool(ok), "ops": ops, "selected": selected, "head": head,
            "fp": 0 if ok else 1}


def run_stream(tasks, orderer):
    rows = []
    for spec_id, seed in tasks:
        spec = next(s for s in SPECS if s["id"] == spec_id)
        t = build(spec, seed)
        r = attempt_ordered(t, orderer)
        orderer.update(r["selected"])
        rows.append({"spec": spec_id, "seed": seed, **r})
    return rows


def metrics(rows):
    return {"solve": sum(1 for r in rows if r["solved"]) / len(rows),
            "ops": sum(r["ops"] for r in rows) / len(rows),
            "fp": sum(r["fp"] for r in rows), "n": len(rows)}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim24|" + i.to_bytes(4, "big")).digest()[:4],
                          "big") % 90000 + 34000
        if s not in seeds:
            seeds.append(s)
        i += 1
    dev_seeds, test_seeds = seeds[:4], seeds[4:]
    ids = [s["id"] for s in SPECS]

    def grouped(ss):
        return [(i_, s) for i_ in ids for s in ss]

    def interleaved(ss):
        return [(i_, s) for s in ss for i_ in ids]

    pre = {"schema": "cain42.rsi_prim24.generality.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-24-RECENCY-GENERALITY", "attempt": 2,
           "supersedes_invalid_attempt": {
               "sha256": hashlib.sha256(
                   (OUT / "ATTEMPT1_INVALID" / "PRIM24_PREREGISTRATION.json").read_bytes()
               ).hexdigest(),
               "defect": "op cap 600 pinned ops to the cap (30 of 57 candidates attempted), so the "
                         "U1 ops ratio was invariant and unpassable"},
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Is recency ranking a general search principle or a property of the G1 "
                       "exhaustive grid?",
           "space": {"candidates": len(CANDS), "max_terms": MAX_TERMS, "op_limit": LIMIT,
                     "specs": ids},
           "streams": {"GROUPED": "spec blocks", "INTERLEAVED": "spec round-robin"},
           "decay": DECAY, "dev_seeds": dev_seeds, "test_seeds": test_seeds,
           "hypotheses": {"P0": "FIXED cap-hit fraction <0.50",
                          "U1": "GROUPED RECENCY solve>=FIXED and ops<=0.90*FIXED",
                          "U2": "INTERLEAVED RECENCY ops>=0.95*FIXED",
                          "U3": "solve not lower in either stream"},
           "decision": "NON_IDENTIFYING if not P0; else RECENCY_GENERALIZES iff U1,U2,U3; "
                       "RECENCY_UNSPECIFIC if U1 and not U2; NOT_SUPPORTED otherwise.",
           "prediction": "recency helps only when terms recur (GROUPED), and is neutral "
                         "interleaved; a gain in both would be unexplained by the mechanism.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim24_generality.py",
               "cain/meta_evo_v10/basis_invention.py",
               "cain/meta_evo_v10/ho32_basis_eval.py",
               "cain/meta_evo_v10/prereg_guard.py")}}
    pp = freeze(OUT / "PRIM24_PREREGISTRATION.json", pre)
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    rows, m = {}, {}
    for stream, fn in (("GROUPED", grouped), ("INTERLEAVED", interleaved)):
        rows[stream] = {}
        for arm in ("FIXED", "RECENCY", "RANDOM"):
            rows[stream][arm] = run_stream(fn(test_seeds), Orderer(arm, bb))
            m[stream] = m.get(stream, {})
            m[stream][arm] = metrics(rows[stream][arm])

    G, I = m["GROUPED"], m["INTERLEAVED"]
    cap_hits = sum(1 for r in rows["GROUPED"]["FIXED"] if r["ops"] >= LIMIT)
    P0 = (cap_hits / len(rows["GROUPED"]["FIXED"])) < 0.50
    U1 = G["RECENCY"]["solve"] >= G["FIXED"]["solve"] and G["RECENCY"]["ops"] <= 0.90 * G["FIXED"]["ops"]
    U2 = I["RECENCY"]["ops"] >= 0.95 * I["FIXED"]["ops"]
    U3 = (G["RECENCY"]["solve"] >= G["FIXED"]["solve"] and
          I["RECENCY"]["solve"] >= I["FIXED"]["solve"])
    F = {"P0": bool(P0), "U1": bool(U1 and P0), "U2": bool(U2 and P0),
         "U3": bool(U3 and P0)}
    v = ("NON_IDENTIFYING" if not P0 else
         "RECENCY_GENERALIZES" if all(F.values()) else
         "RECENCY_UNSPECIFIC" if U1 else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim24.generality.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "arms": m, "cap_hit_fraction": cap_hits / len(rows["GROUPED"]["FIXED"]),
           "flags": F, "verdict": v, "external_replications": 0,
           "ratios": {"grouped_rec_over_fixed": G["RECENCY"]["ops"] / G["FIXED"]["ops"],
                      "inter_rec_over_fixed": I["RECENCY"]["ops"] / I["FIXED"]["ops"],
                      "grouped_random_over_fixed": G["RANDOM"]["ops"] / G["FIXED"]["ops"]}}
    (OUT / "PRIM24_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM24_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim24.rows.v1", "seeds": seeds, "dev_seeds": dev_seeds,
         "test_seeds": test_seeds, "rows": rows}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok)
    for stream in ("GROUPED", "INTERLEAVED"):
        for arm in ("FIXED", "RECENCY", "RANDOM"):
            x = m[stream][arm]
            print(f"{stream:11s} {arm:8s} solve {x['solve']:.3f} ops {x['ops']:7.1f} "
                  f"fp {x['fp']}")
    print("ratios", {k: round(x, 3) for k, x in res["ratios"].items()})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
