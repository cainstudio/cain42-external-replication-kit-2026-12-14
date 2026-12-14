"""Round-3 fully blind proxy: capability proxy + structural op-cost proxy."""
from __future__ import annotations
import hashlib,json,math,multiprocessing as mp,pathlib,statistics as st,time
import numpy as np
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon,tsr_stamp
REPO=pathlib.Path("/root/cain-studio-platform"); OUT=REPO/"CAIN42_RSI_HO7_2026-12-12"
STATUS="AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"; CM_REF=25852.1
def A(n,k,seq,ar,ag,cand,th,pl,mode): return {"name":n,"level":4,"mechanism":"ho7_round3",
 "screen_mode":mode,"screen_k":k,"sequential_racing":seq,"max_arity":ar,
 "agnostic_synergy":ag,"cumulative_refine":True,"thompson_bandit":th,
 "plateau_early_stop":pl,"cand_cap":cand}
NEW=[
 A("R3_A",2,False,1,True,6,True,True,"entropy_strata"),
 A("R3_B",7,False,1,True,8,True,True,"entropy_strata"),
 A("R3_C",4,False,2,True,10,True,False,"interleaved_fixed"),
 A("R3_D",5,False,1,True,12,True,True,"entropy_strata"),
 A("R3_E",3,True,2,True,8,True,True,"entropy_strata"),
 A("R3_F",6,True,3,False,12,False,False,"interleaved_fixed"),
 A("R3_G",2,False,3,False,6,False,True,"full_batch"),
 A("R3_H",8,False,1,False,10,False,False,"interleaved_fixed"),
 A("R3_I",4,False,3,True,6,False,True,"entropy_strata"),
 A("R3_J",6,True,1,True,14,True,False,"interleaved_fixed"),
]
CAP_COEF=np.array([0.30,-0.80,0.60,0.50,0.10,0.10,-0.05],float)
OPS_COEF=np.array([28104.37,-521.93,-2206.38,-95.09,5035.17,-507.97,370.03,-36.89],float)
def feats(a): return [a["screen_k"],a["sequential_racing"],a["max_arity"],a["agnostic_synergy"],a["thompson_bandit"],a["plateau_early_stop"],a["cand_cap"]]
def cap_proxy(a):
 x=np.array(feats(a),float); return float(x@CAP_COEF)
def ops_proxy(a):
 x=np.array([1]+feats(a),float); return float(x@OPS_COEF)
def rank(xs):
 o=sorted(range(len(xs)),key=lambda i:xs[i]); r=[0]*len(xs); i=0
 while i<len(o):
  j=i
  while j+1<len(o) and xs[o[j+1]]==xs[o[i]]: j+=1
  v=(i+j)/2+1
  for k in range(i,j+1): r[o[k]]=v
  i=j+1
 return r
def pear(x,y):
 mx,my=st.fmean(x),st.fmean(y); num=sum((a-mx)*(b-my) for a,b in zip(x,y)); den=(sum((a-mx)**2 for a in x)*sum((b-my)**2 for b in y))**.5
 return num/den if den else 0
def bjob(a):
 n,s=a; r=run_budgeted((n,s,next(x for x in NEW if x["name"]==n),5200)); return {"name":n,"seed":s,"solve":r["unseen_5dom_solve"],"ops":r["full_ops"],"fp":r["false_positives"]}
def cjob(a):
 l,s,ad=a
 if l=="PROXY_SELECTED": return run_budgeted((l,s,ad,5200))
 r=run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC",s,ad,ad)); r["arm"]="COMPUTE_MATCHED"; return r
def main():
 cp={a["name"]:round(cap_proxy(a),4) for a in NEW}; op={a["name"]:round(ops_proxy(a),1) for a in NEW}
 eligible=[n for n in cp if op[n]<=1.10*CM_REF]; ptop=max(eligible,key=lambda n:cp[n])
 seeds=[997001+i for i in range(8)]; t0=time.time()
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool: rows=pool.map(bjob,[(a["name"],s) for a in NEW for s in seeds])
 by={}
 for r in rows: by.setdefault(r["name"],[]).append(r)
 board={n:round(st.fmean(x["solve"] for x in rs),6) for n,rs in by.items()}
 actual_ops={n:round(st.fmean(x["ops"] for x in rs),1) for n,rs in by.items()}
 eligible_actual=[n for n in board if actual_ops[n]<=1.10*CM_REF]
 btop=max(eligible_actual,key=lambda n:board[n]) if eligible_actual else max(board,key=board.get)
 rho=round(pear(rank([op[n] for n in board]),rank([actual_ops[n] for n in board])),4)
 rho_cap=round(pear(rank([cp[n] for n in board]),rank([board[n] for n in board])),4)
 payload={"schema":"cain42.rsi_ho7.blind_proxy_round3.v1","generated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "status_line":STATUS,"architectures":NEW,"cap_proxy":cp,"ops_proxy":op,"board":board,"actual_ops":actual_ops,
  "cm_ref_ops":CM_REF,"proxy_selected":ptop,"board_selected_within_budget":btop,
  "top1_match":ptop==btop,"ops_proxy_spearman":rho,"cap_proxy_spearman":rho_cap,
  "board_seeds":seeds,"raw_board_rows":rows,"wall_seconds":round(time.time()-t0,1)}
 (OUT/"RSI_HO7_BLIND_PROXY_ROUND3.json").write_text(json.dumps(payload,indent=2)+"\n")
 print(json.dumps({k:payload[k] for k in ["proxy_selected","board_selected_within_budget","top1_match","ops_proxy_spearman","cap_proxy_spearman","cap_proxy","ops_proxy","board","actual_ops"]},indent=1))
 if ptop!=btop: return
 dr=get_drand_beacon(); b=bytes.fromhex(dr["randomness"]); ss=[]; i=0
 while len(ss)<48:
  s=int.from_bytes(hashlib.sha256(b+b"ho7r3"+i.to_bytes(4,"big")).digest()[:4],"big")%90000+1900000
  if s not in ss: ss.append(s)
  i+=1
 sel=next(a for a in NEW if a["name"]==ptop)
 pre={"schema":"cain42.rsi_ho7.blind_proxy_round3_confirm.v1","status_line":STATUS,"frozen_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "selected_arch":sel,"cap_proxy":cp,"ops_proxy":op,"board":board,"board_seeds":seeds,"n_seeds":48,"randomness_beacon":dr,"seeds":ss,
  "primary":{"contrast":"PROXY_SELECTED - COMPUTE_MATCHED","sesoi":0.03,"max_ops_ratio":1.10,"require_zero_fp":True}}
 pp=OUT/"RSI_HO7_BLIND_PROXY_ROUND3_PREREGISTRATION.json"; pp.write_text(json.dumps(pre,indent=2)+"\n"); ts_ok,tsa=tsr_stamp(pp)
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool: cr=pool.map(cjob,[("PROXY_SELECTED",s,sel) for s in ss]+[("COMPUTE_MATCHED",s,sel) for s in ss])
 cb={}
 for r in cr:
  if "error" not in r: cb.setdefault(r["arm"],{})[r["seed"]]=r
 v=lambda a:[cb[a][s]["unseen_5dom_solve"] for s in ss]; d=[x-y for x,y in zip(v("PROXY_SELECTED"),v("COMPUTE_MATCHED"))]
 m,sd=st.fmean(d),st.stdev(d); se=sd/math.sqrt(len(d)); q=2.010
 ops=st.fmean(cb["PROXY_SELECTED"][s]["full_ops"] for s in ss)/st.fmean(cb["COMPUTE_MATCHED"][s]["full_ops"] for s in ss)
 fp=sum(cb["PROXY_SELECTED"][s]["false_positives"] for s in ss)
 passed=bool(m>=0.03 and m-q*se>0 and ops<=1.10 and fp==0)
 payload["confirm"]={"selected":ptop,"mean_diff":round(m,6),"ci95":[round(m-q*se,6),round(m+q*se,6)],"ops_ratio":round(ops,4),"fp":fp,"rfc3161_verified":ts_ok,"tsa":tsa,"verdict":"BLIND_PROXY_SUPPORTED" if passed else "BLIND_PROXY_NOT_SUPPORTED"}
 payload["raw_confirm_rows"]=cr
 (OUT/"RSI_HO7_BLIND_PROXY_ROUND3.json").write_text(json.dumps(payload,indent=2)+"\n")
 print(json.dumps(payload["confirm"],indent=1))
if __name__=="__main__": main()
