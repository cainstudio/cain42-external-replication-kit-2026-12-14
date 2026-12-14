"""Internal replication of the lever-family ablation on 8 domains / fresh seeds."""
from __future__ import annotations
import json, multiprocessing as mp, pathlib, random, statistics as st, time
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.empty_lib_engine_v4 import M0_EL_WEAK, attempt_empty_library_discovery_v4
from cain.meta_evo_v5.domains_12_v5 import (UNSEEN_8_DOMAINS, build_task_v5, list_domain_specs_v5)
from cain.meta_evo_v5.lodo_meta_evolver_v5 import EL_LEVER_CATALOG
REPO=pathlib.Path("/root/cain-studio-platform"); OUT=REPO/"CAIN42_RSI_HO7_2026-12-12"
TB=600; SEEDS=[999950+i for i in range(16)]
def modal():
    dev=json.loads((OUT/"RSI_HO7_LEVER_PRIOR_DEV.json").read_text()); keys=list(EL_LEVER_CATALOG)
    c={k:0 for k in keys}
    for rec in dev["per_seed"]:
        for lv in set(rec.get("levers",[])):
            if lv in c: c[lv]+=1
    return {k:c[k]>len(dev["per_seed"])/2 for k in keys}
MODAL=modal()
def ev(mech,seed):
    e=IndependentBlindedEvaluatorV4(); bid=e.blind_arm_id("ablrep"); ops=s=t=fp=0
    for dom in UNSEEN_8_DOMAINS:
        for sp in list_domain_specs_v5(dom):
            inst=build_task_v5(dom,sp,seed+980000,"ho7_abl_rep")
            r=attempt_empty_library_discovery_v4(inst,mech,TB,random.Random(f"ho7ar|{seed}|{dom}|{sp['id']}"),evaluator=e,blind_id=bid)
            ops+=r["total_ops"]; fp+=r["false_positives"]; s+=1 if r["solved"] else 0; t+=1
    return ops,s/t,fp
def job(a):
    label,seed=a
    if label=="EMPTY": mech=dict(M0_EL_WEAK)
    elif label=="FULL": mech=dict(MODAL)
    else: mech={k:(v and EL_LEVER_CATALOG[k]["family"]!="composition") for k,v in MODAL.items()}
    ops,solve,fp=ev(mech,seed)
    return {"arm":label,"seed":seed,"solve":round(solve,6),"ops":ops,"fp":fp,
            "active":sum(1 for v in mech.values() if v)}
if __name__=="__main__":
    t0=time.time(); conds=["FULL","-composition","EMPTY"]
    with mp.get_context("fork").Pool(8,maxtasksperchild=10) as p:
        rows=p.map(job,[(c,s) for c in conds for s in SEEDS],chunksize=1)
    by={}
    for r in rows: by.setdefault(r["arm"],[]).append(r)
    out={"domains":list(UNSEEN_8_DOMAINS),"seeds":SEEDS,
         "conditions":{a:{"solve":round(st.fmean(x["solve"] for x in rs),4),
                          "ops":round(st.fmean(x["ops"] for x in rs)),
                          "active":rs[0]["active"],"fp":sum(x["fp"] for x in rs)} for a,rs in by.items()},
         "wall_seconds":round(time.time()-t0,1),"raw":rows}
    full=out["conditions"]["FULL"]["solve"]
    out["delta_composition"]=round(out["conditions"]["-composition"]["solve"]-full,4)
    out["delta_empty"]=round(out["conditions"]["EMPTY"]["solve"]-full,4)
    (OUT/"RSI_HO7_LEVER_ABLATION_REPLICATION.json").write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps({k:out[k] for k in ("conditions","delta_composition","delta_empty")},indent=1))
