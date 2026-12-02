"""Publish validated World Bank annual observations as a static snapshot."""
import csv
import json
import math
import sys
import time
from backend.world_bank import retrieve_series, retain_previous
from datetime import datetime, timezone
from pathlib import Path

import httpx
from backend.imf_weo import retrieve as retrieve_weo

INDICATORS = ("NY.GDP.MKTP.KD.ZG", "FP.CPI.TOTL.ZG", "SP.POP.TOTL", "SL.UEM.TOTL.ZS", "NY.GDP.PCAP.CD", "NY.GDP.MKTP.CN", "GC.DOD.TOTL.GD.ZS", "GC.REV.XGRT.GD.ZS", "GC.XPN.TOTL.GD.ZS")

def normalize(payload, code):
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        raise ValueError("Invalid World Bank response")
    by_year = {}
    for row in payload[1]:
        value = row.get("value")
        year = row.get("date", "")
        if row.get("countryiso3code") != "KEN" or row.get("indicator", {}).get("id") != code or not isinstance(year, str) or not year.isdigit() or not 1980 <= int(year) <= datetime.now(timezone.utc).year:
            continue
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            if int(year) in by_year:
                raise ValueError("Duplicate year")
            by_year[int(year)] = value
    return [{"year": y, "value": v} for y, v in sorted(by_year.items())]

def build(out):
    out.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    data = {}
    previous = {}
    backup=Path("backup/world-bank.json")
    if backup.exists():
        try: previous=json.loads(backup.read_text())
        except (ValueError,OSError): pass
    with httpx.Client(timeout=15, follow_redirects=True) as client:
        for code in INDICATORS:
            item=retrieve_series(client,code,now,normalize)
            if item["status"]!="available":
                retained=retain_previous(previous.get(code,{}),code,now)
                if retained:
                    item=dict(retained, acquisition_errors=item.get("acquisition_errors",[]))
            data[code]=item
        weo, attempts = retrieve_weo(client, now)
        data.update(weo)
        for indicator in ("GGXWDG_NGDP","NGDP","GGXONLB_NGDP","GGXCNL_NGDP"):
            url = f"https://www.imf.org/external/datamapper/api/v1/{indicator}/KEN"
            code = "IMF."+indicator
            if code in data and data[code]["status"] == "available":
                continue
            item = {"source": url, "retrieved_at": now.isoformat(), "rows": [], "status": "unavailable", "provider": "IMF WEO", "acquisition": "DataMapper", "note": "DataMapper fallback; actual status unverified. Research excludes current and recent years."}
            try:
                response = client.get(url)
                response.raise_for_status()
                values = response.json()["values"][indicator]["KEN"]
                item["all_rows"] = [{"year":int(y),"value":v,"classification":"projection" if int(y)>now.year else "estimate_or_unverified"} for y,v in sorted(values.items()) if y.isdigit() and 1980 <= int(y) and isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)]
                item["rows"] = [{"year":r["year"],"value":r["value"]} for r in item["all_rows"] if r["year"]<=now.year-2]
                item["research_cutoff"]=now.year-2
                item["research_status"]="conservative_historical_estimates"
                item["status"] = "available" if item["rows"] else "no_observations"
            except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as exc:
                item["error"] = type(exc).__name__
            data[code] = item
    from backend.nominal_debt import attach_amounts
    attach_amounts(data,now.year)
    (out / "imf-acquisition-audit.json").write_text(json.dumps({"sdmx_attempt_errors":attempts,"series":{k:{a:b for a,b in v.items() if a not in ("rows","all_rows")} for k,v in data.items() if k.startswith("IMF.")}},indent=2),encoding="utf-8")
    (out / "economic-snapshot.json").write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    with (out / "economic-snapshot.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["country","indicator","year","value","source","retrieved_at"])
        for code, item in data.items():
            for row in item["rows"]:
                writer.writerow(["KEN",code,row["year"],row["value"],item["source"],item["retrieved_at"]])
    with (out / "imf-latest-series.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f);writer.writerow(["indicator","year","value","classification","source","retrieved_at"])
        for code,item in data.items():
            if code.startswith("IMF."):
                for row in item.get("all_rows",[]):writer.writerow([code,row["year"],row["value"],row["classification"],item["source"],item["retrieved_at"]])
    with (out / "imf-debt-amounts.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f);writer.writerow(["year","debt_percent_gdp","derived_debt_kes","classification","source"])
        for row in data.get("IMF.GGXWDG_NGDP",{}).get("all_rows",[]):
            if "debt_kes" in row:writer.writerow([row["year"],row["value"],row["debt_kes"],row["amount_classification"],"IMF WEO; derived from same-response nominal GDP"])
    print(json.dumps({"nominal_debt_audit":data.get("IMF.GGXWDG_NGDP",{}).get("amount_audit")}))
    print(json.dumps({code:{"published_years":len(item.get("all_rows",[])),"first_published_year":min((r["year"] for r in item.get("all_rows",[])),default=None),"last_published_year":max((r["year"] for r in item.get("all_rows",[])),default=None),"research_cutoff":item.get("research_cutoff")} for code,item in data.items() if code.startswith("IMF.")}))
    print(json.dumps({code: {"status":item["status"],"observations":len(item["rows"])} for code,item in data.items()}))

if __name__ == "__main__":
    build(Path(sys.argv[1]))
