"""World Bank WDI JSON and official CSV acquisition, with bounded backup reuse."""
import csv
import io
import math
import time
import zipfile
from datetime import datetime
import httpx

def source(code):
    return f"https://api.worldbank.org/v2/country/KEN/indicator/{code}"

def parse_zip(raw,code,year):
    if len(raw)>20_000_000: raise ValueError("Oversized World Bank ZIP")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        candidates=[n for n in z.namelist() if n.rsplit("/",1)[-1].startswith("API_") and n.endswith(".csv")]
        if len(candidates)!=1 or z.getinfo(candidates[0]).file_size>50_000_000: raise ValueError("Unexpected WDI archive")
        lines=z.read(candidates[0]).decode("utf-8-sig").splitlines()
    header=next((i for i,line in enumerate(lines) if "Country Code" in line and "Indicator Code" in line),None)
    if header is None: raise ValueError("Missing WDI header")
    matches=[r for r in csv.DictReader(lines[header:]) if r.get("Country Code")=="KEN" and r.get("Indicator Code")==code]
    if len(matches)!=1: raise ValueError("Unexpected WDI country/indicator rows")
    rows=[]
    for y in range(1980,year+1):
        value=matches[0].get(str(y))
        if value is None or not value.strip(): continue
        v=float(value)
        if not math.isfinite(v): raise ValueError("Nonfinite WDI value")
        rows.append({"year":y,"value":v})
    return rows

def retrieve_series(client,code,now,normalize):
    url=source(code)
    item={"source":url,"retrieved_at":now.isoformat(),"rows":[],"status":"unavailable"}
    errors=[]
    for method,endpoint,params in [
        ("json",url,{"format":"json","date":f"1980:{now.year}","per_page":100,"source":2}),
        ("json",url.replace("/v2/country/KEN/","/v2/en/country/ke/"),{"format":"json","date":f"1980:{now.year}","per_page":100,"source":2}),
        ("csv",f"https://api.worldbank.org/v2/country/KEN/indicator/{code}",{"source":2,"downloadformat":"csv"})]:
        try:
            r=client.get(endpoint,params=params,timeout=15)
            r.raise_for_status()
            rows=normalize(r.json(),code) if method=="json" else parse_zip(r.content,code,now.year)
            item.update(rows=rows,status="available" if rows else "no_observations",acquisition=method,acquisition_url=str(r.url))
            if rows: break
        except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError,zipfile.BadZipFile) as exc:
            errors.append({"method":method,"type":type(exc).__name__,"detail":str(exc)[:200]})
    item["acquisition_errors"]=errors
    return item

def retain_previous(old,code,now):
    try:
        age=(now-datetime.fromisoformat(old["retrieved_at"])).total_seconds()/86400
        rows=old["rows"]
        if old["source"]!=source(code) or old["status"]!="available" or not 0<=age<=30 or not rows: return None
        if not all(type(r["year"]) is int and 1980<=r["year"]<=now.year and type(r["value"]) in (int,float) and math.isfinite(r["value"]) for r in rows): return None
        if len({r["year"] for r in rows})!=len(rows): return None
        return dict(old,cache_status="retained_previous",checked_at=now.isoformat(),backup_origin="repository backup or verified workflow artifact")
    except (KeyError,ValueError,TypeError,AttributeError): return None
