"""Debt-specific accounting scenarios and honest rolling historical evaluation."""
import csv
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
from backend.forecast_analysis import predict, MODELS, metrics

DEBT="IMF.GGXWDG_NGDP"
KEYS=(DEBT,"IMF.NGDP","IMF.GGXONLB_NGDP","IMF.GGXCNL_NGDP")
CANDIDATES=MODELS+("accounting_median5","accounting_median10","ridge_lagged")
def align(data):
    maps=[{r["year"]:r["value"] for r in data.get(k,{}).get("rows",[]) if np.isfinite(r["value"])} for k in KEYS]
    common=sorted(set.intersection(*(set(m) for m in maps)))
    rows=[]
    for y in common:
        if y-1 not in maps[0] or y-1 not in maps[1]: continue
        d,nom,pb,ob=[m[y] for m in maps]
        prev=maps[0][y-1]; prevnom=maps[1][y-1]
        if min(nom,prevnom,prev)<=0: continue
        g=nom/prevnom-1
        # Primary minus overall balance approximates interest expenditure (% GDP).
        interest=pb-ob
        # Residual includes valuation, stock-flow and definition/timing differences.
        residual=d-(prev/(1+g)+interest-pb)
        rows.append({"year":y,"debt":d,"lag_debt":prev,"nominal_growth":g,"primary_balance":pb,
                     "interest_share":interest,"residual":residual})
    # Use latest contiguous block; never bridge missing fiscal observations.
    segment=[]
    for r in rows:
        if segment and r["year"]!=segment[-1]["year"]+1: segment=[]
        segment.append(r)
    return segment

def debt_step(d,g,interest,pb,residual=0):
    if g<=-1: raise ValueError("Nominal GDP growth must exceed -100%")
    return d/(1+g)+interest-pb+residual

def accounting(train,horizon,window,adjust=(0,0,0,0)):
    recent=train[-window:]
    g,i,p,s=[float(np.median([r[k] for r in recent])) for k in ("nominal_growth","interest_share","primary_balance","residual")]
    g+=adjust[0];i+=adjust[1];p+=adjust[2];s+=adjust[3]
    d=train[-1]["debt"];out=[]
    for _ in range(horizon):
        d=debt_step(d,g,i,p,s);out.append(d)
    return np.array(out),{"nominal_growth_pct":100*g,"interest_pct_gdp":i,"primary_balance_pct_gdp":p,"residual_pct_gdp":s}

def ridge(train,horizon):
    # Predict change in debt using prior-year drivers only; freeze drivers at origin.
    x=np.array([[r["nominal_growth"],r["primary_balance"],r["interest_share"]] for r in train[:-1]])
    y=np.array([r["debt"]-r["lag_debt"] for r in train[1:]])
    mu=x.mean(axis=0);sd=x.std(axis=0);sd[sd==0]=1
    z=(x-mu)/sd
    # Fixed regularisation, no tuning on held-out years.
    beta=np.linalg.solve(z.T@z+5*np.eye(z.shape[1]),z.T@(y-y.mean()))
    last=train[-1];future=(np.array([last["nominal_growth"],last["primary_balance"],last["interest_share"]])-mu)/sd
    change=y.mean()+future@beta
    return last["debt"]+np.arange(1,horizon+1)*change

def forecast(train,model,h):
    if model.startswith("accounting"): return accounting(train,h,int(model[-2:]) if model.endswith("10") else 5)[0]
    if model=="ridge_lagged": return ridge(train,h)
    return predict([r["debt"] for r in train],model,h)

def evaluate(rows,model,h,targets):
    out=[]
    for t in targets:
        origin=t-h+1
        if origin<12: return None
        try:
            val=float(forecast(rows[:origin],model,h)[-1])
            if not np.isfinite(val): return None
        except Exception: return None
        out.append({"target_year":rows[t]["year"],"origin_year":rows[origin-1]["year"],"actual":rows[t]["debt"],"forecast":val,"error":rows[t]["debt"]-val})
    return out or None

def analyse(data):
    rows=align(data);n=len(rows)
    coverage={k:len(data.get(k,{}).get("rows",[])) for k in KEYS}
    base={"coverage":coverage,"aligned_years":n,"sources":{k:data.get(k,{}).get("source") for k in KEYS},
          "note":"Revised IMF WEO historical estimates, not vintage data. Accounting residual is not a verified stock-flow adjustment. No causal or debt sustainability certification."}
    batches={data.get(k,{}).get("batch_sha256") for k in KEYS}
    if n and (None in batches or len(batches)!=1):return dict(base,status="inconsistent_source",reason="All debt drivers must come from the same SDMX response; mixed-source training blocked.",rows=[])
    if n<21:return dict(base,status="insufficient_data",reason="At least 21 contiguous matched years required.",rows=rows)
    split=n-5;results={}
    for h in (1,2,3):
        # Freeze selection before the earliest holdout forecast origin, even at h>1.
        validation=list(range(11+h,split-h+1))
        targets=list(range(split,n))
        if len(validation)<3:continue
        val={m:evaluate(rows,m,h,validation) for m in CANDIDATES}
        scores={m:metrics(np.array([r["error"] for r in e])) for m,e in val.items() if e}
        if "naive" not in scores:continue
        chosen=min(scores,key=lambda m:scores[m]["mae"])
        hold={m:evaluate(rows,m,h,targets) for m in CANDIDATES}
        scores_test={m:metrics(np.array([r["error"] for r in e])) for m,e in hold.items() if e}
        radius=max(abs(r["error"]) for r in val[chosen])
        selected_test=hold.get(chosen)
        results[str(h)]={"selected":chosen,"validation":scores,"holdout":scores_test,"holdout_predictions":{m:e for m,e in hold.items() if e},
            "validation_target_years":[rows[t]["year"] for t in validation],
            "holdout_target_years":[rows[t]["year"] for t in targets],
            "excluded_models":[m for m in CANDIDATES if m not in scores or m not in scores_test],
            "empirical_radius":radius,"coverage":float(np.mean([abs(r["error"])<=radius for r in selected_test])) if selected_test else None,
            "beats_naive":scores_test[chosen]["mae"]<scores_test["naive"]["mae"] if chosen in scores_test and "naive" in scores_test else None}
    scenarios={}
    # Fixed illustrative shocks, not IMF forecasts or probabilities.
    for name,shock in {"historical_median":(0,0,0,0),"adverse":(-.03,1,-1,1),"favourable":(.03,-.5,1,0)}.items():
        path,drivers=accounting(rows,3,5,shock)
        scenarios[name]={"assumptions":drivers,"path":[{"year":rows[-1]["year"]+i+1,"debt_pct_gdp":float(x)} for i,x in enumerate(path)]}
    return dict(base,status="available" if results else "insufficient_validation",rows=rows,horizons=results,scenarios=scenarios,
        scenario_note="Illustrative conditional paths using trailing five-year median drivers and fixed shocks; not probabilistic predictions. Interest share is primary minus overall balance, not an observed effective borrowing rate.")

def main(path):
    raw=(path/"economic-snapshot.json").read_bytes()
    out=analyse(json.loads(raw))
    out["snapshot_sha256"]=hashlib.sha256(raw).hexdigest()
    (path/"debt-analysis.json").write_text(json.dumps(out,allow_nan=False,indent=2))
    with (path/"debt-aligned-data.csv").open("w",newline="") as f:
        fields=["year","debt","lag_debt","nominal_growth","primary_balance","interest_share","residual"]
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(out["rows"])
    print(json.dumps({k:out[k] for k in ("status","coverage","aligned_years")}))
    for h,r in out.get("horizons",{}).items():
        print(json.dumps({"debt_horizon":h,"selected":r["selected"],"holdout":r["holdout"],"beats_naive":r["beats_naive"]}))

if __name__=="__main__":main(Path(sys.argv[1]))
