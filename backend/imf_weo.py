"""Retrieve all four debt drivers from one IMF WEO SDMX response."""
import csv
import hashlib
import io
import math
import re
import httpx

CODES=("GGXWDG_NGDP","NGDP","GGXONLB_NGDP","GGXCNL_NGDP")
URL="https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.RES/WEO/~/KEN."+"+".join(CODES)+".A"
UNITS={"NGDP":"National currency, current prices; constant scale required","GGXWDG_NGDP":"Percent of GDP","GGXONLB_NGDP":"Percent of GDP","GGXCNL_NGDP":"Percent of GDP"}

def parse_csv(raw, cutoff=9999, current_year=None):
    from datetime import datetime, timezone
    current_year=current_year or datetime.now(timezone.utc).year
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    required={"COUNTRY","INDICATOR","FREQUENCY","TIME_PERIOD","OBS_VALUE"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("Unexpected SDMX CSV columns")
    result={k:{} for k in CODES}
    metadata={k:{"units":set(),"scales":set(),"actual_cutoffs":set()} for k in CODES}
    for row in reader:
        k=row["INDICATOR"]
        if k not in result or row["COUNTRY"]!="KEN" or row["FREQUENCY"]!="A":
            continue
        # Do not silently reinterpret fiscal-year labels as calendar years.
        year=row["TIME_PERIOD"]
        if not re.fullmatch(r"\d{4}",year or "") or not 1980<=int(year)<=cutoff:
            continue
        try: value=float(row["OBS_VALUE"])
        except (ValueError,TypeError):continue
        if not math.isfinite(value):continue
        if int(year) in result[k]:raise ValueError("Duplicate IMF year for "+k)
        if k=="NGDP" and value<=0:raise ValueError("Nonpositive nominal GDP")
        result[k][int(year)]=value
        for field,group in (("UNIT","units"),("UNIT_CODE","units"),("UNIT_MEASURE","units"),("UNIT_MULT","scales"),("SCALE","scales")):
            if row.get(field):metadata[k][group].add(row[field])
        actual=row.get("LATEST_ACTUAL_ANNUAL_DATA","")
        if re.fullmatch(r"\d{4}",actual):metadata[k]["actual_cutoffs"].add(int(actual))
    output={}
    for k,values in result.items():
        m=metadata[k]
        if len(m["scales"])>1 or len(m["actual_cutoffs"])>1:raise ValueError("Inconsistent scale or actual cutoff: "+k)
        # NGDP is the WEO national-currency series, not NGDPD (USD).
        if k=="NGDP" and any("usd" in u.lower() or "u.s. dollar" in u.lower() for u in m["units"]):raise ValueError("USD nominal GDP rejected")
        last_actual=next(iter(m["actual_cutoffs"]),None)
        all_rows=[{"year":y,"value":v,"classification":("actual" if last_actual is not None and y<=last_actual and y<current_year else "projection" if y>current_year else "estimate_or_unverified")} for y,v in sorted(values.items())]
        research_cutoff=min(last_actual if last_actual is not None else current_year-2,current_year-1)
        rows=[{"year":r["year"],"value":r["value"]} for r in all_rows if r["year"]<=research_cutoff]
        output[k]={"rows":rows,"all_rows":all_rows,"research_cutoff":research_cutoff,"research_status":"actual_metadata" if last_actual is not None else "conservative_historical_estimates","units_expected":UNITS[k],"units_reported":sorted(m["units"]),"scales_reported":sorted(m["scales"]),"latest_actual_year":last_actual}
    return output

def retrieve(client,now):
    attempts=[]
    for _ in range(2):
        try:
            r=client.get(URL,params={"c[TIME_PERIOD]":"ge:1980","attributes":"all"},headers={"Accept":"text/csv"},timeout=45)
            r.raise_for_status()
            if len(r.content)>10_000_000:raise ValueError("Unexpectedly large response")
            parsed=parse_csv(r.content,current_year=now.year)
            digest=hashlib.sha256(r.content).hexdigest()
            return {"IMF."+k:dict(item,source=str(r.url),retrieved_at=now.isoformat(),provider="IMF WEO",batch_sha256=digest,acquisition="SDMX",status="available" if item["all_rows"] else "no_observations",note="All published WEO years retained separately from research rows. Actual cutoff applied when supplied; otherwise research uses revised historical observations through current year minus two, not certified actuals.") for k,item in parsed.items()},attempts
        except (httpx.HTTPError,ValueError,TypeError,KeyError,UnicodeError) as e:
            attempts.append({"error":type(e).__name__,"detail":str(e)[:250]})
    return {},attempts
