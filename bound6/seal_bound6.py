#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, pathlib, subprocess, time
HERE=pathlib.Path(__file__).resolve().parent
KEY=pathlib.Path("/root/.cain-meta-evo-ed25519.pem")
STATUS="AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
ALLOW=["BOUND6_PREREGISTRATION.json","BOUND6_PREREGISTRATION.tsq","BOUND6_PREREGISTRATION.tsr",
       "BOUND6_FREEZE.json","BOUND6_RESULTS.json","BOUND6_STATS.json","REPORT.md","run_bound6.py",
       "verify_bound6_offline.py","VERIFY_LOG.txt"]
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def merkle(hs):
    lv=[hashlib.sha256(b"\x00"+bytes.fromhex(h)).digest() for h in hs]
    while len(lv)>1:
        lv=[hashlib.sha256(b"\x01"+lv[i]+lv[i+1]).digest() if i+1<len(lv) else lv[i] for i in range(0,len(lv),2)]
    return lv[0].hex()
missing=[f for f in ALLOW if not (HERE/f).exists()]
if missing: raise SystemExit(f"missing {missing}")
pub=subprocess.run(["openssl","pkey","-in",str(KEY),"-pubout"],capture_output=True,text=True,check=True).stdout
(HERE/"SIGNING_PUBLIC_KEY.pem").write_text(pub)
entries=[{"path":f,"bytes":(HERE/f).stat().st_size,"sha256":sha(HERE/f)} for f in ALLOW]
root=merkle([e["sha256"] for e in entries]); now=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())
man={"schema":"cain42.rfc6962_merkle_manifest.v1","generated_at":now,"organization":"FIRME AI CORPORATION",
     "status_line":STATUS,"study_dir":HERE.name,"file_count":len(entries),"merkle_root":root,
     "key_disclosure":"Internal Ed25519 key; not an external CA and not a truth claim.","files":entries}
mp=HERE/"MERKLE_MANIFEST.json"; mp.write_text(json.dumps(man,indent=1)+"\n")
sig=HERE/"MERKLE_MANIFEST.json.sig"
subprocess.run(["openssl","pkeyutl","-sign","-rawin","-inkey",str(KEY),"-in",str(mp),"-out",str(sig)],check=True)
v=subprocess.run(["openssl","pkeyutl","-verify","-pubin","-inkey",str(HERE/"SIGNING_PUBLIC_KEY.pem"),
                  "-rawin","-in",str(mp),"-sigfile",str(sig)],capture_output=True,text=True)
ok=v.returncode==0 and "Signature Verified Successfully" in (v.stdout+v.stderr)
if not ok: raise SystemExit("sig fail")
allf=sorted(p for p in HERE.iterdir() if p.is_file() and p.name!="SHA256SUMS.txt")
(HERE/"SHA256SUMS.txt").write_text("".join(f"{sha(p)}  {p.name}\n" for p in allf))
code={r:sha(pathlib.Path("/root/cain-studio-platform")/r) for r in
      ("cain/meta_evo_v10/multi_axis_v2.py","cain/meta_evo_v10/tiered_cover_v2.py",
       "cain/meta_evo_v10/multi_axis.py","cain/meta_evo_v10/tiered_cover.py",
       "cain/meta_evo_v10/label_bound.py","CAIN42_RSI_BOUND6_LADDER_EDGE_2026-12-14/run_bound6.py",
       "CAIN42_RSI_BOUND6_LADDER_EDGE_2026-12-14/verify_bound6_offline.py")}
log={"schema":"cain42.publication_log.v1","generated_at":now,"status_line":STATUS,"directory":HERE.name,
     "sealed_files":len(entries),"merkle_root":root,"signature_verified_locally":ok,"code_hashes":code,
     "external_replications":0,"external_review":"NOT OBTAINED","note":"Internal integrity only."}
(HERE/"PUBLICATION_LOG.json").write_text(json.dumps(log,indent=1)+"\n")
print("sealed",HERE.name,len(entries),root[:16],ok)
