"""RSI-V8-GATE-K — does the SO-4 successor's advantage transfer to UNSEEN families?

Why this study
--------------
SO-4 reported that the successor improver (V5+V6) beats the predecessor from identical
empty starts on the 5-family held-out benchmark (P1 +0.2545/+0.3045). That benchmark is
authored by the same team and contains the window/segment families for which V5/V6 were
invented. The V8 mission (Gate K) asks whether the advantage transfers to *unfamiliar*
problem structures. This study tests exactly that with task families that appear in
neither SO-2's discovery set, its probe set, nor its held-out benchmark.

A non-sealed smoke probe (2 seeds, 4 hand-picked unseen tasks, budget 1200) found the
successor solves them at ceiling. At budget 300 the same probe found successor 0.667 vs
predecessor 0.708 on a 12-task mixed set; at 600 they tied at 0.708. The pilot is disclosed
in the preregistration and is not part of the confirmatory evidence.

Frozen design
-------------
Unseen set: a deterministic rule over `D.TASKS_BY_ID`, excluding every ID used by SO-2
discovery, SO-2 probes, the newbench held-out set, and the newbench dev specs; then take
the first 3 IDs (lexicographic) from each of the domains graph, algebraic, dynamic,
sequential. The resulting 12 IDs are recorded in the preregistration. No ID is selected on
its outcome.

Arms (SO-4's, unchanged): FULL_RECURSIVE_META_V3 (successor), FIRST_ORDER_STATIC_V3
(predecessor), NO_V5_EVOLUTION (mechanism ablation), COMPUTE_MATCHED_SEARCH_CONTROL.
12 fresh beacon seeds; 5 generations; per-task budget 300 ops (tight, to avoid the ceiling
seen at 1200); final evaluation on the 12 unseen tasks.

Primary endpoint: final_process_solve on the unseen set. Paired over seeds.

Preregistered:
  GATE  >= 40 completed runs, 0 errors, total FP = 0, predecessor mean in (0.05, 0.95)
  H1    successor > predecessor, mean diff >= 0.03, one-sided p < 0.05
  H2    successor > NO_V5, one-sided p < 0.05
  H3    successor > compute control, one-sided p < 0.05
  H4    total false positives = 0
  H5    ops ratio successor/predecessor <= 1.10
Decision:
  UNSEEN_TRANSFER_SUPPORTED iff GATE,H1,H2,H3,H4,H5
  PARTIAL iff GATE and H1 and H4
  FAMILY_SPECIFIC iff GATE and not H1 and FP=0   (the SO-4 gain does not transfer)
  NOT_SUPPORTED otherwise
Pilot-informed prediction (disclosed): H1 is likely to FAIL on this set; the V5/V6 gain is
expected to be window/segment-specific. The confirmatory test can falsify that prediction.

Honesty
-------
Same host, same team, same day; constructed task families; no external replication. This is
a transfer test of an existing mechanism, not a new capability. Status unchanged.
"""
from __future__ import annotations

import hashlib
import json
import math
import multiprocessing as mp
import pathlib
import random
import statistics as st
import sys
import time
from concurrent.futures import ProcessPoolExecutor

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "CAIN_META_EVOLUTION_2026-12-12" / "code"))
mp.set_start_method("fork", force=True)

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.ksr81r import domains as D  # noqa: E402
from cain.meta_v3 import newbench  # noqa: E402
import runner as R  # noqa: E402

OUT = REPO / "CAIN42_RSI_V8_GATE_K_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
ARMS = ("FULL_RECURSIVE_META_V3", "FIRST_ORDER_STATIC_V3", "NO_V5_EVOLUTION",
        "COMPUTE_MATCHED_SEARCH_CONTROL")
BUDGET = 300
GENS = 5
N_SEEDS = 12
DOMAINS = ("graph", "algebraic", "dynamic", "sequential")
PER_DOMAIN = 3


def used_ids():
    return (set(R.DISCOVERY_IDS) | set(R.PROBE_IDS) | set(newbench.HELD_OUT_IDS)
            | {s["id"] for s in newbench.DEV_SPECS})


def select_unseen():
    used = used_ids()
    out = []
    for dom in DOMAINS:
        ids = sorted(t for t, s in D.TASKS_BY_ID.items()
                     if s.get("domain") == dom and t not in used)
        out += ids[:PER_DOMAIN]
    return out


UNSEEN = select_unseen()


def job(args):
    arm, seed = args
    R.FINAL_IDS = UNSEEN
    try:
        return R.run_arm(arm, seed, gens=GENS, budget=BUDGET)
    except Exception as e:  # noqa: BLE001
        return {"arm": arm, "seed": seed, "error": f"{type(e).__name__}: {e}"}


def sign_p(b, c):
    n = b + c
    return 1.0 if n == 0 else sum(math.comb(n, k) for k in range(b, n + 1)) / 2 ** n


def paired(vals, a1, a2):
    x = [v[a1] - v[a2] for v in vals]
    n = len(x)
    mean = st.fmean(x)
    sd = st.stdev(x) if n > 1 else 0.0
    se = sd / math.sqrt(n) if n else 0.0
    t = mean / se if se else 0.0
    b = sum(1 for d in x if d > 0)
    c = sum(1 for d in x if d < 0)
    return {"n": n, "mean": mean, "sd": sd, "se": se, "t": t,
            "wins": b, "losses": c, "ties": n - b - c, "p": sign_p(b, c),
            "ci95": [mean - 1.96 * se, mean + 1.96 * se] if se else [mean, mean]}


def analyse(rows):
    ok = [r for r in rows if "error" not in r]
    by_seed = {}
    for r in ok:
        by_seed.setdefault(r["seed"], {})[r["arm"]] = r["final_process_solve"]
    seeds = sorted(s for s, v in by_seed.items() if set(v) == set(ARMS))
    vals = [by_seed[s] for s in seeds]
    mean = {a: (st.fmean(v[a] for v in vals) if vals else float("nan")) for a in ARMS}
    ops = {a: st.fmean(r["final_process_ops"] for r in ok if r["arm"] == a) for a in ARMS}
    fp = {a: sum(r["final_process_fp"] for r in ok if r["arm"] == a) for a in ARMS}
    pairs = {"SUCC_vs_PRED": paired(vals, ARMS[0], ARMS[1]),
             "SUCC_vs_NOV5": paired(vals, ARMS[0], ARMS[2]),
             "SUCC_vs_CTRL": paired(vals, ARMS[0], ARMS[3])}
    F = {
        "GATE": (len(ok) >= 40 and not any("error" in r for r in rows)
                 and sum(fp.values()) == 0 and 0.05 < mean[ARMS[1]] < 0.95),
        "H1": (pairs["SUCC_vs_PRED"]["mean"] >= 0.03 and pairs["SUCC_vs_PRED"]["p"] < 0.05),
        "H2": pairs["SUCC_vs_NOV5"]["p"] < 0.05 and pairs["SUCC_vs_NOV5"]["mean"] > 0,
        "H3": pairs["SUCC_vs_CTRL"]["p"] < 0.05 and pairs["SUCC_vs_CTRL"]["mean"] > 0,
        "H4": sum(fp.values()) == 0,
        "H5": (ops[ARMS[0]] / ops[ARMS[1]] if ops[ARMS[1]] else 99) <= 1.10,
    }
    if not F["GATE"]:
        v = "GATE_FAILED"
    elif F["H1"] and F["H2"] and F["H3"] and F["H4"] and F["H5"]:
        v = "UNSEEN_TRANSFER_SUPPORTED"
    elif F["H1"] and F["H4"]:
        v = "PARTIAL"
    elif F["H4"]:
        v = "FAMILY_SPECIFIC"
    else:
        v = "NOT_SUPPORTED"
    return {"n_runs": len(ok), "n_seeds": len(seeds), "mean": mean,
            "ops": ops, "fp": fp, "pairs": pairs, "flags": F, "verdict": v,
            "unseen": UNSEEN, "per_run": [
                {"arm": r["arm"], "seed": r["seed"],
                 "solve": r["final_process_solve"], "ops": r["final_process_ops"],
                 "fp": r["final_process_fp"], "v5": r["v5_unlocked"],
                 "v6": r["v6_unlocked"], "lib": r["library_size"]} for r in ok]}


def main(pilot=False):
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    n_seeds = 4 if pilot else N_SEEDS

    def seeds(tag, n):
        out, i = [], 0
        while len(out) < n:
            s = int.from_bytes(hashlib.sha256(bb + f"|v8k|{tag}|".encode()
                                              + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 71000000
            if s not in out:
                out.append(s)
            i += 1
        return out
    sd = seeds("run", n_seeds)
    if not pilot:
        pre = {
            "schema": "cain42.rsi_v8.gate_k.preregistration.v1",
            "organization": "FIRME AI CORPORATION", "status_line": STATUS,
            "study_id": "RSI-V8-GATE-K-UNSEEN-TRANSFER",
            "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "question": "Does the SO-4 successor improver's advantage transfer to task "
                        "families never used in SO-2/SO-4?",
            "unseen_rule": "exclude SO-2 discovery + probes + newbench held-out + dev; then "
                           "first 3 lexicographic IDs per domain graph/algebraic/dynamic/sequential",
            "unseen": UNSEEN, "arms": list(ARMS), "seeds": sd,
            "budget": BUDGET, "gens": GENS,
            "primary_endpoint": "final_process_solve on the 12 unseen tasks; paired sign "
                                "tests over seeds",
            "hypotheses": {
                "GATE": ">=40 runs, no errors, FP=0, predecessor mean in (0.05,0.95)",
                "H1": "successor - predecessor >= 0.03 and p<0.05",
                "H2": "successor > NO_V5 p<0.05",
                "H3": "successor > compute control p<0.05",
                "H4": "total FP = 0", "H5": "ops ratio successor/predecessor <= 1.10"},
            "decision": "UNSEEN_TRANSFER_SUPPORTED iff GATE,H1,H2,H3,H4,H5; PARTIAL iff "
                        "GATE,H1,H4; FAMILY_SPECIFIC iff GATE, not H1, FP=0; else NOT_SUPPORTED",
            "prediction": "Pilot-informed: H1 likely fails; the V5/V6 advantage is expected "
                          "to be window/segment-specific. The test can falsify this.",
            "pilot_disclosure": {
                "status": "NON_SEALED_SMOKE", "budget": 300,
                "note": "2 seeds on a 12-task mixed unseen set: successor 0.667 vs "
                        "predecessor 0.708 at 300; tie 0.708 at 600; at 1200 both hit the "
                        "ceiling. The confirmatory set is chosen by a deterministic rule, "
                        "not by these outcomes."},
            "compute_limit": "4 arms x 12 seeds x 5 gens x 300 ops; single host",
            "randomness_beacon": beacon,
            "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
                "cain/meta_evo_v3/phase_v8_unseen_transfer.py",
                "CAIN_META_EVOLUTION_2026-12-12/code/runner.py",
                "CAIN_META_EVOLUTION_2026-12-12/code/ops.py",
                "CAIN_META_EVOLUTION_2026-12-12/code/policy.py")},
        }
        pp = OUT / "RSI_V8_GATE_K_PREREGISTRATION.json"
        pp.write_text(json.dumps(pre, indent=1) + "\n")
        ts_ok, tsa = tsr_stamp(pp)
        pre_sha = hashlib.sha256(pp.read_bytes()).hexdigest()
        print("prereg", pre_sha[:16], "rfc3161", ts_ok, "unseen", UNSEEN, flush=True)
    else:
        pre_sha, ts_ok, tsa = "PILOT", False, None

    t0 = time.perf_counter()
    jobs = [(a, s) for a in ARMS for s in sd]
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(job, jobs))
    wall = round(time.perf_counter() - t0, 1)
    res = analyse(rows)
    print(json.dumps({k: res[k] for k in ("n_runs", "mean", "ops", "fp", "pairs",
                                          "flags", "verdict")}, indent=1, default=str))
    print("wall", wall)
    if not pilot:
        out = {"schema": "cain42.rsi_v8.gate_k.results.v1",
               "organization": "FIRME AI CORPORATION", "status_line": STATUS,
               "study_id": pre["study_id"], "prereg_sha256": pre_sha,
               "rfc3161_verified": ts_ok, "rfc3161_tsa": tsa, "wall_seconds": wall,
               **res, "external_replications": 0, "raw_rows": rows}
        (OUT / "RSI_V8_GATE_K_RESULTS.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "run":
        main(False)
    elif len(sys.argv) > 1 and sys.argv[1] == "pilot":
        main(True)
