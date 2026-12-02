"""Block publication when critical economic data is missing or materially incomplete."""
import json
import sys
from datetime import datetime,timezone
from pathlib import Path

MINIMUM={"IMF.GGXWDG_NGDP":25,"IMF.NGDP":40,"IMF.GGXONLB_NGDP":38,"IMF.GGXCNL_NGDP":38,"NY.GDP.MKTP.KD.ZG":20,"FP.CPI.TOTL.ZG":20}
IMF=[k for k in MINIMUM if k.startswith("IMF.")]

def assess(data,year):
    issues=[]
    for code,n in MINIMUM.items():
        s=data.get(code,{})
        rows=s.get("rows",[])
        years={r["year"] for r in rows}
        if s.get("status")!="available" or len(years)<n:
            issues.append(code+": critical historical coverage below threshold")
        if not years or max(years)<year-3:
            issues.append(code+": recent historical coverage missing")
        if code in IMF:
            full={r["year"] for r in s.get("all_rows",[])}
            if not set(range(year-1,year+2)).issubset(full):
                issues.append(code+": recent published outlook missing")
    fingerprints={data.get(k,{}).get("batch_sha256") for k in IMF}
    if None in fingerprints or len(fingerprints)!=1:
        issues.append("IMF drivers do not share one validated SDMX response")
    return issues

def main(path):
    now=datetime.now(timezone.utc)
    data=json.loads((path/"economic-snapshot.json").read_text())
    issues=assess(data,now.year)
    report={"checked_at":now.isoformat(),"status":"blocked" if issues else "passed","issues":issues,
        "series":{k:{"status":s.get("status"),"historical_count":len(s.get("rows",[])),
        "latest_historical_year":max((r["year"] for r in s.get("rows",[])),default=None),
        "latest_published_year":max((r["year"] for r in s.get("all_rows",s.get("rows",[]))),default=None),
        "retrieved_at":s.get("retrieved_at"),"cache_status":s.get("cache_status","fresh")} for k,s in data.items()}}
    (path/"data-health.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
    if issues: raise SystemExit("Publication blocked: critical data quality check failed")

if __name__=="__main__":main(Path(sys.argv[1]))
