"""RSI-PRIM-18 — can the fitter exploit sequential structure, or only recency?

PRIM-17 collapsed the forgetting line to one policy: rank components by recency of last
successful use (~60-69 ops vs ~450-500 for a static order). But the streams are constructed and
periodic (combos repeat with period 8), and an oracle that knows the next combo would cost a few
ops. The 60-vs-2 gap says the current policy does not exploit structure at all.

This study asks whether online structure detection beats recency, and it is designed so that
benchmark-fitting cannot masquerade as structure learning:

  arms
    RECENCY     d=0.25 recency ranking (PRIM-17's identified policy)
    PERIOD      detect a repeating suffix of the fitted (T,k,red) sequence, predict the next
                combo from it, and put the predicted components at the head of the order
    ORACLE      the true next combo (upper bound, not deployable)
    DEFAULT     static order

  streams
    PERIODIC    combos cycle with period 8 (X 48 | Y 48)
    SHUFFLED    the same 96 combos in a beacon-shuffled order (periodicity destroyed)

Preregistered:
  J1 PERIODIC_GAIN  PERIOD <=0.50*RECENCY on periodic held-out streams
  J2 CONTROL         on shuffled streams PERIOD >=0.90*RECENCY (no advantage when structure is gone)
  J3 BOUND           ORACLE <= PERIOD + 5% on periodic streams (sanity: oracle still best)
  J4a SAFETY         solve >=0.99 in every arm
  J4b NO_HARM        visible_only(PERIOD) <= visible_only(RECENCY) on periodic streams
Decision: STRUCTURE_EXPLOITATION_SUPPORTED iff J1,J2,J3,J4a,J4b; PARTIAL iff J1,J2.
Attempt 1 was invalid (history counted per fit, so the period in fit units was 16 > MAXP=8 and
PERIOD silently equalled RECENCY; ORACLE targeted j+1 instead of j). See ATTEMPT1_INVALID/.
The control is the point: winning on both stream types means fitting the benchmark, and the
structure claim is then rejected regardless of how good the periodic number looks.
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

OUT = REPO / "CAIN42_RSI_PRIM18_STRUCTURE_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
X = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
Y = [(T, k, r) for T in (9, 22) for k in (5, -5) for r in ("max", "last")]
N = 96
REPS = 2
DECAY = 0.25
MAXP = 8


def cycle(xs, n):
    return [xs[i % len(xs)] for i in range(n)]


def periodic_stream():
    return cycle(X, 48) + cycle(Y, 48)


def shuffled_stream(bb):
    st = periodic_stream()
    rng = random.Random(int.from_bytes(hashlib.sha256(bb + b"|prim18shuffle|").digest()[:8], "big"))
    rng.shuffle(st)
    return st


def draw_seeds(bb, tag, n):
    out, i = [], 0
    while len(out) < n:
        h = int.from_bytes(hashlib.sha256(bb + b"|prim18|" + tag.encode() +
                                          b"|" + str(i).encode()).digest()[:4], "big")
        h = h % 90000 + 27000
        if h not in out:
            out.append(h)
        i += 1
    return out


def spos_for(bb, tag, n):
    reps = [draw_seeds(bb, f"{tag}r{r}", n) for r in range(REPS)]
    return [[reps[r][j] for r in range(REPS)] for j in range(n)]


def prepend(order, t, k, red):
    T = [t] + [v for v in order[0] if v != t]
    K = [k] + [v for v in order[1] if v != k]
    R = [red] + [v for v in order[2] if v != red]
    return T, K, R


def predict_period(history, maxp=MAXP):
    """Return the next combo implied by the longest confirmed repetition, else None."""
    for p in range(maxp, 0, -1):
        if len(history) >= 2 * p and history[-p:] == history[-2 * p:-p]:
            return history[-p]
    return None


def run(stream, spos, arm):
    tw, kw, rw = {}, {}, {}
    order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
    history = []
    rows = []
    for j, (T, k, r) in enumerate(stream):
        base = order
        if arm == "PERIOD":
            pred = predict_period(history)
            if pred is not None:
                base = prepend(order, *pred)
        elif arm == "ORACLE":
            base = prepend(order, T, k, r)
        last_fit = None
        for s in spos[j]:
            t, _ = I4.build(T, k, r, s)
            used = [list(base[0][:4]), list(base[1][:4]), list(base[2][:3])]
            p, ops = P8.fit_order(t, base[0], base[1], base[2])
            ok, oo = P8.score(t, p, ops)
            rows.append({"pos": j, "combo": [T, k, r], "seed": s,
                         "fit": list(p) if p else None, "solve": bool(ok), "ops": oo,
                         "order_used": used, "arm": arm})
            if p is None:
                continue
            if arm == "DEFAULT":
                continue
            if DECAY < 1.0:
                for d in (tw, kw, rw):
                    for key in list(d):
                        d[key] *= DECAY
            tw[p[0]] = tw.get(p[0], 0) + 1
            kw[p[1]] = kw.get(p[1], 0) + 1
            rw[p[2]] = rw.get(p[2], 0) + 1
            order = P10.order_from_weights(tw, kw, rw)
            last_fit = tuple(p)
        if last_fit is not None and arm != "DEFAULT":
            history.append(last_fit)  # one entry per stream position
    return rows


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def metrics(rows):
    return {"ops": mean([r["ops"] for r in rows]),
            "ops_last24": mean([r["ops"] for r in rows if r["pos"] >= N - 12]),
            "solve": sum(1 for r in rows if r["solve"]) / len(rows),
            "visible_only": sum(1 for r in rows if r["fit"] and not r["solve"])}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    per = periodic_stream()
    shf = shuffled_stream(bb)
    dev_sp = spos_for(bb, "dev", N)
    test_sp = spos_for(bb, "test", N)

    # dev is used only to freeze the protocol (no hyperparameter is selected here)
    dev = {a: metrics(run(per, dev_sp, a)) for a in ("RECENCY", "PERIOD", "ORACLE", "DEFAULT")}
    pre = {"schema": "cain42.rsi_prim18.structure.preregistration.v2",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-18-STRUCTURE-EXPLOITATION", "attempt": 2,
           "supersedes_invalid_attempt": {
               "sha256": hashlib.sha256(
                   (OUT / "ATTEMPT1_INVALID" / "PRIM18_PREREGISTRATION.json").read_bytes()
               ).hexdigest(),
               "defect": "history appended per fit (period 16 fits) while MAXP=8, so PERIOD "
                         "degenerated to RECENCY; ORACLE targeted position j+1 not j"},
           "history_unit": "one entry per stream position",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Can the fitter exploit sequential task structure online, or is recency "
                       "ranking the whole mechanism?",
           "families": {"X": X, "Y": Y}, "stream_length": N, "reps": REPS,
           "decay_for_recency": DECAY, "max_period": MAXP,
           "periodic_stream": [list(c) for c in per],
           "shuffled_stream": [list(c) for c in shf],
           "dev_metrics_periodic": dev, "dev_seeds": dev_sp, "test_seeds": test_sp,
           "hypotheses": {"J1": "PERIOD <=0.50*RECENCY on periodic held-out",
                          "J2": "PERIOD >=0.90*RECENCY on shuffled (control)",
                          "J3": "ORACLE <=1.05*PERIOD on periodic",
                          "J4a": "solve>=0.99 in every arm",
                          "J4b": "visible_only(PERIOD)<=visible_only(RECENCY) on periodic"},
           "decision": "STRUCTURE_EXPLOITATION_SUPPORTED iff J1,J2,J3,J4a,J4b; "
                       "PARTIAL iff J1,J2.",
           "prediction": "PERIOD nearly matches ORACLE on periodic streams and gives no advantage "
                         "on shuffled streams; if it wins on both it is fitting the benchmark.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim18_structure.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM18_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    rows, m = {}, {}
    for kind, st in (("periodic", per), ("shuffled", shf)):
        rows[kind] = {a: run(st, test_sp, a) for a in ("RECENCY", "PERIOD", "ORACLE", "DEFAULT")}
        m[kind] = {a: metrics(r) for a, r in rows[kind].items()}

    P, S = m["periodic"], m["shuffled"]
    J1 = P["PERIOD"]["ops"] <= 0.50 * P["RECENCY"]["ops"]
    J2 = S["PERIOD"]["ops"] >= 0.90 * S["RECENCY"]["ops"]
    J3 = P["ORACLE"]["ops"] <= 1.05 * P["PERIOD"]["ops"]
    J4a = all(m[k][a]["solve"] >= 0.99 for k in m for a in m[k])
    J4b = P["PERIOD"]["visible_only"] <= P["RECENCY"]["visible_only"]
    F = {"J1": bool(J1), "J2": bool(J2), "J3": bool(J3), "J4a": bool(J4a), "J4b": bool(J4b)}
    v = ("STRUCTURE_EXPLOITATION_SUPPORTED" if all(F.values()) else
         "PARTIAL" if (J1 and J2) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim18.structure.v2", "status_line": STATUS,
           "study_id": pre["study_id"], "attempt": 2,
           "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "arms": m, "ratios": {
               "periodic_period_over_recency": P["PERIOD"]["ops"] / P["RECENCY"]["ops"],
               "periodic_period_over_oracle": P["PERIOD"]["ops"] / P["ORACLE"]["ops"],
               "shuffled_period_over_recency": S["PERIOD"]["ops"] / S["RECENCY"]["ops"]},
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM18_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM18_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim18.rows.v1",
         "streams": {"periodic": [list(c) for c in per], "shuffled": [list(c) for c in shf]},
         "seeds": test_sp, "rows": rows}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok)
    for k in ("periodic", "shuffled"):
        print(k, {a: round(m[k][a]["ops"], 1) for a in m[k]},
              "solve", {a: round(m[k][a]["solve"], 3) for a in m[k]})
    print("ratios", {k: round(v_, 3) for k, v_ in res["ratios"].items()})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
