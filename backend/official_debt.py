"""Official monthly public debt: retain source-specific observations and reject inconsistent totals."""
import calendar,csv,hashlib,io,json,re,sys
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urljoin,urlparse
from html.parser import HTMLParser
import httpx
from pypdf import PdfReader
CBK="https://www.centralbank.go.ke/public-debt/"
PDMO="https://pdmo.treasury.go.ke/publications/bulletin"
MONTHS={m.lower():i for i,m in enumerate(calendar.month_name) if m}
MONTH=r"("+"|".join(MONTHS)+r")"
NUM=r"([0-9][0-9,]*(?:\.[0-9]+)?)"
class HTML(HTMLParser):
    def __init__(self):
        super().__init__();self.rows=[];self.links=[];self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=="tr":self.row=[]
        if tag in ("td","th") and self.row is not None:self.cell=[]
        if tag=="a":self.links.append(dict(attrs).get("href",""))
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:self.row.append(" ".join(self.cell).strip());self.cell=None
        if tag=="tr" and self.row is not None:self.rows.append(self.row);self.row=None
def record(period,d,e,t,provider,url,scale,now,gdp=None):
    d,e,t=[float(str(v).replace(",",""))*scale for v in (d,e,t)]
    if min(d,e,t)<=0 or abs(d+e-t)>max(scale*.03,t*.0001):raise ValueError("Debt stock does not reconcile")
    r=dict(period=period,domestic_kes=d,external_kes=e,total_kes=t,domestic_share=100*d/t,external_share=100*e/t,domestic_external_ratio=d/e,provider=provider,source=url,retrieved_at=now,classification="reported")
    if gdp is not None:r.update(domestic_gdp_pct=gdp[0],external_gdp_pct=gdp[1],total_gdp_pct=gdp[2])
    return r
def parse_cbk(html,now):
    p=HTML();p.feed(html)
    if not re.search(r"Public Debt\s*\(Ksh Million\)",re.sub("<[^>]+>"," ",html),re.I):raise ValueError("Missing CBK unit heading")
    result={}
    for cells in p.rows:
        if cells==["Year","Month","Domestic Debt","External Debt","Total"]:continue
        if len(cells)!=5 or not re.fullmatch(r"\d{4}",cells[0]) or cells[1].lower() not in MONTHS:continue
        period=f"{cells[0]}-{MONTHS[cells[1].lower()]:02d}"
        r=record(period,*cells[2:],"CBK",CBK,1e6,now)
        if period in result and result[period]!=r:raise ValueError("Conflicting CBK month")
        result[period]=r
    if not result:raise ValueError("No CBK debt rows")
    return list(result.values())
def parse_bulletin(text,url,now):
    s=" ".join(text.split())
    header=re.search(r"PUBLIC\s+DEBT\s+BULLETIN\s+"+MONTH+r"\s+(\d{4})",s,re.I)
    if not header:raise ValueError("Missing bulletin date")
    period=f"{header[2]}-{MONTHS[header[1].lower()]:02d}"
    stock=re.search(r"total public debt (?:stood at|was|amounted to)\s+Ksh\s*"+NUM+r"\s+billion",s,re.I)
    domestic=re.search(r"domestic debt stock (?:amounted to|was|stood at)\s+Ksh\s*"+NUM+r"\s+billion\s*\(\s*"+NUM+r"\s*per\s*cent of GDP",s,re.I)
    external=re.search(r"external debt stock (?:amounted to|was|stood at)\s+Ksh\s*"+NUM+r"\s+billion\s*\(\s*"+NUM+r"\s*per\s*cent of GDP",s,re.I)
    if not all((stock,domestic,external)):raise ValueError("Unrecognized stock paragraph")
    dp,ep=float(domestic[2]),float(external[2])
    if not 0<dp+ep<200:raise ValueError("Invalid GDP ratios")
    return record(period,domestic[1],external[1],stock[1],"National Treasury",url,1e9,now,(dp,ep,round(dp+ep,2)))
def build(out):
    now=datetime.now(timezone.utc).isoformat();rows=[];errors=[]
    with httpx.Client(timeout=20,follow_redirects=False) as c:
        try:
            r=c.get(CBK);r.raise_for_status();rows+=parse_cbk(r.text,now)
        except Exception as e:errors.append({"source":CBK,"error":str(e)[:200]})
        try:
            r=c.get(PDMO);r.raise_for_status();p=HTML();p.feed(r.text)
            links=sorted({urljoin(PDMO,x) for x in p.links if re.fullmatch(r"/publications/\d+/download",urlparse(x).path) and urlparse(urljoin(PDMO,x)).hostname=="pdmo.treasury.go.ke"})
            if len(links)>100:raise ValueError("Too many bulletin links")
            for url in links:
                try:
                    r=c.get(url);r.raise_for_status()
                    if len(r.content)>10_000_000:raise ValueError("Oversized PDF")
                    reader=PdfReader(io.BytesIO(r.content));text=reader.pages[0].extract_text() or ""
                    row=parse_bulletin(text,url,now);row["source_sha256"]=hashlib.sha256(r.content).hexdigest();rows.append(row)
                except Exception as e:errors.append({"source":url,"error":str(e)[:200]})
        except Exception as e:errors.append({"source":PDMO,"error":str(e)[:200]})
    # Seed is explicitly source-verified, not presented as a fresh API retrieval.
    seed=Path("data/official-debt-seed.json")
    if seed.exists():
        for r in json.loads(seed.read_text()):
            if not any(x["provider"]==r["provider"] and x["period"]==r["period"] for x in rows):rows.append(r)
    rows.sort(key=lambda r:(r["period"],r["provider"]))
    out.mkdir(exist_ok=True,parents=True)
    report={"rows":rows,"checked_at":now,"errors":errors,"coverage":{p:sum(r["provider"]==p for r in rows) for p in ("CBK","National Treasury")}}
    (out/"official-debt.json").write_text(json.dumps(report,allow_nan=False))
    fields=["period","provider","domestic_kes","external_kes","total_kes","domestic_share","external_share","domestic_external_ratio","domestic_gdp_pct","external_gdp_pct","total_gdp_pct","classification","source","retrieved_at","source_sha256"]
    with (out/"official-debt.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader();w.writerows(rows)
    print(json.dumps({k:v for k,v in report.items() if k!="rows"}))
if __name__=="__main__":build(Path(sys.argv[1]))
