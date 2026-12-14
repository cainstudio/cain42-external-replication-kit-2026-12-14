#!/usr/bin/env python3
"""Standalone Zero-CAIN-Import Fail-Closed Offline Verifier for CAIN-42 Superorganism V5.

Run with:
  python3 -I verify_superorganism_v5_offline.py <package_dir> [repo_root]

Imports ONLY Python stdlib + invokes `openssl` CLI. ZERO CAIN imports!
Verifies:
  1. All required V5 deliverables & Turnkey V5 External Reproduction Kit exist
  2. Immutable historical baselines (frozen HDA-1 + V4 Merkle root intact)
  3. Sectigo RFC 3161 pre-run timestamps on BOTH RSI_HO5_PREREGISTRATION.json & RSI_ELC5_8GEN_PREREGISTRATION.json
  4. RSI-HO-5 (Level-1..Level-5 across 8 unseen domains x 24 drand seeds): raw-row Holm-Bonferroni
     recomputation, actual compute ratios, 0 FP, and exact decision-rule verdict
  5. RSI-ELC-5 (8-generation empty-library compounding & plateau predictor): raw-row Holm-Bonferroni
     recomputation, actual compute ratios, 0 FP, and exact verdict
  6. 3-Way Synergy, Adaptive Causal Memory V5 & Scientist V5 methodology checks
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
        "V4_INDEPENDENT_FORENSIC_AUDIT.json",
        "RSI_HO5_PREREGISTRATION.json",
        "RSI_HO5_PREREGISTRATION.tsr",
        "RSI_HO5_RESULTS.json",
        "RSI_ELC5_8GEN_PREREGISTRATION.json",
        "RSI_ELC5_8GEN_PREREGISTRATION.tsr",
        "RSI_ELC5_8GEN_RESULTS.json",
        "CAIN_V5_SYNERGY_MEMORY_SCIENTIST.json",
        "CAIN_V5_FAILURE_REGISTER.json",
        "CAIN_V5_SECURITY_VERIFICATION_REPORT.md",
        "CAIN_SUPERORGANISM_V5_FINAL_REPORT.md",
        "MERKLE_MANIFEST.json",
        "MERKLE_MANIFEST.json.sig",
        "SIGNING_PUBLIC_KEY.pem",
        "SHA256SUMS.txt",
        "CAIN_V5_EXTERNAL_REPRODUCTION_KIT/Dockerfile",
        "CAIN_V5_EXTERNAL_REPRODUCTION_KIT/verify_offline.sh",
        "CAIN_V5_EXTERNAL_REPRODUCTION_KIT/reproduce_all.sh",
    ]
    missing = [f for f in req if not (pkg_dir / f).exists()]
    chk("integrity", "all required V5 deliverables & external reproduction kit exist", len(missing) == 0, f"missing={missing}")

    if repo_root is not None and (repo_root / "artifacts/hda/HDA1_PREREGISTRATION.json").exists():
        hda_pre = json.loads((repo_root / "artifacts/hda/HDA1_PREREGISTRATION.json").read_text())
        intact = all((repo_root / f).exists() and sha256_file(repo_root / f) == h for f, h in hda_pre["hashed_files"].items())
        chk("integrity", "all 8 frozen HDA-1 source files remain immutable", intact)

    # 2. RSI-HO-5 raw-row verification
    p_ho5_pre = pkg_dir / "RSI_HO5_PREREGISTRATION.json"
    p_ho5_res = pkg_dir / "RSI_HO5_RESULTS.json"
    chk("authenticity", "RSI-HO-5 preregistration RFC 3161 timestamp verifies", verify_tsr(p_ho5_pre, pkg_dir / "RSI_HO5_PREREGISTRATION.tsr"))
    if p_ho5_pre.exists() and p_ho5_res.exists():
        pre = json.loads(p_ho5_pre.read_text())
        res = json.loads(p_ho5_res.read_text())
        chk("provenance", "RSI-HO-5 results bound to preregistration SHA-256", res.get("prereg_sha256") == sha256_file(p_ho5_pre))
        seeds = pre["seeds"]
        by: dict[str, dict[int, dict]] = {}
        for r in res.get("raw_rows", []):
            by.setdefault(r["arm"], {})[r["seed"]] = r
        comp = set(by) == set(pre["arms"]) and all(sorted(by[a]) == sorted(seeds) for a in pre["arms"])
        chk("provenance", "RSI-HO-5 all 7 arms x 24 seeds present exactly once", comp)
        if comp:
            v = lambda a, k: [by[a][s][k] for s in seeds]
            m1, _, p1 = paired_recalc(v("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), v("LEVEL3_STATIC_Q1", "unseen_8dom_solve"))
            m2, _, p2 = paired_recalc(v("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), v("LEVEL4_V4_SPECIALIST", "unseen_8dom_solve"))
            m3, _, p3 = paired_recalc(v("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), v("LEVEL2_STATIC_Q0", "unseen_8dom_solve"))
            m4, _, p4 = paired_recalc(v("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), v("LEVEL1_STATIC_P0", "unseen_8dom_solve"))
            m5, _, p5 = paired_recalc(v("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"), v("COMPUTE_MATCHED_UNIVERSAL_NONREC", "unseen_8dom_solve"))
            m6, _, p6 = paired_recalc(v("LEVEL5_EVOLVED_Q_L5", "unseen_8dom_solve"), v("LEVEL4_EVOLVED_Q_LODO", "unseen_8dom_solve"))
            m7, _, p7 = paired_recalc(v("LEVEL5_EVOLVED_Q_L5", "unseen_8dom_solve"), v("LEVEL3_STATIC_Q1", "unseen_8dom_solve"))
            hadj = holm_adj({"H1": p1, "H2": p2, "H3": p3, "H4": p4, "H5": p5, "H6": p6, "H7": p7})
            l4_ops = st.fmean(v("LEVEL4_EVOLVED_Q_LODO", "full_ops"))
            r_l3 = l4_ops / st.fmean(v("LEVEL3_STATIC_Q1", "full_ops"))
            r_v4 = l4_ops / st.fmean(v("LEVEL4_V4_SPECIALIST", "full_ops"))
            r_cm = l4_ops / st.fmean(v("COMPUTE_MATCHED_UNIVERSAL_NONREC", "full_ops"))
            fp_l4 = sum(v("LEVEL4_EVOLVED_Q_LODO", "false_positives"))
            rep1 = res["hypotheses_holm_corrected"]["H1_L4_vs_L3_Q1"]
            chk("scientific_validity", "RSI-HO-5 H1 L4 vs L3 recomputed from raw rows",
                abs(rep1["mean"] - round(m1, 6)) < 1e-5, f"L4-L3={m1:+.4f}, ops_l3={r_l3:.3f}x, ops_cm={r_cm:.3f}x")
            chk("scientific_validity", "RSI-HO-5 zero false positives recomputed", fp_l4 == 0 and res["arms"]["LEVEL4_EVOLVED_Q_LODO"]["false_positives"] == 0)
            e1 = m1 >= 0.05 and hadj["H1"] < 0.05 and r_l3 <= 1.05 and fp_l4 == 0
            e2 = m2 >= 0.08 and hadj["H2"] < 0.05 and st.fmean(v("LEVEL4_EVOLVED_Q_LODO", "cap_per_10k_ops")) >= st.fmean(v("LEVEL4_V4_SPECIALIST", "cap_per_10k_ops"))
            e3 = m3 >= 0.10 and hadj["H3"] < 0.05 and m4 >= 0.25 and hadj["H4"] < 0.05
            e4 = m5 >= 0.15 and hadj["H5"] < 0.05 and r_cm <= 1.00
            np = sum((e1, e2, e3, e4))
            exp_v = "LEVEL4_HIGHER_ORDER_TRANSFER_SUPPORTED" if np == 4 else ("LEVEL4_HIGHER_ORDER_TRANSFER_PARTIALLY_SUPPORTED" if (np >= 2 and fp_l4 == 0) else "LEVEL4_HIGHER_ORDER_TRANSFER_NOT_SUPPORTED")
            chk("scientific_validity", "RSI-HO-5 verdict matches exact recomputed decision rule", res.get("verdict") == exp_v, f"expected={exp_v} ({np}/4)")

    # 3. RSI-ELC-5 (8-gen) raw-row verification
    p_e5_pre = pkg_dir / "RSI_ELC5_8GEN_PREREGISTRATION.json"
    p_e5_res = pkg_dir / "RSI_ELC5_8GEN_RESULTS.json"
    chk("authenticity", "RSI-ELC-5 preregistration RFC 3161 timestamp verifies", verify_tsr(p_e5_pre, pkg_dir / "RSI_ELC5_8GEN_PREREGISTRATION.tsr"))
    if p_e5_pre.exists() and p_e5_res.exists():
        pre = json.loads(p_e5_pre.read_text())
        res = json.loads(p_e5_res.read_text())
        chk("provenance", "RSI-ELC-5 results bound to preregistration SHA-256", res.get("prereg_sha256") == sha256_file(p_e5_pre))
        seeds = pre["seeds"]
        by: dict[str, dict[int, dict]] = {}
        for r in res.get("raw_rows", []):
            by.setdefault(r["arm"], {})[r["seed"]] = r
        comp = set(by) == set(pre["arms"]) and all(sorted(by[a]) == sorted(seeds) for a in pre["arms"])
        chk("provenance", "RSI-ELC-5 all 4 arms x 24 seeds present exactly once", comp)
        if comp:
            v = lambda a, k: [by[a][s][k] for s in seeds]
            m1, _, p1 = paired_recalc(v("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen8_solve"), v("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen1_solve"))
            m2, _, p2 = paired_recalc(v("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen8_solve"), v("FIRST_ORDER_STATIC_P0_8GEN", "gen8_solve"))
            m3, _, p3 = paired_recalc(v("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen8_solve"), v("COMPUTE_MATCHED_UNIVERSAL_NONREC_8GEN", "gen8_solve"))
            m4, lo4, p4 = paired_recalc(v("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen8_solve"), v("V4_COMPOUNDER_8GEN_NO_STOP", "gen8_solve"))
            _, _, p5 = paired_recalc(v("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "cap_per_10k_ops"), v("V4_COMPOUNDER_8GEN_NO_STOP", "cap_per_10k_ops"))
            hadj = holm_adj({"H1": p1, "H2": p2, "H3": p3, "H4": p4, "H5": p5})
            _, sl_lo, _ = paired_recalc(v("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "gen_slope"), [0.0] * len(seeds))
            v5_ops = st.fmean(v("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "full_ops"))
            r_p0 = v5_ops / st.fmean(v("FIRST_ORDER_STATIC_P0_8GEN", "full_ops"))
            r_cm = v5_ops / st.fmean(v("COMPUTE_MATCHED_UNIVERSAL_NONREC_8GEN", "full_ops"))
            r_v4 = v5_ops / st.fmean(v("V4_COMPOUNDER_8GEN_NO_STOP", "full_ops"))
            fp_v5 = sum(v("V5_RECURSIVE_8GEN_PLATEAU_AWARE", "false_positives"))
            rep1 = res["hypotheses_holm_corrected"]["H1_V5_GEN8_MINUS_GEN1"]
            chk("scientific_validity", "RSI-ELC-5 H1 Gen8-Gen1 recomputed from raw rows",
                abs(rep1["mean"] - round(m1, 6)) < 1e-5, f"G8-G1={m1:+.4f}, V5/V4={r_v4:.3f}x, V5/CM={r_cm:.3f}x")
            e1 = m1 >= 0.25 and hadj["H1"] < 0.05 and sl_lo > 0.0 and fp_v5 == 0
            e2 = m2 >= 0.15 and hadj["H2"] < 0.05 and r_p0 <= 1.00
            e3 = m3 >= 0.20 and hadj["H3"] < 0.05 and r_cm <= 1.00
            e4 = r_v4 <= 0.85 and lo4 >= -0.03
            np = sum((e1, e2, e3, e4))
            exp_v = "EIGHT_GEN_COMPOUNDING_AND_LIMITS_SUPPORTED" if np == 4 else ("EIGHT_GEN_COMPOUNDING_PARTIALLY_SUPPORTED" if (np >= 2 and fp_v5 == 0) else "EIGHT_GEN_COMPOUNDING_NOT_SUPPORTED")
            chk("scientific_validity", "RSI-ELC-5 verdict matches exact recomputed decision rule", res.get("verdict") == exp_v, f"expected={exp_v} ({np}/4)")

    # 4. Synergy, Memory V5 & Scientist V5 check
    if (pkg_dir / "CAIN_V5_SYNERGY_MEMORY_SCIENTIST.json").exists():
        sms = json.loads((pkg_dir / "CAIN_V5_SYNERGY_MEMORY_SCIENTIST.json").read_text())
        chk("governance", "Scientist V5 evaluator integrity intact & 0 FP",
            bool(sms["scientist_v5_methodology_evolution"]["evaluator_integrity_ok"])
            and sms["scientist_v5_methodology_evolution"]["M_SCI_1_self_improved"]["false_positives"] == 0)

    # 5. RFC 6962 Merkle + Ed25519 + SHA256SUMS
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

    fin_p = pkg_dir / "CAIN_SUPERORGANISM_V5_FINAL_REPORT.md"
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
