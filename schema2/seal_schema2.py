#!/usr/bin/env python3
"""Seal the RSI-SCHEMA-2 evidence package: RFC-6962 Merkle manifest, internal Ed25519
signature, SHA256SUMS and publication log. Integrity only; not a truth claim."""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import time

HERE = pathlib.Path(__file__).resolve().parent
KEY = pathlib.Path("/root/.cain-meta-evo-ed25519.pem")
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
ALLOW = ["SCHEMA2_PREREGISTRATION.json", "SCHEMA2_PREREGISTRATION.tsq",
         "SCHEMA2_PREREGISTRATION.tsr", "SCHEMA2_FREEZE.json", "SCHEMA2_DEV.json",
         "SCHEMA2_RESULTS.json", "REPORT.md", "run_schema2.py",
         "verify_schema2_offline.py", "VERIFY_LOG.txt", "CHECKPOINT.jsonl",
         "seal_schema2.py"]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def merkle(hexes):
    lv = [hashlib.sha256(b"\x00" + bytes.fromhex(h)).digest() for h in hexes]
    while len(lv) > 1:
        lv = [hashlib.sha256(b"\x01" + lv[i] + lv[i + 1]).digest()
              if i + 1 < len(lv) else lv[i] for i in range(0, len(lv), 2)]
    return lv[0].hex()


def main():
    missing = [f for f in ALLOW if not (HERE / f).exists()]
    if missing:
        raise SystemExit(f"missing: {missing}")
    pub = subprocess.run(["openssl", "pkey", "-in", str(KEY), "-pubout"],
                         capture_output=True, text=True, check=True).stdout
    (HERE / "SIGNING_PUBLIC_KEY.pem").write_text(pub)
    entries = [{"path": f, "bytes": (HERE / f).stat().st_size, "sha256": sha(HERE / f)}
               for f in ALLOW]
    root = merkle([e["sha256"] for e in entries])
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    manifest = {
        "schema": "cain42.rfc6962_merkle_manifest.v1",
        "generated_at": now, "organization": "FIRME AI CORPORATION", "status_line": STATUS,
        "study_dir": HERE.name, "file_count": len(entries),
        "covers_bytes": sum(e["bytes"] for e in entries), "merkle_root": root,
        "key_disclosure": ("Signed with an internal FIRME AI CORPORATION Ed25519 key "
                           "(SIGNING_PUBLIC_KEY.pem). NOT an external CA signature and NOT a "
                           "statement that the scientific claims are true."),
        "files": entries,
    }
    mp = HERE / "MERKLE_MANIFEST.json"
    mp.write_text(json.dumps(manifest, indent=1) + "\n")
    sig = HERE / "MERKLE_MANIFEST.json.sig"
    subprocess.run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", str(KEY),
                    "-in", str(mp), "-out", str(sig)], check=True)
    v = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey",
                        str(HERE / "SIGNING_PUBLIC_KEY.pem"), "-rawin", "-in", str(mp),
                        "-sigfile", str(sig)], capture_output=True, text=True)
    verified = v.returncode == 0 and "Signature Verified Successfully" in (v.stdout + v.stderr)
    if not verified:
        raise SystemExit(f"signature verification failed: {v.stdout}{v.stderr}")
    all_files = sorted(p for p in HERE.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    (HERE / "SHA256SUMS.txt").write_text("".join(f"{sha(p)}  {p.name}\n" for p in all_files))
    code = {f"cain/meta_evo_v10/{f}": sha(pathlib.Path("/root/cain-studio-platform/cain/meta_evo_v10") / f)
            for f in ("validation_probe.py", "schema_critic.py", "validity_gate.py",
                      "separating_certificate.py", "query_or_invent.py")}
    log = {
        "schema": "cain42.publication_log.v1", "generated_at": now, "status_line": STATUS,
        "directory": HERE.name, "sealed_files": len(entries), "merkle_root": root,
        "signature_verified_locally": verified, "code_hashes": code,
        "external_replications": 0, "external_review": "NOT OBTAINED",
        "note": ("Internal integrity only. No external replication. No AGI/RSI/Level-E upgrade. "
                 "The verifier replays every row from the frozen seeds without importing CAIN."),
    }
    (HERE / "PUBLICATION_LOG.json").write_text(json.dumps(log, indent=1) + "\n")
    print("sealed", HERE.name, len(entries), "files", manifest["covers_bytes"], "bytes;",
          "merkle", root, "sig", verified)


if __name__ == "__main__":
    main()
