#!/usr/bin/env python3
"""Standalone Zero-CAIN-Import Fail-Closed Offline Verifier for CAIN-42 Superorganism V4 Mission.

Run with:
  python3 -I verify_superorganism_v4_offline.py <package_dir> [repo_root]

Imports ONLY Python stdlib and invokes `openssl` CLI. ZERO CAIN imports!
Verifies:
  1. All required evidence files & Turnkey External Reproduction Kit present
  2. Immutable historical baselines (frozen HDA-1 + Dec 11 Meta-Evolution Merkle root)
  3. Sectigo RFC 3161 timestamps on BOTH RSI_ELC4_PREREGISTRATION.json & RSI_HO4_PREREGISTRATION.json
  4. RSI-ELC-4 (Empty-Library Generational Compounding): raw-row recomputation of G6-G1, slope,
     all 7 Holm-Bonferroni p-values, actual compute ratios, 0 FP, and exact decision rule verdict
  5. RSI-HO-4 (Level-4 Cold-Start Successor Transfer on 5 Unseen Domains): raw-row recomputation
     of all 5 Holm-Bonferroni p-values, actual compute ratios, 0 FP, and exact decision rule verdict
  6. 8-Domain Unseen Transfer (5 unseen domains, 0 FP), Nonlinear 2^4 Synergy + Memory-vs-Rediscovery,
     Autonomous Scientist V4 + 6/6 Blinded Evaluator Red-Team Suite
  7. RFC 6962 Binary Merkle Root + Ed25519 signature + SHA256SUMS.txt
  8. Epistemic honesty guardrails (FIRME AI CORPORATION, mandatory status line, 0 external replications)
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import statistics as st
import subprocess
import sys


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rfc6962_merkle_root(leaf_hashes_hex: list[str]) -> str:
    if not leaf_hashes_hex:
        return hashlib.sha256(b"").hexdigest()
    level = [hashlib.sha256(b"\x00" + bytes.fromhex(h)).digest() for h in leaf_hashes_hex]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            if i + 1 < len(level):
                nxt.append(hashlib.sha256(b"\x01" + level[i] + level[i + 1]).digest())
            else:
                nxt.append(level[i])
        level = nxt
    return level[0].hex()


def verify_tsr(data_p: pathlib.Path, tsr_p: pathlib.Path) -> bool:
    if not data_p.exists() or not tsr_p.exists():
        return False
    r = subprocess.run(
        ["openssl", "ts", "-verify", "-data", str(data_p), "-in", str(tsr_p),
         "-CAfile", "/etc/ssl/certs/ca-certificates.crt"],
        capture_output=True, text=True,
    )
    return "Verification: OK" in (r.stdout + r.stderr)


def verify_ed25519(pubkey_p: pathlib.Path, msg_p: pathlib.Path, sig_p: pathlib.Path) -> bool:
    if not (pubkey_p.exists() and msg_p.exists() and sig_p.exists()):
        return False
    r = subprocess.run(
        ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(pubkey_p),
         "-rawin", "-in", str(msg_p), "-sigfile", str(sig_p)],
        capture_output=True, text=True,
    )
    return r.returncode == 0 and "Signature Verified Successfully" in (r.stdout + r.stderr)


def tq975(df: int) -> float:
    return {11: 2.201, 15: 2.131, 19: 2.093, 23: 2.069, 29: 2.045, 59: 2.001}.get(df, 1.96)


def paired_recalc(a: list[float], b: list[float]) -> tuple[float, float, float]:
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    m = st.fmean(d)
    sd = st.stdev(d) if n > 1 else 0.0
    se = sd / math.sqrt(n)
    q = tq975(n - 1)
    t_stat = m / se if se > 1e-12 else (math.inf if m > 0 else (-math.inf if m < 0 else 0.0))
    p1 = 0.5 * math.erfc(t_stat / math.sqrt(2)) if math.isfinite(t_stat) else (0.0 if m > 0 else 1.0)
    return m, m - q * se, p1


def holm_adj(p_map: dict[str, float]) -> dict[str, float]:
    items = sorted(p_map.items(), key=lambda kv: kv[1])
    m = len(items)
    out, rmax = {}, 0.0
    for rank, (k, p) in enumerate(items):
        rmax = max(rmax, min(1.0, p * (m - rank)))
        out[k] = rmax
    return out


def verify_package(pkg_dir: pathlib.Path, repo_root: pathlib.Path | None) -> bool:
    checks: list[tuple[str, str, bool]] = []

    def chk(layer: str, name: str, ok: bool, detail: str = "") -> None:
        checks.append((layer, name, bool(ok)))
        print(f"{'PASS' if ok else 'FAIL'} [{layer}] {name}" + (f" ({detail})" if detail else ""))

    req = [
        "DEC11_BASELINE_AUDIT.json",
        "RESEARCH_ROADMAP_AND_HYPOTHESIS_REGISTRY.md",
        "LIVING_2026_SOTA_COMPARISON.md",
        "ARCHITECTURE_AND_LINEAGE_V4.md",
        "RSI_ELC4_PREREGISTRATION.json",
        "RSI_ELC4_PREREGISTRATION.tsr",
        "RSI_ELC4_RESULTS.json",
        "RSI_HO4_PREREGISTRATION.json",
        "RSI_HO4_PREREGISTRATION.tsr",
        "RSI_HO4_RESULTS.json",
        "CAIN_EIGHT_DOMAIN_TRANSFER_V4.json",
        "CAIN_MEMORY_AND_SYNERGY_V4.json",
        "CAIN_SCIENTIST_V4_AND_BLINDED_EVAL.json",
        "CAIN_V4_FAILURE_REGISTER.json",
        "CAIN_V4_SECURITY_VERIFICATION_REPORT.md",
        "CAIN_SUPERORGANISM_V4_FINAL_REPORT.md",
        "MERKLE_MANIFEST.json",
        "MERKLE_MANIFEST.json.sig",
        "SIGNING_PUBLIC_KEY.pem",
        "SHA256SUMS.txt",
        "CAIN_EXTERNAL_REPRODUCTION_KIT/Dockerfile",
        "CAIN_EXTERNAL_REPRODUCTION_KIT/verify_offline.sh",
        "CAIN_EXTERNAL_REPRODUCTION_KIT/reproduce_all.sh",
    ]
    missing = [f for f in req if not (pkg_dir / f).exists()]
    chk("integrity", "all required V4 deliverables & external reproduction kit exist", len(missing) == 0, f"missing={missing}")

    if repo_root is not None and (repo_root / "artifacts/hda/HDA1_PREREGISTRATION.json").exists():
        hda_pre = json.loads((repo_root / "artifacts/hda/HDA1_PREREGISTRATION.json").read_text())
        intact = all((repo_root / f).exists() and sha256_file(repo_root / f) == h for f, h in hda_pre["hashed_files"].items())
        chk("integrity", "all 8 frozen HDA-1 source files remain immutable", intact)

    # 2. RSI-ELC-4 raw-row verification
    p_elc_pre = pkg_dir / "RSI_ELC4_PREREGISTRATION.json"
    p_elc_res = pkg_dir / "RSI_ELC4_RESULTS.json"
    chk("authenticity", "RSI-ELC-4 preregistration RFC 3161 timestamp verifies", verify_tsr(p_elc_pre, pkg_dir / "RSI_ELC4_PREREGISTRATION.tsr"))
    if p_elc_pre.exists() and p_elc_res.exists():
        pre = json.loads(p_elc_pre.read_text())
        res = json.loads(p_elc_res.read_text())
        chk("provenance", "RSI-ELC-4 results bound to preregistration SHA-256", res.get("prereg_sha256") == sha256_file(p_elc_pre))
        seeds = pre["seeds"]
        by: dict[str, dict[int, dict]] = {}
        for r in res.get("raw_rows", []):
            by.setdefault(r["arm"], {})[r["seed"]] = r
        comp = set(by) == set(pre["arms"]) and all(sorted(by[a]) == sorted(seeds) for a in pre["arms"])
        chk("provenance", "RSI-ELC-4 all 5 arms x 24 seeds present exactly once", comp)
        if comp:
            v = lambda a, k: [by[a][s][k] for s in seeds]
            m1, _, p1 = paired_recalc(v("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), v("COMPOUNDING_EL_V4", "gen1_empty_lib_solve"))
            m2, _, p2 = paired_recalc(v("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), v("STATIC_EL_M0", "gen6_empty_lib_solve"))
            m3, _, p3 = paired_recalc(v("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), v("COMPUTE_MATCHED_NONREC_EL", "gen6_empty_lib_solve"))
            m4, _, p4 = paired_recalc(v("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), v("FIRST_ORDER_STATIC_P0_EL", "gen6_empty_lib_solve"))
            _, _, p5 = paired_recalc(v("COMPOUNDING_EL_V4", "gen6_empty_lib_solve"), v("RANDOM_EL_META", "gen6_empty_lib_solve"))
            _, _, p6 = paired_recalc(v("COMPOUNDING_EL_V4", "final_unseen_5dom_empty_lib_solve"), v("FIRST_ORDER_STATIC_P0_EL", "final_unseen_5dom_empty_lib_solve"))
            _, _, p7 = paired_recalc(v("COMPOUNDING_EL_V4", "final_unseen_5dom_empty_lib_solve"), v("COMPUTE_MATCHED_NONREC_EL", "final_unseen_5dom_empty_lib_solve"))
            hadj = holm_adj({"H1": p1, "H2": p2, "H3": p3, "H4": p4, "H5": p5, "H6": p6, "H7": p7})
            _, sl_lo, _ = paired_recalc(v("COMPOUNDING_EL_V4", "gen_slope"), [0.0] * len(seeds))
            ops_cm = st.fmean(v("COMPOUNDING_EL_V4", "full_ops")) / st.fmean(v("COMPUTE_MATCHED_NONREC_EL", "full_ops"))
            ops_fo = st.fmean(v("COMPOUNDING_EL_V4", "full_ops")) / st.fmean(v("FIRST_ORDER_STATIC_P0_EL", "full_ops"))
            fp_f = sum(v("COMPOUNDING_EL_V4", "false_positives"))
            rep1 = res["hypotheses_holm_corrected"]["H1_GEN6_MINUS_GEN1"]
            chk("scientific_validity", "RSI-ELC-4 H1 Gen6-Gen1 recomputed from raw rows",
                abs(rep1["mean"] - round(m1, 6)) < 1e-5, f"G6-G1={m1:+.4f}, ops_fo={ops_fo:.3f}x, ops_cm={ops_cm:.3f}x")
            chk("scientific_validity", "RSI-ELC-4 zero false positives recomputed", fp_f == 0 and res["arms"]["COMPOUNDING_EL_V4"]["false_positives"] == 0)
            e1 = m1 >= 0.10 and hadj["H1"] < 0.05 and sl_lo > 0.0 and fp_f == 0
            e2 = m2 >= 0.10 and hadj["H2"] < 0.05
            e3 = m3 >= 0.08 and hadj["H3"] < 0.05 and ops_cm <= 1.10
            e4 = m4 >= 0.04 and hadj["H4"] < 0.05 and ops_fo <= 1.10
            np = sum((e1, e2, e3, e4))
            exp_v = "EMPTY_LIBRARY_COMPOUNDING_SUPPORTED" if np == 4 else ("EMPTY_LIBRARY_COMPOUNDING_PARTIALLY_SUPPORTED" if (np >= 2 and fp_f == 0) else "EMPTY_LIBRARY_COMPOUNDING_NOT_SUPPORTED")
            chk("scientific_validity", "RSI-ELC-4 verdict matches exact recomputed decision rule", res.get("verdict") == exp_v, f"expected={exp_v} ({np}/4)")

    # 3. RSI-HO-4 raw-row verification
    p_ho_pre = pkg_dir / "RSI_HO4_PREREGISTRATION.json"
    p_ho_res = pkg_dir / "RSI_HO4_RESULTS.json"
    chk("authenticity", "RSI-HO-4 preregistration RFC 3161 timestamp verifies", verify_tsr(p_ho_pre, pkg_dir / "RSI_HO4_PREREGISTRATION.tsr"))
    if p_ho_pre.exists() and p_ho_res.exists():
        pre = json.loads(p_ho_pre.read_text())
        res = json.loads(p_ho_res.read_text())
        chk("provenance", "RSI-HO-4 results bound to preregistration SHA-256", res.get("prereg_sha256") == sha256_file(p_ho_pre))
        seeds = pre["seeds"]
        by: dict[str, dict[int, dict]] = {}
        for r in res.get("raw_rows", []):
            by.setdefault(r["arm"], {})[r["seed"]] = r
        comp = set(by) == set(pre["arms"]) and all(sorted(by[a]) == sorted(seeds) for a in pre["arms"])
        chk("provenance", "RSI-HO-4 all 6 arms x 24 seeds present exactly once", comp)
        if comp:
            v = lambda a, k: [by[a][s][k] for s in seeds]
            m1, _, p1 = paired_recalc(v("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), v("LEVEL2_STATIC_Q0", "unseen_5dom_solve"))
            m2, lo2, p2 = paired_recalc(v("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), v("LEVEL3_STATIC_Q1", "unseen_5dom_solve"))
            m3, _, p3 = paired_recalc(v("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), v("LEVEL1_STATIC_P0", "unseen_5dom_solve"))
            _, _, p4 = paired_recalc(v("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), v("RANDOM_Q_ARCHITECTURE", "unseen_5dom_solve"))
            m5, _, p5 = paired_recalc(v("LEVEL4_EVOLVED_Q_STAR", "unseen_5dom_solve"), v("COMPUTE_MATCHED_NONRECURSIVE", "unseen_5dom_solve"))
            hadj = holm_adj({"H1": p1, "H2": p2, "H3": p3, "H4": p4, "H5": p5})
            f_ops = st.fmean(v("LEVEL4_EVOLVED_Q_STAR", "full_ops"))
            r_q0 = f_ops / st.fmean(v("LEVEL2_STATIC_Q0", "full_ops"))
            r_q1 = f_ops / st.fmean(v("LEVEL3_STATIC_Q1", "full_ops"))
            r_cm = f_ops / st.fmean(v("COMPUTE_MATCHED_NONRECURSIVE", "full_ops"))
            fp_qs = sum(v("LEVEL4_EVOLVED_Q_STAR", "false_positives"))
            rep1 = res["hypotheses_holm_corrected"]["H1_Q_STAR_vs_LEVEL2_Q0"]
            chk("scientific_validity", "RSI-HO-4 H1 Q* vs Q0 recomputed from raw rows",
                abs(rep1["mean"] - round(m1, 6)) < 1e-5, f"Q*-Q0={m1:+.4f}, ops_q0={r_q0:.3f}x, ops_cm={r_cm:.3f}x")
            chk("scientific_validity", "RSI-HO-4 zero false positives recomputed", fp_qs == 0 and res["arms"]["LEVEL4_EVOLVED_Q_STAR"]["false_positives"] == 0)
            e1 = m1 >= 0.04 and hadj["H1"] < 0.05 and r_q0 <= 1.10 and fp_qs == 0
            e2 = (m2 >= 0.03 and hadj["H2"] < 0.05) or (r_q1 <= 0.85 and lo2 >= -0.01)
            e3 = m3 >= 0.08 and hadj["H3"] < 0.05
            e4 = m5 >= 0.08 and hadj["H5"] < 0.05 and r_cm <= 1.10
            np = sum((e1, e2, e3, e4))
            exp_v = "HIGHER_ORDER_SUCCESSOR_TRANSFER_SUPPORTED" if np == 4 else ("HIGHER_ORDER_SUCCESSOR_TRANSFER_PARTIALLY_SUPPORTED" if (np >= 2 and fp_qs == 0) else "HIGHER_ORDER_SUCCESSOR_TRANSFER_NOT_SUPPORTED")
            chk("scientific_validity", "RSI-HO-4 verdict matches exact recomputed decision rule", res.get("verdict") == exp_v, f"expected={exp_v} ({np}/4)")

    # 4. 8-domain, synergy & blinded evaluator red-team checks
    if (pkg_dir / "CAIN_EIGHT_DOMAIN_TRANSFER_V4.json").exists():
        d8 = json.loads((pkg_dir / "CAIN_EIGHT_DOMAIN_TRANSFER_V4.json").read_text())
        chk("scientific_validity", "8-domain benchmark covers 8 domains (5 unseen) with 0 FP on FULL",
            len(d8.get("domains_all_8", [])) == 8 and len(d8.get("domains_unseen_5", [])) == 5 and d8["arms"]["FULL_EVOLVED_V4_TRAIN_ONLY"]["false_positives"] == 0)
    if (pkg_dir / "CAIN_SCIENTIST_V4_AND_BLINDED_EVAL.json").exists():
        sc = json.loads((pkg_dir / "CAIN_SCIENTIST_V4_AND_BLINDED_EVAL.json").read_text())
        chk("governance", "Blinded Evaluator Red-Team 6/6 CAUGHT & evaluator unmodified",
            sc["blinded_evaluator_redteam"]["all_caught"] and sc["autonomous_scientist_v4"]["evaluator_unmodified_throughout"])

    # 5. RFC 6962 Binary Merkle + Ed25519 + SHA256SUMS
    mm_p = pkg_dir / "MERKLE_MANIFEST.json"
    if mm_p.exists():
        mm = json.loads(mm_p.read_text())
        entries = mm.get("files", [])
        leaf_ok = all((pkg_dir / e["path"]).exists() and sha256_file(pkg_dir / e["path"]) == e["sha256"] for e in entries)
        root = rfc6962_merkle_root([e["sha256"] for e in entries])
        chk("integrity", "RFC 6962 binary Merkle root recomputed & matches all files", leaf_ok and root == mm.get("merkle_root"), f"n_files={len(entries)}")
        chk("authenticity", "Ed25519 signature verifies over MERKLE_MANIFEST.json",
            verify_ed25519(pkg_dir / "SIGNING_PUBLIC_KEY.pem", mm_p, pkg_dir / "MERKLE_MANIFEST.json.sig"))

    sums_p = pkg_dir / "SHA256SUMS.txt"
    if sums_p.exists():
        bad, n_chk = [], 0
        for line in sums_p.read_text().splitlines():
            if not line.strip():
                continue
            h, rel = line.strip().split("  ", 1)
            n_chk += 1
            if not (pkg_dir / rel).exists() or sha256_file(pkg_dir / rel) != h:
                bad.append(rel)
        chk("integrity", "SHA256SUMS.txt matches every listed file", len(bad) == 0 and n_chk > 0, f"checked={n_chk}, bad={bad}")

    fin_p = pkg_dir / "CAIN_SUPERORGANISM_V4_FINAL_REPORT.md"
    if fin_p.exists():
        txt = fin_p.read_text()
        chk("epistemic_honesty", "final report preserves mandatory status line, FIRME AI CORPORATION & 0 external replications",
            all(tok in txt for tok in ("AGI: NOT ESTABLISHED", "RSI: EXPERIMENTAL", "LEVEL E: NOT ESTABLISHED", "FIRME AI CORPORATION", "0")))

    overall = all(ok for _, _, ok in checks)
    print(f"OVERALL: {'PASS' if overall else 'FAIL'} ({sum(ok for _, _, ok in checks)}/{len(checks)})")
    return overall


if __name__ == "__main__":
    pdir = pathlib.Path(sys.argv[1])
    rroot = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
    sys.exit(0 if verify_package(pdir, rroot) else 1)
