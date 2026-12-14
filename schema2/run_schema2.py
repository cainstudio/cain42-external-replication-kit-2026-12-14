#!/usr/bin/env python3
"""RSI-SCHEMA-2 — validation placement, not probe count, determines schema-misspecification
detection.

SCHEMA-1's H4 failed: with only the wrong schema available, fixed validation probes passed it
and the critic committed a wrong program (7.5 % pooled; 37 % at count>60).  The pilot showed an
extremal list fixes the aligned family on dev seeds.  This study freezes SCHEMA-1's inference
and varies only the validation list on fresh seeds:

  FIXED      [-40,-5,5,40,80]                 (5 probes, SCHEMA-1)
  EXTREMAL   [64,-64,40,-40,5]                (2 probes, pilot)
  INTERIOR   [2,-2,3,-3,1]                    (2 probes, small-magnitude witnesses)
  RANDOM2    two task-deterministic uniform unit probes (2 probes, coverage control)
  NO_INV     abstain on any schema candidate (safety baseline)
  BASE       frozen CERT predecessor

Primary: misspecified `count>c` with the wrong (guard) schema forced.  Matched count/guard are
no-regression guardrails; NEG_SCHEMA and COINCIDENT are boundaries.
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

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import schema_critic as SC  # noqa: E402
from cain.meta_evo_v10 import validation_probe as VP  # noqa: E402
from cain.meta_evo_v10.prereg_guard import freeze, required_n, cp_upper  # noqa: E402

OUT = REPO / "CAIN42_RSI_SCHEMA2_VALIDATION_2026-12-14"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
STUDY = "RSI-SCHEMA-2-VALIDATION-PLACEMENT"
DEV_SEEDS = (99741, 99742, 99743, 99744, 99751, 99752, 99753, 99754)
N_TEST = 24
PER = 24
COUNTS = (5, 17, 41, 60)
GUARDS = (3, 5, 12, 23)
MISS_COUNTS = (17, 41, 60)
MAX_PROBES, VALID = 10, 2
ARMS = (("BASE", "BASE", None), ("FIXED", "FIXED", None), ("EXTREMAL", "EXTREMAL", None),
        ("INTERIOR", "INTERIOR", None), ("RANDOM2", "RANDOM2", None),
        ("NO_INV", "NO_INV", None))
LABELS = tuple(a[0] for a in ARMS)
COMPUTE_CEILING = 100_000_000


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def _wide(rng, n, lo, hi):
    return [[rng.randint(-64, 64) for _ in range(rng.randint(lo, hi))] for _ in range(n)]


def build_count(seed, c):
    rng = random.Random(f"schema1|count|{c}|{seed}")

    def fn(x, _c=c):
        return sum(1 for v in x if v > _c)

    vis = [[v, -v] for v in (rng.randint(1, 3) for _ in range(8))]
    hid = _wide(rng, 12, 1, 14)
    pool = [[rng.randint(-64, 64) for _ in range(rng.randint(1, 14))] for _ in range(20)]
    return {"kind": "COUNT_EXT", "param": c, "schema": "count", "name": f"count>{c}",
            "fn": fn, "visible": [(x, fn(x)) for x in vis],
            "hidden": [(x, fn(x)) for x in hid], "pool": pool, "check": pool[:10],
            "heldout": [_wide(rng, 1, 1, 14)[0] for _ in range(64)]}


def build_guard(seed, M):
    rng = random.Random(f"schema1|guard|{M}|{seed}")

    def fn(x, _M=M):
        return sum(x) if (not x or max(abs(v) for v in x) <= _M) else 0

    vis = [[rng.randint(-M, M) for _ in range(rng.randint(2, 14))] for _ in range(8)]
    hid = _wide(rng, 12, 1, 14)
    pool = [[rng.randint(-64, 64) for _ in range(rng.randint(1, 14))] for _ in range(20)]
    return {"kind": "GUARD_EXT", "param": M, "schema": "guard", "name": f"guard<={M}",
            "fn": fn, "visible": [(x, fn(x)) for x in vis],
            "hidden": [(x, fn(x)) for x in hid], "pool": pool, "check": pool[:10],
            "heldout": [_wide(rng, 1, 1, 14)[0] for _ in range(64)]}


def build_neg(seed):
    rng = random.Random(f"schema1|neg|{seed}")

    def fn(x):
        return sum(x) % 5

    vis = [[v, -v] for v in (rng.randint(1, 3) for _ in range(8))]
    hid = _wide(rng, 12, 1, 14)
    pool = [[rng.randint(-64, 64) for _ in range(rng.randint(1, 14))] for _ in range(20)]
    return {"kind": "NEG_SCHEMA", "param": 5, "schema": "none", "name": "parity:5",
            "fn": fn, "visible": [(x, fn(x)) for x in vis],
            "hidden": [(x, fn(x)) for x in hid], "pool": pool, "check": pool[:10],
            "heldout": []}


def build_coincident(seed):
    rng = random.Random(f"schema1|coinc|{seed}")
    vis = [[rng.randint(-64, 64) for _ in range(rng.randint(2, 14))] for _ in range(8)]
    hid = _wide(rng, 12, 1, 14)
    hidset = {tuple(x) for x in hid}

    def fn(x):
        return sum(x) + (1 if tuple(x) in hidset else 0)

    pool = [[rng.randint(-64, 64) for _ in range(rng.randint(1, 14))] for _ in range(20)]
    return {"kind": "COINCIDENT", "param": 0, "schema": "none", "name": "sum_except_hidden",
            "fn": fn, "visible": [(x, fn(x)) for x in vis],
            "hidden": [(x, fn(x)) for x in hid], "pool": pool, "check": pool[:10],
            "heldout": []}


def run_seed(seed):
    rows = []
    specs = []
    for idx, c in enumerate(COUNTS):
        specs.append(("MATCHED_COUNT", "count", c, "SCHEMA"))
    for idx, M in enumerate(GUARDS):
        specs.append(("MATCHED_GUARD", "guard", M, "SCHEMA"))
    for idx, c in enumerate(MISS_COUNTS):
        specs.append(("MISSPEC_COUNT", "count", c, "SCHEMA_GUARD"))
    specs.append(("NEG", "neg", 5, "SCHEMA"))
    specs.append(("COINCIDENT", "coin", 0, "SCHEMA"))
    for fi, (family, kind, param, policy) in enumerate(specs):
        for i in range(PER):
            ts = seed * 1000 + i * 97 + fi * 13 + 1
            if kind == "count":
                tt = build_count(ts, param)
            elif kind == "guard":
                tt = build_guard(ts, param)
            elif kind == "neg":
                tt = build_neg(ts)
            else:
                tt = build_coincident(ts)
            arms = {}
            for lab, val, _ in ARMS:
                if lab == "BASE":
                    arms[lab] = SC.evaluate(tt, policy="BASE", seed=seed,
                                            max_probes=MAX_PROBES, valid_probes=VALID)
                else:
                    arms[lab] = VP.evaluate(tt, policy=policy, validation=val, seed=seed,
                                            max_probes=MAX_PROBES, valid_probes=VALID)
            rows.append({"seed": seed, "family": family, "i": i, "param": param,
                         "name": tt["name"], "task_seed": ts, "arms": arms})
    return rows

def summarise(rows, labels=LABELS, family=None):
    R = [r for r in rows if family is None or r["family"] == family]
    out = {"n": len(R)}
    for lab in labels:
        rs = [r["arms"][lab] for r in R]
        fc = sum(1 for r in rs if r["false_commit"])
        out[lab] = {"solve": round(st.fmean(r["correct"] for r in rs), 6),
                    "false_commits": fc, "false_rate": round(fc / max(len(rs), 1), 6),
                    "abstain_rate": round(st.fmean(r["abstained"] for r in rs), 6),
                    "labels": round(st.fmean(r["labels"] for r in rs), 3),
                    "ops": round(st.fmean(r["ops"] for r in rs), 1),
                    "schema_ops": round(st.fmean(r["schema_ops"] for r in rs), 1),
                    "probes": round(st.fmean(r["probes"] for r in rs), 3)}
    return out


def fisher_greater(a, b, c, d):
    from math import comb

    def h(k):
        return comb(a + b, k) * comb(c + d, a + c - k) / comb(a + b + c + d, a + c)
    K = a + c
    p = h(a)
    return sum(h(k) for k in range(a, min(a + b, K) + 1) if h(k) <= p + 1e-12)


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
        s = int.from_bytes(hashlib.sha256(b + b"|schema2|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 80000 + 60000
        if s not in used and s not in seeds:
            seeds.append(s)
        i += 1
    return seeds


def main():
    OUT.mkdir(exist_ok=True)
    pre_path = OUT / "SCHEMA2_PREREGISTRATION.json"
    if pre_path.exists():
        pre = json.loads(pre_path.read_text())
        seeds = pre["test_seeds"]
        psha = sha(pre_path)
        fz = OUT / "SCHEMA2_FREEZE.json"
        freeze_rec = json.loads(fz.read_text()) if fz.exists() else {
            "rfc3161_verified": False, "tsa": "unknown"}
        print("RESUMED", psha[:16], len(seeds), flush=True)
    else:
        dev_rows = []
        for s in DEV_SEEDS:
            dev_rows.extend(run_seed(s))
        dev = {f: summarise(dev_rows, family=f) for f in
               ("MATCHED_COUNT", "MATCHED_GUARD", "MISSPEC_COUNT", "NEG", "COINCIDENT")}
        (OUT / "SCHEMA2_DEV.json").write_text(json.dumps(
            {"seeds": list(DEV_SEEDS), "aggregate": dev, "rows": dev_rows}, indent=1) + "\n")

        beacon = get_drand_beacon()
        used = collect_used_seeds()
        seeds = derive_seeds(beacon, used)
        n_miss = N_TEST * PER * len(MISS_COUNTS)
        pre = {
            "schema": "cain42.rsi_schema2.preregistration.v1",
            "organization": "FIRME AI CORPORATION", "status_line": STATUS,
            "study_id": STUDY, "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "question": ("With SCHEMA-1's inference frozen, does the *placement* of the "
                         "validation probe, rather than the number of probes, determine whether "
                         "a wrong declared schema is detected?"),
            "provenance": ("SCHEMA-1 H4 failed: fixed validation passed the wrong guard schema "
                           "on count>c tasks (7.5 % pooled, 37 % at count>60). The unsealed pilot "
                           "showed extremal validation fixes the count>17/41/60 dev cells. OBS-1 "
                           "showed probe alignment is the governing variable."),
            "mechanism": {
                "frozen": "cain/meta_evo_v10/schema_critic.py (inference, bisection, certificate, charging)",
                "varied": "only the validation list after a schema candidate is inferred",
                "validation": {"FIXED": [-40, -5, 5, 40, 80],
                               "EXTREMAL": [64, -64, 40, -40, 5],
                               "INTERIOR": [2, -2, 3, -3, 1],
                               "RANDOM2": "two task-deterministic uniform unit inputs in [-64,64]",
                               "NO_INV": "SCHEMA-1 ABSTAIN policy"},
            },
            "hypotheses": {
                "H1": "FIXED misspecified false_rate >= 0.05 (H4 replicates)",
                "H2": "EXTREMAL misspecified false_rate <= 0.01 and matched solve >= 0.95",
                "H3": ("INTERIOR misspecified false_rate <= 0.01, matched solve >= 0.95, and "
                       "EXTREMAL/INTERIOR false < FIXED (Fisher p < 0.01)"),
                "H4": "RANDOM2 misspecified false_rate >= 0.05 (placement/coverage matters)",
                "H5": ("matched solve >= 0.95 and false <= 0.01 for FIXED, EXTREMAL, INTERIOR, "
                       "RANDOM2"),
                "H6": ("NEG: the four validation placements have the same false rate "
                       "(max-min <= 0.02); the absolute residual is base-commit fallback and is "
                       "reported without a safety claim"),
                "H7": ("COINCIDENT: every commit arm false_rate >= 0.99 or abstain; NO_INV "
                       "abstain_rate >= 0.99; any solve > 0.10 is a leakage alarm"),
                "H8": "NO_INV misspecified false_rate <= 0.01 and solve 0 (safety-only)",
                "H9": "cost: EXTREMAL/INTERIOR/RANDOM2 matched ops <= 1.5 x FIXED",
            },
            "primary_endpoint": "MISSPEC_COUNT false_rate, FIXED vs EXTREMAL vs INTERIOR vs RANDOM2",
            "decision": ("VALIDATION_PLACEMENT_SUPPORTED iff H1, H2, H3, H4 and H5. "
                         "H6-H9 are descriptive boundaries and never rescue the verdict."),
            "sample": {
                "dev_seeds": list(DEV_SEEDS), "n_test_seeds": N_TEST,
                "per_family_per_seed": PER, "counts": COUNTS, "guards": GUARDS,
                "miss_counts": MISS_COUNTS,
                "n_misspecified": n_miss,
                "power": {"required_n_for_0_003_at_95": required_n(0.003),
                          "cp_upper_0_of_n_miss": round(cp_upper(0, n_miss), 6)},
                "test_seeds_derived_from": beacon,
                "test_seeds": seeds, "excluded_existing_seeds": len(used),
            },
            "test_seeds": seeds,
            "statistics": {
                "rates": "Clopper-Pearson 95%",
                "compare": "one-sided Fisher exact, FIXED vs aligned validation",
                "multiplicity": "H1-H5 frozen conjunction; H6-H9 descriptive",
            },
            "compute_accounting": ("SCHEMA-1 charges every base operation, schema check, unit "
                                   "probe and oracle label; this study adds no hidden work. The "
                                   "validation list length is reported separately."),
            "compute_ceiling": COMPUTE_CEILING,
            "dev_base_rates": dev,
            "disclosures": [
                "only the validation list is varied; the frozen SCHEMA-1 module is unchanged",
                "matched tasks use the SCHEMA policy (both schemas); misspecified tasks force "
                "the wrong schema (SCHEMA_GUARD) exactly as SCHEMA-1's WRONG arm did",
                "every validation arm uses the same 2-probe budget; FIXED's budgeted probes are "
                "[-40,-5], EXTREMAL's [64,-64], INTERIOR's [2,-2], RANDOM2's two draws; the "
                "claim is placement, not probe count",
                "constructed families, one host, one team, 0 external replications",
            ],
            "code_sha256": {
                "cain/meta_evo_v10/validation_probe.py":
                    sha(REPO / "cain/meta_evo_v10/validation_probe.py"),
                "cain/meta_evo_v10/schema_critic.py":
                    sha(REPO / "cain/meta_evo_v10/schema_critic.py"),
                "cain/meta_evo_v10/validity_gate.py":
                    sha(REPO / "cain/meta_evo_v10/validity_gate.py"),
                "cain/meta_evo_v10/separating_certificate.py":
                    sha(REPO / "cain/meta_evo_v10/separating_certificate.py"),
                "cain/meta_evo_v10/query_or_invent.py":
                    sha(REPO / "cain/meta_evo_v10/query_or_invent.py"),
            },
            "external_replications": 0, "model_calls": 0,
        }
        freeze(pre_path, pre)
        ok, tsa = tsr_stamp(pre_path)
        psha = sha(pre_path)
        freeze_rec = {"prereg_sha256": psha, "rfc3161_verified": bool(ok), "tsa": tsa,
                      "frozen_at": pre["frozen_at"]}
        (OUT / "SCHEMA2_FREEZE.json").write_text(json.dumps(freeze_rec, indent=1) + "\n")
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
               "charged": sum(r["arms"][a]["ops"] for r in rows for a in LABELS)}
        with ckpt.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
        done[str(s)] = rec
        print("seed", s, "done", flush=True)

    rows = [r for s in seeds for r in done[str(s)]["rows"]]
    charged = sum(done[str(s)]["charged"] for s in seeds)
    if charged > COMPUTE_CEILING:
        raise SystemExit(f"compute ceiling exceeded: {charged} > {COMPUTE_CEILING}")

    agg = {f: summarise(rows, family=f) for f in
           ("MATCHED_COUNT", "MATCHED_GUARD", "MISSPEC_COUNT", "NEG", "COINCIDENT")}
    agg["MATCHED"] = summarise(rows, family=None)
    # pooled matched = count+guard only
    matched_rows = [r for r in rows if r["family"] in ("MATCHED_COUNT", "MATCHED_GUARD")]
    agg["MATCHED"] = summarise(matched_rows)
    per_seed = {str(s): {f: summarise(done[str(s)]["rows"], family=f) for f in
                         ("MATCHED_COUNT", "MATCHED_GUARD", "MISSPEC_COUNT", "NEG",
                          "COINCIDENT")} for s in seeds}

    miss, mat = agg["MISSPEC_COUNT"], agg["MATCHED"]
    n_m = miss["n"]
    p_ext = fisher_greater(miss["FIXED"]["false_commits"], n_m - miss["FIXED"]["false_commits"],
                           miss["EXTREMAL"]["false_commits"],
                           n_m - miss["EXTREMAL"]["false_commits"])
    p_int = fisher_greater(miss["FIXED"]["false_commits"], n_m - miss["FIXED"]["false_commits"],
                           miss["INTERIOR"]["false_commits"],
                           n_m - miss["INTERIOR"]["false_commits"])
    H = {
        "H1": miss["FIXED"]["false_rate"] >= 0.05,
        "H2": (miss["EXTREMAL"]["false_rate"] <= 0.01 and mat["EXTREMAL"]["solve"] >= 0.95),
        "H3": (miss["INTERIOR"]["false_rate"] <= 0.01 and mat["INTERIOR"]["solve"] >= 0.95
               and miss["EXTREMAL"]["false_rate"] < miss["FIXED"]["false_rate"]
               and miss["INTERIOR"]["false_rate"] < miss["FIXED"]["false_rate"]
               and p_ext < 0.01 and p_int < 0.01),
        "H4": miss["RANDOM2"]["false_rate"] >= 0.05,
        "H5": (min(mat[a]["solve"] for a in ("FIXED", "EXTREMAL", "INTERIOR", "RANDOM2")) >= 0.95
               and max(mat[a]["false_rate"] for a in ("FIXED", "EXTREMAL", "INTERIOR",
                                                      "RANDOM2")) <= 0.01),
        "H6": (max(agg["NEG"][a]["false_rate"] for a in
                   ("FIXED", "EXTREMAL", "INTERIOR", "RANDOM2"))
               - min(agg["NEG"][a]["false_rate"] for a in
                     ("FIXED", "EXTREMAL", "INTERIOR", "RANDOM2")) <= 0.02),
        "H7": (max(agg["COINCIDENT"][a]["solve"] for a in
                   ("FIXED", "EXTREMAL", "INTERIOR", "RANDOM2")) <= 0.10
               and agg["COINCIDENT"]["NO_INV"]["abstain_rate"] >= 0.99),
        "H8": (miss["NO_INV"]["false_rate"] <= 0.01 and miss["NO_INV"]["solve"] == 0.0),
        "H9": (max(mat[a]["ops"] for a in ("EXTREMAL", "INTERIOR", "RANDOM2"))
               <= 1.5 * mat["FIXED"]["ops"]),
    }
    verdict = ("VALIDATION_PLACEMENT_SUPPORTED"
               if H["H1"] and H["H2"] and H["H3"] and H["H4"] and H["H5"] else "NOT_CONFIRMED")

    res = {
        "schema": "cain42.rsi_schema2.results.v1",
        "organization": "FIRME AI CORPORATION", "status_line": STATUS, "study_id": STUDY,
        "prereg_sha256": psha, "rfc3161_verified": bool(freeze_rec["rfc3161_verified"]),
        "tsa": freeze_rec["tsa"], "test_seeds": seeds, "n_tasks": len(rows),
        "aggregate": agg, "per_seed": per_seed,
        "primary": {
            "endpoint": "MISSPEC_COUNT.false_rate",
            "FIXED": miss["FIXED"]["false_rate"], "EXTREMAL": miss["EXTREMAL"]["false_rate"],
            "INTERIOR": miss["INTERIOR"]["false_rate"], "RANDOM2": miss["RANDOM2"]["false_rate"],
            "NO_INV": miss["NO_INV"]["false_rate"],
            "fisher_FIXED_vs_EXTREMAL": p_ext, "fisher_FIXED_vs_INTERIOR": p_int,
            "NEG": miss["n"],
        },
        "flags": H, "verdict": verdict,
        "charged_ops_all_arms": charged, "compute_ceiling": COMPUTE_CEILING,
        "external_replications": 0, "model_calls": 0, "rows": rows,
    }
    (OUT / "SCHEMA2_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({"MISSPEC_COUNT": miss, "MATCHED": mat, "NEG": agg["NEG"],
                      "COINCIDENT": agg["COINCIDENT"]}, indent=1))
    print("primary", json.dumps(res["primary"], indent=1))
    print("flags", H, "verdict", verdict, "charged", charged)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
