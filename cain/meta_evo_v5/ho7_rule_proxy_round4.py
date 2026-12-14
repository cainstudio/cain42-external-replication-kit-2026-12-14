"""Round-4: a simple structural rule proxy, frozen before board, tested out-of-sample."""
from __future__ import annotations
import hashlib,json,math,multiprocessing as mp,pathlib,statistics as st,time
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon,tsr_stamp
REPO=pathlib.Path("/root/cain-studio-platform"); OUT=REPO/"CAIN42_RSI_HO7_2026-12-12"
STATUS="AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"; CM_REF=25852.1
def A(n,k,seq,ar,ag,cand,th,pl,mode): return {"name":n,"level":4,"mechanism":"ho7_round4",
 "screen_mode":mode,"screen_k":k,"sequential_racing":seq,"max_arity":ar,
 "agnostic_synergy":ag,"cumulative_refine":True,"thompson_bandit":th,
 "plateau_early_stop":pl,"cand_cap":cand}
NEW=[
 A("S_A",4,False,1,True,8,True,True,"entropy_strata"),
 A("S_B",6,False,1,True,10,True,True,"entropy_strata"),
 A("S_C",3,True,2,True,8,True,True,"interleaved_fixed"),
 A("S_D",5,False,2,True,10,False,True,"entropy_strata"),
 A("S_E",2,False,1,True,6,True,True,"entropy_strata"),
 A("S_F",7,False,1,True,12,True,False,"interleaved_fixed"),
 A("S_G",4,False,3,False,8,False,True,"full_batch"),
 A("S_H",6,True,3,False,12,True,False,"interleaved_fixed"),
 A("S_I",3,False,2,False,8,True,True,"entropy_strata"),
 A("S_J",5,False,1,True,10,True,True,"entropy_strata"),
]
def cap_rule(a):
 # Simple rule learned from rounds 1-3 development boards.
 base = 1.0*a["agnostic_synergy"] + 0.5*a["thompson_bandit"] + 0.3*(not a["sequential_racing"])
 base += 0.05*a["screen_k"] - 0.03*a["cand_cap"] + 0.1*a["plateau_early_stop"]
 return base
def eligible(a):
 # Conservative structural compute bound.
 return a["cand_cap"]<=10 and a["screen_k"]<=6 and a["max_arity"]<=2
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
 cp={a["name"]:round(cap_rule(a),4) for a in NEW}; elig=[n for n in cp if eligible(next(a for a in NEW if a["name"]==n))]
 ptop=max(elig,key=lambda n:cp[n])
 seeds=[998001+i for i in range(8)]; t0=time.time()
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool: rows=pool.map(bjob,[(a["name"],s) for a in NEW for s in seeds])
 by={}
 for r in rows: by.setdefault(r["name"],[]).append(r)
 board={n:round(st.fmean(x["solve"] for x in rs),6) for n,rs in by.items()}
 actual_ops={n:round(st.fmean(x["ops"] for x in rs),1) for n,rs in by.items()}
 elig_actual=[n for n in board if actual_ops[n]<=1.10*CM_REF]
 btop=max(elig_actual,key=lambda n:board[n]) if elig_actual else max(board,key=board.get)
 rho=round(pear(rank([cp[n] for n in board]),rank([board[n] for n in board])),4)
 payload={"schema":"cain42.rsi_ho7.rule_proxy_round4.v1","generated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "status_line":STATUS,"architectures":NEW,"cap_proxy":cp,"board":board,"actual_ops":actual_ops,
  "cm_ref_ops":CM_REF,"proxy_selected":ptop,"board_selected_within_budget":btop,
  "top1_match":ptop==btop,"cap_proxy_spearman":rho,"board_seeds":seeds,"raw_board_rows":rows,"wall_seconds":round(time.time()-t0,1)}
 (OUT/"RSI_HO7_RULE_PROXY_ROUND4.json").write_text(json.dumps(payload,indent=2)+"\n")
 print(json.dumps({k:payload[k] for k in ["proxy_selected","board_selected_within_budget","top1_match","cap_proxy_spearman","cap_proxy","board","actual_ops"]},indent=1))
 if ptop!=btop: return
 dr=get_drand_beacon(); b=bytes.fromhex(dr["randomness"]); ss=[]; i=0
 while len(ss)<48:
  s=int.from_bytes(hashlib.sha256(b+b"ho7r4"+i.to_bytes(4,"big")).digest()[:4],"big")%90000+2000000
  if s not in ss: ss.append(s)
  i+=1
 sel=next(a for a in NEW if a["name"]==ptop)
 pre={"schema":"cain42.rsi_ho7.rule_proxy_round4_confirm.v1","status_line":STATUS,"frozen_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "selected_arch":sel,"cap_proxy":cp,"board":board,"board_seeds":seeds,"n_seeds":48,"randomness_beacon":dr,"seeds":ss,
  "primary":{"contrast":"PROXY_SELECTED - COMPUTE_MATCHED","sesoi":0.03,"max_ops_ratio":1.10,"require_zero_fp":True}}
 pp=OUT/"RSI_HO7_RULE_PROXY_ROUND4_PREREGISTRATION.json"; pp.write_text(json.dumps(pre,indent=2)+"\n"); ts_ok,tsa=tsr_stamp(pp)
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool: cr=pool.map(cjob,[("PROXY_SELECTED",s,sel) for s in ss]+[("COMPUTE_MATCHED",s,sel) for s in ss])
 cb={}
 for r in cr:
  if "error" not in r: cb.setdefault(r["arm"],{})[r["seed"]]=r
 v=lambda a:[cb[a][s]["unseen_5dom_solve"] for s in ss]; d=[x-y for x,y in zip(v("PROXY_SELECTED"),v("COMPUTE_MATCHED"))]
 m,sd=st.fmean(d),st.stdev(d); se=sd/math.sqrt(len(d)); q=2.010
 ops=st.fmean(cb["PROXY_SELECTED"][s]["full_ops"] for s in ss)/st.fmean(cb["COMPUTE_MATCHED"][s]["full_ops"] for s in ss)
 fp=sum(cb["PROXY_SELECTED"][s]["false_positives"] for s in ss)
 passed=bool(m>=0.03 and m-q*se>0 and ops<=1.10 and fp==0)
 payload["confirm"]={"selected":ptop,"mean_diff":round(m,6),"ci95":[round(m-q*se,6),round(m+q*se,6)],"ops_ratio":round(ops,4),"fp":fp,"rfc3161_verified":ts_ok,"tsa":tsa,"verdict":"RULE_PROXY_SUPPORTED" if passed else "RULE_PROXY_NOT_SUPPORTED"}
 payload["raw_confirm_rows"]=cr
 (OUT/"RSI_HO7_RULE_PROXY_ROUND4.json").write_text(json.dumps(payload,indent=2)+"\n")
 print(json.dumps(payload["confirm"],indent=1))
if __name__=="__main__": main()
