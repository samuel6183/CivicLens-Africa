"""Publish validated World Bank annual observations as a static snapshot."""
import csv
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from backend.imf_weo import retrieve as retrieve_weo

INDICATORS = ("NY.GDP.MKTP.KD.ZG", "FP.CPI.TOTL.ZG", "SP.POP.TOTL", "SL.UEM.TOTL.ZS", "NY.GDP.PCAP.CD", "GC.DOD.TOTL.GD.ZS", "GC.REV.XGRT.GD.ZS", "GC.XPN.TOTL.GD.ZS")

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
    with httpx.Client(timeout=15, follow_redirects=True) as client:
        try:
            prior=client.get("https://samuel6183.github.io/CivicLens-Africa/economic-snapshot.json",timeout=15)
            prior.raise_for_status()
            if len(prior.content)<5_000_000 and isinstance(prior.json(),dict): previous=prior.json()
        except (httpx.HTTPError,ValueError): pass
        for code in INDICATORS:
            url = f"https://api.worldbank.org/v2/country/KEN/indicator/{code}"
            item = {"source": url, "retrieved_at": now.isoformat(), "rows": [], "status": "unavailable"}
            errors=[]
            for attempt in range(3):
                try:
                    response = client.get(url, params={"format":"json","date":f"1980:{now.year}","per_page":100,"source":2})
                    response.raise_for_status()
                    item["rows"] = normalize(response.json(), code)
                    item["status"] = "available" if item["rows"] else "no_observations"
                    break
                except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as exc:
                    errors.append(type(exc).__name__)
                    if attempt<2: time.sleep(2**attempt)
            # Reuse only validated prior World Bank series, never label cached data as fresh.
            if item["status"]=="unavailable":
                try:
                    old=previous.get(code,{})
                    age=(now-datetime.fromisoformat(old["retrieved_at"])).total_seconds()/86400
                    cached=old["rows"]
                    if old["source"]==url and 0<=age<=30 and old["status"]=="available" and cached and all(isinstance(r["year"],int) and 1980<=r["year"]<=now.year and isinstance(r["value"],(int,float)) and math.isfinite(r["value"]) for r in cached) and len({r["year"] for r in cached})==len(cached):
                        item=dict(old,cache_status="retained_previous",checked_at=now.isoformat(),acquisition_errors=errors)
                except (KeyError,ValueError,TypeError,AttributeError): pass
            if errors: item["acquisition_errors"]=errors
            data[code] = item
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
    print(json.dumps({code:{"published_years":len(item.get("all_rows",[])),"first_published_year":min((r["year"] for r in item.get("all_rows",[])),default=None),"last_published_year":max((r["year"] for r in item.get("all_rows",[])),default=None),"research_cutoff":item.get("research_cutoff")} for code,item in data.items() if code.startswith("IMF.")}))
    print(json.dumps({code: {"status":item["status"],"observations":len(item["rows"])} for code,item in data.items()}))

if __name__ == "__main__":
    build(Path(sys.argv[1]))
