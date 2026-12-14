"""Round-2 proxy validation: proxy learned from round-1 board, tested out-of-sample."""
from __future__ import annotations
import hashlib,json,math,multiprocessing as mp,pathlib,statistics as st,time
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon,tsr_stamp
REPO=pathlib.Path("/root/cain-studio-platform"); OUT=REPO/"CAIN42_RSI_HO7_2026-12-12"
STATUS="AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
def A(n,k,seq,ar,ag,cand,th,pl,mode): return {"name":n,"level":4,"mechanism":"ho7_round2",
 "screen_mode":mode,"screen_k":k,"sequential_racing":seq,"max_arity":ar,
 "agnostic_synergy":ag,"cumulative_refine":True,"thompson_bandit":th,
 "plateau_early_stop":pl,"cand_cap":cand}
NEW=[
 A("R2_A",2,False,1,True,8,True,True,"entropy_strata"),
 A("R2_B",8,False,1,True,8,True,True,"entropy_strata"),
 A("R2_C",4,False,2,True,12,True,False,"interleaved_fixed"),
 A("R2_D",6,False,2,True,16,True,True,"entropy_strata"),
 A("R2_E",3,True,2,True,10,True,True,"entropy_strata"),
 A("R2_F",5,True,3,False,12,False,False,"interleaved_fixed"),
 A("R2_G",2,False,3,False,6,False,True,"full_batch"),
 A("R2_H",7,False,1,False,10,False,False,"interleaved_fixed"),
 A("R2_I",4,False,3,True,6,False,True,"entropy_strata"),
 A("R2_J",6,True,1,True,14,True,False,"interleaved_fixed"),
]
def proxy2(a):
 # Learned from round-1 board only (correlations), frozen before round-2 board.
 return (0.30*a["screen_k"] -0.80*a["sequential_racing"] +0.60*a["agnostic_synergy"]
         +0.50*a["thompson_bandit"] +0.10*a["plateau_early_stop"]
         +0.10*a["max_arity"] -0.05*a["cand_cap"])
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
 ps={a["name"]:round(proxy2(a),4) for a in NEW}; ptop=max(ps,key=ps.get)
 seeds=[996001+i for i in range(8)]; t0=time.time()
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as p: rows=p.map(bjob,[(a["name"],s) for a in NEW for s in seeds])
 by={}
 for r in rows: by.setdefault(r["name"],[]).append(r)
 board={n:round(st.fmean(x["solve"] for x in rs),6) for n,rs in by.items()}
 btop=max(board,key=board.get); rho=round(pear(rank([ps[n] for n in board]),rank([board[n] for n in board])),4)
 match=ptop==btop
 payload={"schema":"cain42.rsi_ho7.proxy_round2.v1","generated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "status_line":STATUS,"architectures":NEW,"proxy_scores":ps,"board_scores":board,
  "proxy_top1":ptop,"board_top1":btop,"top1_match":match,"spearman_rho":rho,
  "board_seeds":seeds,"raw_board_rows":rows,"wall_seconds":round(time.time()-t0,1)}
 (OUT/"RSI_HO7_PROXY_ROUND2.json").write_text(json.dumps(payload,indent=2)+"\n")
 print(json.dumps({"proxy_top1":ptop,"board_top1":btop,"match":match,"spearman":rho,"proxy":ps,"board":board},indent=1))
 if not match: return
 dr=get_drand_beacon(); b=bytes.fromhex(dr["randomness"]); ss=[]; i=0
 while len(ss)<48:
  s=int.from_bytes(hashlib.sha256(b+b"ho7r2"+i.to_bytes(4,"big")).digest()[:4],"big")%90000+1700000
  if s not in ss: ss.append(s)
  i+=1
 sel=next(a for a in NEW if a["name"]==ptop)
 pre={"schema":"cain42.rsi_ho7.proxy_round2_confirm.v1","status_line":STATUS,"frozen_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "selected_arch":sel,"proxy_scores":ps,"board_scores":board,"board_seeds":seeds,"n_seeds":48,"randomness_beacon":dr,"seeds":ss,
  "primary":{"contrast":"PROXY_SELECTED - COMPUTE_MATCHED","sesoi":0.03,"max_ops_ratio":1.10,"require_zero_fp":True}}
 pp=OUT/"RSI_HO7_PROXY_ROUND2_PREREGISTRATION.json"; pp.write_text(json.dumps(pre,indent=2)+"\n"); ts_ok,tsa=tsr_stamp(pp)
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as p: cr=p.map(cjob,[("PROXY_SELECTED",s,sel) for s in ss]+[("COMPUTE_MATCHED",s,sel) for s in ss])
 cb={}
 for r in cr:
  if "error" not in r: cb.setdefault(r["arm"],{})[r["seed"]]=r
 v=lambda a:[cb[a][s]["unseen_5dom_solve"] for s in ss]; d=[x-y for x,y in zip(v("PROXY_SELECTED"),v("COMPUTE_MATCHED"))]
 m,sd=st.fmean(d),st.stdev(d); se=sd/math.sqrt(len(d)); q=2.010
 ops=st.fmean(cb["PROXY_SELECTED"][s]["full_ops"] for s in ss)/st.fmean(cb["COMPUTE_MATCHED"][s]["full_ops"] for s in ss)
 fp=sum(cb["PROXY_SELECTED"][s]["false_positives"] for s in ss)
 passed=bool(m>=0.03 and m-q*se>0 and ops<=1.10 and fp==0)
 payload["confirm"]={"selected":ptop,"mean_diff":round(m,6),"ci95":[round(m-q*se,6),round(m+q*se,6)],"ops_ratio":round(ops,4),"fp":fp,"rfc3161_verified":ts_ok,"tsa":tsa,"verdict":"PROXY_R2_SUPPORTED" if passed else "PROXY_R2_NOT_SUPPORTED"}
 payload["raw_confirm_rows"]=cr
 (OUT/"RSI_HO7_PROXY_ROUND2.json").write_text(json.dumps(payload,indent=2)+"\n")
 print(json.dumps(payload["confirm"],indent=1))
if __name__=="__main__": main()
