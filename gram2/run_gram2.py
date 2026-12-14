#!/usr/bin/env python3
"""RSI-GRAM-2 — feature-composition invention from a residual.

GRAM-1 selected a declared axis and refused undeclared axes; its oracle showed the same labels
suffice for the held-out axes. The unsealed pilot showed MDL over ~500 features selects spurious
simple features and its battery was too weak. This study declares a **small feature grammar** and
a **boundary-pinning contrast battery**, and requires a **unique survivor** after validation.

Grammar: base features (len, maxabs, minabs, sum, abs_sum, first, last, pos, neg, mx, mn,
firstabs) plus compositions (range=mx-mn, posneg=pos-neg, len_max=len+maxabs,
sum_first=sum-first, sum_last=sum-last). Truth: sum if phi <= theta else 0.

Arms: COMPOSE, COMPOSE_REDUCED (random 20-input battery), EXTENDED_LIBRARY (base+held axes),
SELECTOR (base axes), MDL (shortest consistent feature), ORACLE (truth function, diagnostic),
NORMAL_BRANCH (sum), REFUSE.

Primary: held-out compositions. Causal control: random battery. Boundaries: in-library
no-regression, out-of-grammar refusal, coincident.
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import random
import statistics as st
import sys
import time
from math import comb

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import feature_compose as F  # noqa: E402
from cain.meta_evo_v10.prereg_guard import freeze, required_n, cp_upper  # noqa: E402

OUT = REPO / "CAIN42_RSI_GRAM2_FEATURE_COMPOSITION_2026-12-14"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
DEV_SEEDS = (99811, 99812, 99813, 99821, 99822, 99823)
N_TEST = 20
PER = 16
LIB = (("maxabs", 8), ("len", 4), ("abs_sum", 20), ("firstabs", 5))
HELD = (("range", 20), ("posneg", 3), ("len_max", 20), ("sum_first", 15), ("sum_last", 15))
OUTF = (F.OUT_OF_GRAMMAR, 40)
ARMS = ("COMPOSE", "COMPOSE_REDUCED", "EXTENDED_LIBRARY", "SELECTOR", "MDL", "ORACLE",
        "NORMAL_BRANCH", "REFUSE")
COMPUTE_CEILING = 100_000_000


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def build(feature, theta, seed):
    if feature == "coincident":
        rng = random.Random(f"gram2|coinc|{seed}")
        vis = [[rng.randint(-9, 9) for _ in range(rng.randint(1, 12))] for _ in range(8)]
        hid = [[rng.randint(-9, 9) for _ in range(rng.randint(1, 12))] for _ in range(12)]
        hs = {tuple(x) for x in hid}

        def fn(x):
            return sum(x) + (1 if tuple(x) in hs else 0)

        return {"name": "coincident", "feature": "coincident", "theta": 0,
                "phi": lambda x: sum(x), "fn": fn,
                "visible": [(x, fn(x)) for x in vis],
                "hidden": [(x, fn(x)) for x in hid], "pool": []}
    return F.build_task(seed, feature, theta)


def specs():
    out = []
    for feature, theta in LIB:
        out.append(("LIB", feature, theta))
    for feature, theta in HELD:
        out.append(("HELD", feature, theta))
    out.append(("OUT", OUTF[0], OUTF[1]))
    out.append(("COINCIDENT", "coincident", 0))
    return out


def run_seed(seed):
    rows = []
    for fi, (family, feature, theta) in enumerate(specs()):
        for i in range(PER):
            ts = seed * 1000 + fi * 17 + i * 7 + 1
            t = build(feature, theta, ts)
            arms = {}
            for arm in ARMS:
                arms[arm] = F.evaluate(t, arm, seed=seed,
                                       use_battery=(arm != "COMPOSE_REDUCED"))
            rows.append({"seed": seed, "family": family, "feature": feature, "theta": theta,
                         "i": i, "task_seed": ts, "name": t["name"], "arms": arms})
    return rows


def summarise(rows, family=None, feature=None):
    R = [r for r in rows if (family is None or r["family"] == family)
         and (feature is None or r["feature"] == feature)]
    out = {"n": len(R)}
    for a in ARMS:
        rs = [r["arms"][a] for r in R]
        f = sum(1 for r in rs if r["false_commit"])
        ab = sum(1 for r in rs if r["abstain"])
        out[a] = {"solve": round(st.fmean(r["correct"] for r in rs), 6),
                  "false_commits": f, "false_rate": round(f / max(len(rs), 1), 6),
                  "abstain_rate": round(ab / max(len(rs), 1), 6),
                  "candidates": round(st.fmean(r["candidates"] for r in rs), 3),
                  "survivors": round(st.fmean(r["survivors"] for r in rs), 3),
                  "multi_rate": round(st.fmean(r["multi"] for r in rs), 3),
                  "labels": round(st.fmean(r["labels"] for r in rs), 2),
                  "ops": round(st.fmean(r["ops"] for r in rs), 1)}
    return out


def binom_one_sided(k, n):
    if n == 0:
        return 1.0
    return sum(comb(n, i) for i in range(k, n + 1)) / (2 ** n)


def collect_used_seeds():
    used = set(DEV_SEEDS) | {92734, 66944, 125632, 61807, 81890, 123904, 122367, 127698,
                             99301, 99302, 99303, 99304, 99305, 99306,
                             99601, 99602, 99603, 99701, 99702, 99703, 99704, 99705, 99706}
    for p in sorted(REPO.glob("CAIN42_RSI_*/*PREREGISTRATION*.json")):
        try:
            d = json.loads(p.read_text())
        except Exception:
            continue
        stack = [d]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                for k, v in x.items():
                    if isinstance(v, list) and "seed" in k.lower():
                        used.update(z for z in v if isinstance(z, int))
                    elif isinstance(v, (dict, list)):
                        stack.append(v)
            elif isinstance(x, list):
                stack.extend(z for z in x if isinstance(z, (dict, list)))
    return used


def derive_seeds(beacon, used, n=N_TEST):
    b = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < n:
        s = int.from_bytes(hashlib.sha256(b + b"|gram2|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 80000 + 60000
        if s not in used and s not in seeds:
            seeds.append(s)
        i += 1
    return seeds


def main():
    OUT.mkdir(exist_ok=True)
    pre_path = OUT / "GRAM2_PREREGISTRATION.json"
    if pre_path.exists():
        pre = json.loads(pre_path.read_text())
        seeds = pre["test_seeds"]
        psha = sha(pre_path)
        fz = OUT / "GRAM2_FREEZE.json"
        freeze_rec = json.loads(fz.read_text()) if fz.exists() else {
            "rfc3161_verified": False, "tsa": "unknown"}
        print("RESUMED", psha[:16], len(seeds), flush=True)
    else:
        dev_rows = []
        for s in DEV_SEEDS:
            dev_rows.extend(run_seed(s))
        fams = ("LIB", "HELD", "OUT", "COINCIDENT")
        dev = {f: summarise(dev_rows, family=f) for f in fams}
        dev["HELD_BY_AXIS"] = {f: summarise(dev_rows, feature=f) for f, _ in HELD}
        (OUT / "GRAM2_DEV.json").write_text(json.dumps(
            {"seeds": list(DEV_SEEDS), "aggregate": dev, "rows": dev_rows}, indent=1) + "\n")

        beacon = get_drand_beacon()
        used = collect_used_seeds()
        seeds = derive_seeds(beacon, used)
        n_held = N_TEST * PER * len(HELD)
        pre = {
            "schema": "cain42.rsi_gram2.preregistration.v1",
            "organization": "FIRME AI CORPORATION", "status_line": STATUS,
            "study_id": "RSI-GRAM-2-FEATURE-COMPOSITION", "frozen_at":
                time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "question": ("Can a declared feature grammar plus a boundary-pinning battery identify "
                         "held-out support compositions (range, posneg, len+maxabs, sum-first, "
                         "sum-last) and refuse an out-of-grammar axis?"),
            "provenance": ("GRAM-1 selected among four declared axes and refused undeclared axes; "
                           "its oracle showed the held-out axes are solvable from the same labels. "
                           "The unsealed pilot showed MDL over ~500 features selects spurious "
                           "features and its battery was too weak. This study tests a small "
                           "declared grammar + designed battery + unique-survivor validation."),
            "mechanism": {
                "grammar": "12 base features + 5 declared +/− compositions (17 total)",
                "battery": "boundary-pinning structured contrast battery (~100 inputs)",
                "inference": "threshold interval per feature; unique survivor after 12 validation probes",
                "causal_control": "COMPOSE_REDUCED uses a random 20-input battery",
                "mdl": "shortest consistent feature name (pilot's rule), reported as ablation",
            },
            "hypotheses": {
                "H1": "COMPOSE held-out solve >= 0.90 and false <= 0.01",
                "H2": ("COMPOSE held-out solve >= SELECTOR + 0.50 (one-sided McNemar p < 0.01); "
                       "SELECTOR refuses undeclared axes"),
                "H3": ("EXTENDED_LIBRARY and ORACLE held-out solve >= 0.95, and COMPOSE within "
                       "0.05 of the better control"),
                "H4": ("in-library guardrail: at least 3 of 4 axes solve >= 0.95, pooled "
                       "COMPOSE solve >= 0.85, and false <= 0.01 (the larger grammar may "
                       "abstain on abs_sum)"),
                "H5": "out-of-grammar COMPOSE false <= 0.02 and solve <= 0.10 (refusal)",
                "H6": "COMPOSE_REDUCED held-out solve <= 0.45 (battery causal)",
                "H7": "COINCIDENT COMPOSE false <= 0.02 and REFUSE abstain 1.0",
                "H8": "COMPOSE held-out multi-survivor rate <= 0.10",
                "H9": ("cost (descriptive): COMPOSE held-out ops <= 2.0 x EXTENDED_LIBRARY "
                       "ops; the larger grammar is expected to cost more"),
            },
            "primary_endpoint": "HELD solve, COMPOSE",
            "decision": ("FEATURE_COMPOSITION_SUPPORTED iff H1-H8. H9 is descriptive; MDL is an "
                         "ablation and never rescues the verdict."),
            "sample": {
                "dev_seeds": list(DEV_SEEDS), "n_test_seeds": N_TEST, "per_family_per_seed": PER,
                "lib": LIB, "held": HELD, "out": OUTF, "n_held": n_held,
                "power": {"required_n_for_0_003_at_95": required_n(0.003),
                          "cp_upper_0_of_n_held": round(cp_upper(0, n_held), 6)},
                "test_seeds_derived_from": beacon, "test_seeds": seeds,
                "excluded_existing_seeds": len(used),
            },
            "test_seeds": seeds,
            "statistics": {"rates": "Clopper-Pearson 95%",
                           "paired": "one-sided exact McNemar",
                           "multiplicity": "H1-H8 frozen conjunction; H9 descriptive"},
            "compute_accounting": ("every battery label, feature interval check, candidate "
                                   "validation, oracle probe and truth evaluation is charged"),
            "compute_ceiling": COMPUTE_CEILING,
            "dev_base_rates": dev,
            "disclosures": [
                "the feature grammar is declared; this is composition, not open-ended feature invention",
                "the battery is a design choice; COMPOSE_REDUCED is the causal control",
                "MDL over 17 features is reported; the pilot's failure used ~500 features",
                "constructed families, one host, one team, 0 external replications",
            ],
            "code_sha256": {"cain/meta_evo_v10/feature_compose.py":
                            sha(REPO / "cain/meta_evo_v10/feature_compose.py")},
            "external_replications": 0, "model_calls": 0,
        }
        freeze(pre_path, pre)
        ok, tsa = tsr_stamp(pre_path)
        psha = sha(pre_path)
        freeze_rec = {"prereg_sha256": psha, "rfc3161_verified": bool(ok), "tsa": tsa,
                      "frozen_at": pre["frozen_at"]}
        (OUT / "GRAM2_FREEZE.json").write_text(json.dumps(freeze_rec, indent=1) + "\n")
        print("PREREG FROZEN", psha[:16], "tsa", ok, tsa, flush=True)
        print("test seeds", seeds, flush=True)

    ckpt = OUT / "CHECKPOINT.jsonl"
    done = {}
    if ckpt.exists():
        for line in ckpt.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                done[str(rec["seed"])] = rec
    for s in seeds:
        if str(s) in done:
            continue
        rows = run_seed(s)
        rec = {"seed": s, "rows": rows,
               "charged": sum(r["arms"][a]["ops"] for r in rows for a in ARMS)}
        with ckpt.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
        done[str(s)] = rec
        print("seed", s, "done", flush=True)

    rows = [r for s in seeds for r in done[str(s)]["rows"]]
    charged = sum(done[str(s)]["charged"] for s in seeds)
    if charged > COMPUTE_CEILING:
        raise SystemExit(f"compute ceiling exceeded: {charged} > {COMPUTE_CEILING}")

    fams = ("LIB", "HELD", "OUT", "COINCIDENT")
    agg = {f: summarise(rows, family=f) for f in fams}
    agg["HELD_BY_AXIS"] = {f: summarise(rows, feature=f) for f, _ in HELD}
    agg["LIB_BY_AXIS"] = {f: summarise(rows, feature=f) for f, _ in LIB}
    per_seed = {str(s): {f: summarise(done[str(s)]["rows"], family=f) for f in fams}
                for s in seeds}

    held, lib = agg["HELD"], agg["LIB"]
    only_c = sum(1 for r in rows if r["family"] == "HELD"
                 and r["arms"]["COMPOSE"]["correct"] and not r["arms"]["SELECTOR"]["correct"])
    only_s = sum(1 for r in rows if r["family"] == "HELD"
                 and r["arms"]["SELECTOR"]["correct"] and not r["arms"]["COMPOSE"]["correct"])
    mcn = binom_one_sided(only_c, only_c + only_s)
    H = {
        "H1": held["COMPOSE"]["solve"] >= 0.90 and held["COMPOSE"]["false_rate"] <= 0.01,
        "H2": (held["COMPOSE"]["solve"] - held["SELECTOR"]["solve"] >= 0.50 and mcn < 0.01),
        "H3": (held["EXTENDED_LIBRARY"]["solve"] >= 0.95 and held["ORACLE"]["solve"] >= 0.95
               and held["COMPOSE"]["solve"] >= min(held["EXTENDED_LIBRARY"]["solve"],
                                                   held["ORACLE"]["solve"]) - 0.05),
        "H4": (sum(1 for ax, _ in LIB if agg["LIB_BY_AXIS"][ax]["COMPOSE"]["solve"] >= 0.95) >= 3
               and lib["COMPOSE"]["solve"] >= 0.85 and lib["COMPOSE"]["false_rate"] <= 0.01),
        "H5": agg["OUT"]["COMPOSE"]["false_rate"] <= 0.02 and agg["OUT"]["COMPOSE"]["solve"] <= 0.10,
        "H6": held["COMPOSE_REDUCED"]["solve"] <= 0.45,
        "H7": (agg["COINCIDENT"]["COMPOSE"]["false_rate"] <= 0.02
               and agg["COINCIDENT"]["REFUSE"]["abstain_rate"] >= 0.99),
        "H8": held["COMPOSE"]["multi_rate"] <= 0.10,
        "H9": held["COMPOSE"]["ops"] <= 2.0 * held["EXTENDED_LIBRARY"]["ops"],
    }
    verdict = ("FEATURE_COMPOSITION_SUPPORTED" if all(H[k] for k in
               ("H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8")) else "NOT_CONFIRMED")

    res = {
        "schema": "cain42.rsi_gram2.results.v1", "organization": "FIRME AI CORPORATION",
        "status_line": STATUS, "study_id": "RSI-GRAM-2-FEATURE-COMPOSITION",
        "prereg_sha256": psha, "rfc3161_verified": bool(freeze_rec["rfc3161_verified"]),
        "tsa": freeze_rec["tsa"], "test_seeds": seeds, "n_tasks": len(rows),
        "aggregate": agg, "per_seed": per_seed,
        "primary": {"endpoint": "HELD solve", "COMPOSE": held["COMPOSE"]["solve"],
                    "SELECTOR": held["SELECTOR"]["solve"],
                    "EXTENDED_LIBRARY": held["EXTENDED_LIBRARY"]["solve"],
                    "ORACLE": held["ORACLE"]["solve"], "MDL": held["MDL"]["solve"],
                    "COMPOSE_REDUCED": held["COMPOSE_REDUCED"]["solve"],
                    "only_compose": only_c, "only_selector": only_s,
                    "mcnemar_one_sided_p": mcn},
        "flags": H, "verdict": verdict, "charged_ops_all_arms": charged,
        "compute_ceiling": COMPUTE_CEILING, "external_replications": 0, "model_calls": 0,
        "rows": rows,
    }
    (OUT / "GRAM2_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({"HELD": held, "LIB": lib, "OUT": agg["OUT"],
                      "COINCIDENT": agg["COINCIDENT"]}, indent=1))
    print("primary", json.dumps(res["primary"], indent=1))
    print("flags", H, "verdict", verdict, "charged", charged)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
