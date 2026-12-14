"""Round-5: cheap two-stage screening (proxy shortlist + 24-run board) vs full 80-run board."""
from __future__ import annotations
import hashlib,json,math,multiprocessing as mp,pathlib,statistics as st,time
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon,tsr_stamp
REPO=pathlib.Path("/root/cain-studio-platform"); OUT=REPO/"CAIN42_RSI_HO7_2026-12-12"
STATUS="AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"; CM_REF=25852.1
def A(n,k,seq,ar,ag,cand,th,pl,mode): return {"name":n,"level":4,"mechanism":"ho7_round5",
 "screen_mode":mode,"screen_k":k,"sequential_racing":seq,"max_arity":ar,
 "agnostic_synergy":ag,"cumulative_refine":True,"thompson_bandit":th,
 "plateau_early_stop":pl,"cand_cap":cand}
NEW=[
 A("T_A",3,False,1,True,8,True,True,"entropy_strata"),
 A("T_B",5,False,2,True,10,True,True,"entropy_strata"),
 A("T_C",4,True,2,True,8,True,False,"interleaved_fixed"),
 A("T_D",2,False,1,True,6,True,True,"entropy_strata"),
 A("T_E",6,False,1,True,10,True,False,"entropy_strata"),
 A("T_F",7,True,3,False,12,False,False,"interleaved_fixed"),
 A("T_G",4,False,3,False,8,False,True,"full_batch"),
 A("T_H",8,False,1,False,10,True,False,"interleaved_fixed"),
 A("T_I",3,False,2,False,8,True,True,"entropy_strata"),
 A("T_J",5,False,1,True,10,True,True,"entropy_strata"),
]
def cap_rule(a):
 return (1.0*a["agnostic_synergy"] +0.5*a["thompson_bandit"] +0.3*(not a["sequential_racing"])
         +0.05*a["screen_k"] -0.03*a["cand_cap"] +0.1*a["plateau_early_stop"])
def bjob(a):
 n,s=a
 try:
  r=run_budgeted((n,s,next(x for x in NEW if x["name"]==n),5200))
  return {"name":n,"seed":s,"solve":r["unseen_5dom_solve"],"ops":r["full_ops"],"fp":r["false_positives"]}
 except Exception as e:
  return {"name":n,"seed":s,"error":f"{type(e).__name__}: {e}"}
def cjob(a):
 l,s,ad=a
 if l=="PROXY_SELECTED": return run_budgeted((l,s,ad,5200))
 r=run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC",s,ad,ad)); r["arm"]="COMPUTE_MATCHED"; return r
def mean_solve(rows,names,seeds):
 vals=[]
 for n in names:
  xs=[r["solve"] for r in rows if r and r.get("name")==n and r.get("seed") in seeds and "solve" in r]
  if xs: vals.append((n,st.fmean(xs)))
 return dict(vals)
def main():
 cp={a["name"]:round(cap_rule(a),4) for a in NEW}
 shortlist=[n for n,_ in sorted(cp.items(),key=lambda kv:-kv[1])[:4]]
 seeds=[999001+i for i in range(8)]; s1,s2=seeds[:4],seeds[4:]
 t0=time.time()
 # Cheap screen: shortlist on s1, top2 on s2.
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool:
  r1=pool.map(bjob,[(n,s) for n in shortlist for s in s1])
 m1=mean_solve(r1,shortlist,s1); top2=[n for n,_ in sorted(m1.items(),key=lambda kv:-kv[1])[:2]]
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool:
  r2=pool.map(bjob,[(n,s) for n in top2 for s in s2])
 m2=mean_solve(r1+r2,top2,seeds); cheap_sel=max(m2,key=m2.get)
 # Full board oracle on all 10 x 8 seeds.
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool:
  rf=pool.map(bjob,[(n,s) for n in [a["name"] for a in NEW] for s in seeds])
 mf=mean_solve(rf,[a["name"] for a in NEW],seeds)
 opsf={n:st.fmean([r["ops"] for r in rf if r and r.get("name")==n and "ops" in r]) for n in mf}
 elig=[n for n in mf if opsf[n]<=1.10*CM_REF]
 full_best=max(elig,key=lambda n:mf[n]) if elig else max(mf,key=mf.get)
 cheap_cost=sum(r["ops"] for r in r1+r2); full_cost=sum(r["ops"] for r in rf)
 match=cheap_sel==full_best
 payload={"schema":"cain42.rsi_ho7.cheap_screen.v1","generated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "status_line":STATUS,"architectures":NEW,"proxy":cp,"shortlist":shortlist,"top2":top2,
  "cheap_selected":cheap_sel,"full_best_within_budget":full_best,"top1_match":match,
  "board_means":mf,"board_ops":opsf,"cheap_board_cost":cheap_cost,"full_board_cost":full_cost,
  "cost_ratio":round(cheap_cost/full_cost,4),"seeds":seeds,"raw_rows":r1+r2+rf,"wall_seconds":round(time.time()-t0,1)}
 (OUT/"RSI_HO7_CHEAP_SCREEN_ROUND5.json").write_text(json.dumps(payload,indent=2)+"\n")
 print(json.dumps({k:payload[k] for k in ["shortlist","top2","cheap_selected","full_best_within_budget","top1_match","cheap_board_cost","full_board_cost","cost_ratio","board_means"]},indent=1))
 if not match: return
 # Confirm cheap-selected vs CM on fresh seeds, charging cheap board cost.
 dr=get_drand_beacon(); b=bytes.fromhex(dr["randomness"]); ss=[]; i=0
 while len(ss)<48:
  s=int.from_bytes(hashlib.sha256(b+b"ho7r5"+i.to_bytes(4,"big")).digest()[:4],"big")%90000+2100000
  if s not in ss: ss.append(s)
  i+=1
 sel=next(a for a in NEW if a["name"]==cheap_sel)
 pre={"schema":"cain42.rsi_ho7.cheap_screen_confirm.v1","status_line":STATUS,"frozen_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
  "selected_arch":sel,"shortlist":shortlist,"board_means":mf,"board_seeds":seeds,"n_seeds":48,"randomness_beacon":dr,"seeds":ss,
  "cheap_board_cost":cheap_cost,"primary":{"contrast":"PROXY_SELECTED - COMPUTE_MATCHED","sesoi":0.03,"max_ops_ratio":1.10,"require_zero_fp":True}}
 pp=OUT/"RSI_HO7_CHEAP_SCREEN_ROUND5_PREREGISTRATION.json"; pp.write_text(json.dumps(pre,indent=2)+"\n"); ts_ok,tsa=tsr_stamp(pp)
 with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool: cr=pool.map(cjob,[("PROXY_SELECTED",s,sel) for s in ss]+[("COMPUTE_MATCHED",s,sel) for s in ss])
 cb={}
 for r in cr:
  if "error" not in r: cb.setdefault(r["arm"],{})[r["seed"]]=r
 v=lambda a:[cb[a][s]["unseen_5dom_solve"] for s in ss]; d=[x-y for x,y in zip(v("PROXY_SELECTED"),v("COMPUTE_MATCHED"))]
 m,sd=st.fmean(d),st.stdev(d); se=sd/math.sqrt(len(d)); q=2.010
 per_task=st.fmean(cb["PROXY_SELECTED"][s]["full_ops"] for s in ss)
 cm_ops=st.fmean(cb["COMPUTE_MATCHED"][s]["full_ops"] for s in ss)
 # amortized full-lifecycle ratio at N=100 and break-even for 1.10
 n100=(cheap_cost+100*per_task)/(100*cm_ops)
 den=1.10*cm_ops-per_task; be=math.ceil(cheap_cost/den) if den>0 else None
 fp=sum(cb["PROXY_SELECTED"][s]["false_positives"] for s in ss)
 passed=bool(m>=0.03 and m-q*se>0 and per_task/cm_ops<=1.10 and fp==0)
 payload["confirm"]={"selected":cheap_sel,"mean_diff":round(m,6),"ci95":[round(m-q*se,6),round(m+q*se,6)],
  "per_task_ops_ratio":round(per_task/cm_ops,4),"fp":fp,"cheap_cost":cheap_cost,
  "full_lifecycle_ratio_N100":round(n100,4),"break_even_N":be,
  "rfc3161_verified":ts_ok,"tsa":tsa,"verdict":"CHEAP_SCREEN_SUPPORTED" if passed else "CHEAP_SCREEN_NOT_SUPPORTED"}
 payload["raw_confirm_rows"]=cr
 (OUT/"RSI_HO7_CHEAP_SCREEN_ROUND5.json").write_text(json.dumps(payload,indent=2)+"\n")
 print(json.dumps(payload["confirm"],indent=1))
if __name__=="__main__": main()
