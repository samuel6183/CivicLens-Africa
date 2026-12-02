"""Publish validated World Bank annual observations as a static snapshot."""
import csv
import json
import math
import sys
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
        if row.get("countryiso3code") != "KEN" or row.get("indicator", {}).get("id") != code or not isinstance(year, str) or not year.isdigit() or not 2000 <= int(year) <= datetime.now(timezone.utc).year:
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
    with httpx.Client(timeout=15, follow_redirects=True) as client:
        for code in INDICATORS:
            url = f"https://api.worldbank.org/v2/country/KEN/indicator/{code}"
            item = {"source": url, "retrieved_at": now.isoformat(), "rows": [], "status": "unavailable"}
            try:
                response = client.get(url, params={"format":"json","date":f"2000:{now.year}","per_page":100,"source":2})
                response.raise_for_status()
                item["rows"] = normalize(response.json(), code)
                item["status"] = "available" if item["rows"] else "no_observations"
            except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
                item["error"] = type(exc).__name__
            data[code] = item
        weo, attempts = retrieve_weo(client, now)
        data.update(weo)
        for indicator in ("GGXWDG_NGDP","NGDP","GGXONLB_NGDP","GGXCNL_NGDP"):
            url = f"https://www.imf.org/external/datamapper/api/v1/{indicator}/KEN"
            code = "IMF."+indicator
            if code in data and data[code]["status"] == "available":
                continue
            item = {"source": url, "retrieved_at": now.isoformat(), "rows": [], "status": "unavailable", "provider": "IMF WEO", "acquisition": "DataMapper", "note": "Historical years through 2024 only; WEO estimates may be revised."}
            try:
                response = client.get(url)
                response.raise_for_status()
                values = response.json()["values"][indicator]["KEN"]
                item["rows"] = [{"year":int(y),"value":v} for y,v in sorted(values.items()) if y.isdigit() and 2000 <= int(y) <= min(2024, now.year-2) and isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)]
                item["status"] = "available" if item["rows"] else "no_observations"
            except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as exc:
                item["error"] = type(exc).__name__
            data[code] = item
    (out / "imf-acquisition-audit.json").write_text(json.dumps({"sdmx_attempt_errors":attempts,"series":{k:{a:b for a,b in v.items() if a!="rows"} for k,v in data.items() if k.startswith("IMF.")}},indent=2),encoding="utf-8")
    (out / "economic-snapshot.json").write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    with (out / "economic-snapshot.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["country","indicator","year","value","source","retrieved_at"])
        for code, item in data.items():
            for row in item["rows"]:
                writer.writerow(["KEN",code,row["year"],row["value"],item["source"],item["retrieved_at"]])
    print(json.dumps({code: {"status":item["status"],"observations":len(item["rows"])} for code,item in data.items()}))

if __name__ == "__main__":
    build(Path(sys.argv[1]))
