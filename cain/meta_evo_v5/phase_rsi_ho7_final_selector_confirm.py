"""HO7-FINAL: Q1 meta-5200 selector vs compute-matched nonrecursive control."""
from __future__ import annotations
import hashlib, json, math, multiprocessing as mp, pathlib, statistics as st, time
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed
from cain.meta_evo_v5.lodo_meta_evolver_v5 import V5_BASE_ARCHITECTURES
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, holm_bonferroni, tsr_stamp

REPO=pathlib.Path("/root/cain-studio-platform"); OUT=REPO/"CAIN42_RSI_HO7_2026-12-12"
STATUS="AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N=48

def paired(a,b):
    d=[x-y for x,y in zip(a,b)]; m=st.fmean(d); sd=st.stdev(d); se=sd/math.sqrt(len(d)); q=2.010
    t=m/se if se else float('inf'); p=0.5*math.erfc(t/math.sqrt(2)) if se else (0.0 if m>0 else 1.0)
    return {"n":len(d),"mean":round(m,6),"sd":round(sd,6),"ci95":[round(m-q*se,6),round(m+q*se,6)],
            "p":p,"wins":sum(1 for x in d if x>0),"losses":sum(1 for x in d if x<0)}

def job(a):
    label,seed=a
    try:
        if label=="Q1_META5200":
            r=run_budgeted(("Q1_META5200",seed,V5_BASE_ARCHITECTURES["L3_Q1_COUPLED"],5200))
        elif label=="Q1_STATIC":
            r=run_ho6_arm_seed(("LEVEL3_STATIC_Q1",seed,V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"],V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"]))
            r["arm"]="Q1_STATIC"
        elif label=="HO6_SELECTED":
            r=run_ho6_arm_seed(("Q_STAR_VAL_V5_POOL",seed,V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"],V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"]))
            r["arm"]="HO6_SELECTED"
        elif label=="COMPUTE_MATCHED":
            r=run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC",seed,V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"],V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"]))
            r["arm"]="COMPUTE_MATCHED"
        else: raise ValueError(label)
        return r
    except Exception as e:
        return {"arm":label,"seed":seed,"error":f"{type(e).__name__}: {e}"}

def main():
    dr=get_drand_beacon(); b=bytes.fromhex(dr["randomness"]); seeds=[]; i=0
    while len(seeds)<N:
        s=int.from_bytes(hashlib.sha256(b+b"ho7final"+i.to_bytes(4,"big")).digest()[:4],"big")%90000+1400000
        if s not in seeds: seeds.append(s)
        i+=1
    pre={"schema":"cain42.rsi_ho7.final_selector.v1","status_line":STATUS,
         "study_id":"RSI-HO7-FINAL","frozen_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
         "hypothesis":"The Q1 meta-5200 selector beats the compute-matched nonrecursive control and the HO6 specialist selector on fresh seeds, within 1.10x ops.",
         "arms":["Q1_META5200","Q1_STATIC","HO6_SELECTED","COMPUTE_MATCHED"],
         "n_seeds":N,"randomness_beacon":dr,"seeds":seeds,
         "primary":{"contrast":"Q1_META5200 - COMPUTE_MATCHED","sesoi":0.03,"max_ops_ratio":1.10,"require_zero_fp":True},
         "secondary":[{"contrast":"Q1_META5200 - HO6_SELECTED","sesoi":0.03,"max_ops_ratio":1.10}],
         "multiplicity":"Holm across P1/P2 alpha=0.05",
         "decision_rule":"SUPPORTED iff P1 and P2 mean>=SESOI, CI low>0, ops<=1.10, FP=0, Holm p<0.05. Else NOT_SUPPORTED.",
         "code_hashes":{f:hashlib.sha256((REPO/f).read_bytes()).hexdigest() for f in
            ["cain/meta_evo_v5/ho7_budgeted_runner.py","cain/meta_evo_v5/phase_rsi_ho7_final_selector_confirm.py"]}}
    pre_p=OUT/"RSI_HO7_FINAL_PREREGISTRATION.json"; pre_p.write_text(json.dumps(pre,indent=2)+"\n")
    ts_ok,tsa=tsr_stamp(pre_p)
    jobs=[(l,s) for l in pre["arms"] for s in seeds]
    t0=time.time()
    with mp.get_context("fork").Pool(8,maxtasksperchild=20) as pool: rows=pool.map(job,jobs,chunksize=1)
    wall=round(time.time()-t0,1)
    by={}
    for r in rows:
        if "error" not in r: by.setdefault(r["arm"],{})[r["seed"]]=r
    arms={a:{"n":len(rs),"unseen_mean":round(st.fmean(r["unseen_5dom_solve"] for r in rs.values()),6),
             "ops":round(st.fmean(r["full_ops"] for r in rs.values()),1),
             "fp":sum(r["false_positives"] for r in rs.values())} for a,rs in by.items()}
    v=lambda a:[by[a][s]["unseen_5dom_solve"] for s in seeds]
    hyps={"P1_vs_CM":paired(v("Q1_META5200"),v("COMPUTE_MATCHED")),
          "P2_vs_HO6":paired(v("Q1_META5200"),v("HO6_SELECTED")),
          "P3_vs_Q1STATIC":paired(v("Q1_META5200"),v("Q1_STATIC"))}
    holm=holm_bonferroni({k:h["p"] for k,h in hyps.items()})
    for k in hyps: hyps[k]["holm"]=holm[k]
    ops_cm=arms["Q1_META5200"]["ops"]/max(1,arms["COMPUTE_MATCHED"]["ops"])
    ops_ho6=arms["Q1_META5200"]["ops"]/max(1,arms["HO6_SELECTED"]["ops"])
    p1=hyps["P1_vs_CM"]; p2=hyps["P2_vs_HO6"]
    passed=bool(p1["mean"]>=0.03 and p1["ci95"][0]>0 and ops_cm<=1.10 and
                p2["mean"]>=0.03 and p2["ci95"][0]>0 and ops_ho6<=1.10 and
                arms["Q1_META5200"]["fp"]==0 and p1["holm"]["significant_alpha_005"] and p2["holm"]["significant_alpha_005"])
    verdict="HO7_FINAL_SELECTOR_SUPPORTED" if passed else "HO7_FINAL_SELECTOR_NOT_SUPPORTED"
    res={"schema":"cain42.rsi_ho7.final_selector.results.v1","status_line":STATUS,
         "prereg_sha256":hashlib.sha256(pre_p.read_bytes()).hexdigest(),"rfc3161_verified":ts_ok,
         "rfc3161_tsa":tsa,"wall_seconds":wall,"n_seeds":N,"arms":arms,"hypotheses":hyps,
         "ops_ratio_vs_CM":round(ops_cm,4),"ops_ratio_vs_HO6":round(ops_ho6,4),
         "verdict":verdict,"raw_rows":rows}
    (OUT/"RSI_HO7_FINAL_RESULTS.json").write_text(json.dumps(res,indent=2)+"\n")
    print(json.dumps({"verdict":verdict,"arms":arms,"p1":p1,"p2":p2,"ops_cm":ops_cm,"ops_ho6":ops_ho6},indent=1))

if __name__=="__main__": main()
