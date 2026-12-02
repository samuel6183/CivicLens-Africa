"use strict";
const indicators=[
["NY.GDP.PCAP.CD","GDP per capita","current US$","World Bank",/\bgdp per capita\b|\bincome per capita\b/],
["GC.DOD.TOTL.GD.ZS","Central government debt","% of GDP","World Bank",/\bcentral government debt\b/],
["IMF.GGXWDG_NGDP","General government gross debt","% of GDP","IMF WEO",/\bdebt\b/],
["NY.GDP.MKTP.KD.ZG","GDP growth","%","World Bank",/\bgdp\b|\beconomic growth\b/],
["FP.CPI.TOTL.ZG","Inflation","%","World Bank",/\binflation\b/],
["SP.POP.TOTL","Population","people","World Bank",/\bpopulation\b/],
["SL.UEM.TOTL.ZS","Unemployment (modeled ILO estimate)","%","World Bank",/\bunemployment\b/],
["GC.REV.XGRT.GD.ZS","Revenue excluding grants","% of GDP","World Bank",/\brevenue\b/],
["GC.XPN.TOTL.GD.ZS","Government expense","% of GDP","World Bank",/\bexpense\b|\bexpenditure\b|\bspending\b/]];
function queryEconomic(query,snapshot){
 let q=query.toLowerCase().trim();
 const years=[...q.matchAll(/\b(?:19|20)\d{2}\b/g)].map(m=>Number(m[0]));
 if(years.length>2||years.length===2&&years[0]>years[1])return {error:"Enter one year or an ascending year range."};
 if(/\b(forecast|predict|prediction|projected|forecasted)\b/.test(q))return {error:"Forecasts are not supported. Search historical observations."};
 if(/\b(ksh|kes|shillings|usd|dollars|nominal)\b/.test(q)&&/\bdebt\b/.test(q))return {error:"Debt is available as a percentage of GDP, not a currency amount."};
 const op=/\b(highest|maximum|peak)\b/.test(q)?"max":/\b(lowest|minimum)\b/.test(q)?"min":/\b(average|mean)\b/.test(q)?"mean":/\b(latest|recent)\b/.test(q)?"latest":"rows";
 // Remove compound names before testing overlapping aliases.
 const chosen=[];
 for(const [code,label,unit,provider,pattern] of indicators){
  if(pattern.test(q)){chosen.push({code,label,unit,provider});q=q.replace(pattern," ");}
 }
 if(!chosen.length)return {error:"No supported economic indicator found. Try 2005 debt, 2020 inflation, or 2010 to 2025 GDP growth."};
 if(/\b(gdp)\b/.test(query.toLowerCase())&&/\bdebt\b/.test(query.toLowerCase())&&!/\b(compare|versus|vs|and)\b/.test(query.toLowerCase())){const i=chosen.findIndex(x=>x.code==="NY.GDP.MKTP.KD.ZG");if(i>=0)chosen.splice(i,1);}
 return {results:chosen.map(ind=>{
  const item=snapshot[ind.code]||{}, all=(item.rows||[]).filter(r=>Number.isInteger(r.year)&&Number.isFinite(r.value)).sort((a,b)=>a.year-b.year);
  const rows=all.filter(r=>!years.length||r.year>=years[0]&&r.year<=(years[1]??years[0]));
  let selected=rows,summary=null;
  if(rows.length&&op==="max")selected=rows.filter(r=>r.value===Math.max(...rows.map(x=>x.value)));
  if(rows.length&&op==="min")selected=rows.filter(r=>r.value===Math.min(...rows.map(x=>x.value)));
  if(rows.length&&op==="latest")selected=rows.slice(-1);
  if(rows.length&&op==="mean")summary=rows.reduce((s,r)=>s+r.value,0)/rows.length;
  return {...ind,rows:selected,summary,op,coverage:rows.length,requested:years.length? (years[1]??years[0])-years[0]+1:null,retrieved:item.retrieved_at, note:item.note};
 })};
}
if(typeof module!=="undefined")module.exports={queryEconomic};
if(typeof document!=="undefined"){
 const form=document.getElementById("economic-search"), input=document.getElementById("economic-query"), out=document.getElementById("economic-results");
 let cache,serial=0;
 const add=(parent,tag,t)=>{const el=document.createElement(tag);el.textContent=t;parent.append(el);return el};
 const fmt=v=>v.toLocaleString(undefined,{maximumFractionDigits:2});
 form.addEventListener("submit",async e=>{
  e.preventDefault();const id=++serial;out.replaceChildren();add(out,"p","Searching published economic data…");
  try{
   if(!cache){const response=await fetch("economic-snapshot.json");if(!response.ok)throw Error("Unavailable");cache=await response.json();}
   if(id!==serial)return;
   const result=queryEconomic(input.value,cache);out.replaceChildren();
   if(result.error){add(out,"p",result.error);return;}
   for(const r of result.results){
    const card=add(out,"article","");add(card,"h3","Kenya · "+r.label);add(card,"small",r.provider+" · "+r.unit);
    if(!r.rows.length){add(card,"p","No published observation matches this request. No value estimated.");continue;}
    if(r.summary!==null)add(card,"h2","Mean: "+fmt(r.summary)+" "+r.unit);
    else if(r.rows.length===1)add(card,"h2",r.rows[0].year+": "+fmt(r.rows[0].value)+" "+r.unit);
    else{
     const table=add(card,"table",""), header=add(table,"tr","");add(header,"th","Year");add(header,"th",r.unit);
     for(const row of r.rows){const tr=add(table,"tr","");add(tr,"td",row.year);add(tr,"td",fmt(row.value));}
    }
    add(card,"p",r.coverage+" available annual observations"+(r.requested!==null?" of "+r.requested+" requested years":"")+" · "+(r.op==="rows"?"Historical data":r.op==="mean"?"Arithmetic mean":r.op==="max"?"Maximum":r.op==="min"?"Minimum":"Latest available"));
    if(r.retrieved)add(card,"small","Retrieved "+r.retrieved.slice(0,10));
    if(r.note)add(card,"p",r.note);
    const link=add(card,"a","View original source");link.href=r.provider==="IMF WEO"?"https://www.imf.org/external/datamapper/GGXWDG_NGDP@WEO/KEN":"https://data.worldbank.org/indicator/"+r.code+"?locations=KE";
    const chart=add(card,"button","Explore indicator chart");chart.type="button";chart.style.marginLeft="12px";chart.onclick=()=>{const select=document.getElementById("indicator");select.value=r.code;select.dispatchEvent(new Event("change"));document.getElementById("economics").scrollIntoView();};
   }
  }catch(err){if(id===serial){out.replaceChildren();add(out,"p","Published economic snapshot unavailable. Please try again.");}}
 });
}
