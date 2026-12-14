"""Confirm compute-constrained proxy candidate R2_G vs CM on fresh seeds."""
from __future__ import annotations
import hashlib,json,math,multiprocessing as mp,pathlib,statistics as st,time
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon,tsr_stamp
REPO=pathlib.Path("/root/cain-studio-platform"); OUT=REPO/"CAIN42_RSI_HO7_2026-12-12"
STATUS="AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
R2G={"name":"R2_G","level":4,"mechanism":"ho7_round2","screen_mode":"full_batch","screen_k":2,
 "sequential_racing":False,"max_arity":3,"agnostic_synergy":False,"cumulative_refine":True,
 "thompson_bandit":False,"plateau_early_stop":True,"cand_cap":6}
def job(a):
 l,s=a
 if l=="R2_G":
  return run_budgeted(("R2_G",s,R2G,5200))
 r=run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC",s,R2G,R2G)); r["arm"]="COMPUTE_MATCHED"; return r
def main():
 dr=get_drand_beacon(); b=bytes.fromhex(dr["randomness"]); ss=[]; i=0
 while len(ss)<48:
  s=int.from_bytes(hashlib.sha256(b+b"ho7r2g"+i.to_bytes(4,"big")).digest()[:4],"big")%90000+1800000
  if s not in ss: ss.append(s)
  i+=1
 pre={"schema":"cain42.rsi_ho7.r2g.v1","status_line":STATUS,"frozen_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "hypothesis":"The compute-constrained proxy candidate R2_G beats the compute-matched nonrecursive control within 1.10x ops.",
  "selected_arch":R2G,"n_seeds":48,"randomness_beacon":dr,"seeds":ss,
  "primary":{"contrast":"R2_G - COMPUTE_MATCHED","sesoi":0.03,"max_ops_ratio":1.10,"require_zero_fp":True}}
 pp=OUT/"RSI_HO7_R2G_PREREGISTRATION.json"; pp.write_text(json.dumps(pre,indent=2)+"\n"); ts_ok,tsa=tsr_stamp(pp)
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool: rows=pool.map(job,[(l,s) for l in ["R2_G","COMPUTE_MATCHED"] for s in ss])
 by={}
 for r in rows:
  if "error" not in r: by.setdefault(r["arm"],{})[r["seed"]]=r
 v=lambda a:[by[a][s]["unseen_5dom_solve"] for s in ss]; d=[x-y for x,y in zip(v("R2_G"),v("COMPUTE_MATCHED"))]
 m,sd=st.fmean(d),st.stdev(d); se=sd/math.sqrt(len(d)); q=2.010
 ops=st.fmean(by["R2_G"][s]["full_ops"] for s in ss)/st.fmean(by["COMPUTE_MATCHED"][s]["full_ops"] for s in ss)
 fp=sum(by["R2_G"][s]["false_positives"] for s in ss)
 passed=bool(m>=0.03 and m-q*se>0 and ops<=1.10 and fp==0)
 res={"schema":"cain42.rsi_ho7.r2g.results.v1","status_line":STATUS,"prereg_sha256":hashlib.sha256(pp.read_bytes()).hexdigest(),
  "rfc3161_verified":ts_ok,"tsa":tsa,"n_seeds":48,
  "arms":{a:{"n":len(rs),"mean":round(st.fmean(r["unseen_5dom_solve"] for r in rs.values()),6),
             "ops":round(st.fmean(r["full_ops"] for r in rs.values()),1),"fp":sum(r["false_positives"] for r in rs.values())} for a,rs in by.items()},
  "mean_diff":round(m,6),"ci95":[round(m-q*se,6),round(m+q*se,6)],"ops_ratio":round(ops,4),"fp":fp,
  "verdict":"PROXY_R2G_SUPPORTED" if passed else "PROXY_R2G_NOT_SUPPORTED","raw_rows":rows}
 (OUT/"RSI_HO7_R2G_RESULTS.json").write_text(json.dumps(res,indent=2)+"\n")
 print(json.dumps({"verdict":res["verdict"],"arms":res["arms"],"diff":res["mean_diff"],"ci":res["ci95"],"ops":res["ops_ratio"],"fp":fp},indent=1))
if __name__=="__main__": main()
