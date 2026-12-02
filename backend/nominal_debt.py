"""Derive KES debt amounts only when the observed SDMX representation is validated."""
import math
def attach_amounts(data,year):
    debt=data.get("IMF.GGXWDG_NGDP",{})
    gdp=data.get("IMF.NGDP",{})
    if not debt: return
    debt["amount_audit"]={"status":"unavailable","reason":"Same-batch KES scale validation required"}
    if not debt.get("batch_sha256") or debt["batch_sha256"]!=gdp.get("batch_sha256"):return
    if gdp.get("scales_reported")!=["9"] or debt.get("scales_reported")!=["0"]:return
    # Cross-check the SDMX representation against same-year WDI current LCU GDP.
    # WDI is used ONLY to validate magnitude, not to compute the IMF debt amount.
    reference={r["year"]:r["value"] for r in data.get("NY.GDP.MKTP.CN",{}).get("rows",[])}
    source={r["year"]:r for r in gdp.get("all_rows",[])}
    overlaps=[y for y in reference if y in source and year-5<=y<=year-1 and reference[y]>0]
    if not overlaps:return
    ratios=[source[y]["value"]/reference[y] for y in overlaps]
    candidates=[factor for factor in (1,1e9) if all(.7<=r*factor<=1.3 for r in ratios)]
    if len(candidates)!=1:return
    factor=candidates[0]
    count=0
    for key in ("rows","all_rows"):
        for row in debt.get(key,[]):
            g=source.get(row["year"])
            if not g or not math.isfinite(g["value"]) or g["value"]<=0 or row["value"]<0:continue
            row["debt_kes"]=row["value"]/100*g["value"]*factor
            row["amount_classification"]="projection" if row["year"]>year else "actual" if row.get("classification")=="actual" and g.get("classification")=="actual" else "estimate_or_unverified"
            if key=="all_rows":count+=1
    debt["amount_audit"]={"status":"available","factor":factor,"reference_years":sorted(overlaps),"reference":"World Bank NY.GDP.MKTP.CN (scale check only)","ratios":ratios,"observations":count}
