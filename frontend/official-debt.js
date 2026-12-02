"use strict";
function officialQuery(q,data){
 q=q.toLowerCase();const years=[...q.matchAll(/\b(?:19|20)\d{2}\b/g)].map(x=>x[0]);const months=["january","february","march","april","may","june","july","august","september","october","november","december"];
 const month=months.findIndex(m=>new RegExp("\\b"+m+"\\b").test(q))+1;
 let rows=(data.rows||[]).filter(r=>!years.length||r.period.slice(0,4)>=years[0]&&r.period.slice(0,4)<=(years[1]||years[0])).filter(r=>!month||Number(r.period.slice(5))===month);
 if(/\bcbk\b/.test(q))rows=rows.filter(r=>r.provider==="CBK");
 if(/\btreasury\b/.test(q))rows=rows.filter(r=>r.provider==="National Treasury");
 rows.sort((a,b)=>a.period.localeCompare(b.period));
 if(!month&&years.length<2&&!/\b(history|historical|trend)\b/.test(q))rows=rows.filter(r=>r.period===rows.at(-1)?.period);
 return rows;
}
if(typeof module!=="undefined")module.exports={officialQuery};
if(typeof document!=="undefined"){
 const out=document.getElementById("official-debt-results"),form=document.getElementById("official-debt-form"),input=document.getElementById("official-debt-query");
 const add=(p,t,v)=>{let e=document.createElement(t);e.textContent=v;p.append(e);return e};
 const fmt=v=>Number(v).toLocaleString(undefined,{maximumFractionDigits:2});
 let cache;
 async function show(q,target){target.replaceChildren();try{if(!cache){const r=await fetch("official-debt.json",{cache:"no-cache"});if(!r.ok)throw Error();cache=await r.json();}const rows=officialQuery(q,cache);if(!rows.length){add(target,"p","No verified official debt observation for this request. Missing months are not estimated.");return;}for(const r of rows){const a=add(target,"article","");add(a,"h3",r.period+" · "+r.provider);add(a,"h2","Total: KSh "+fmt(r.total_kes/1e12)+" trillion");add(a,"p","Domestic: KSh "+fmt(r.domestic_kes/1e12)+" trillion ("+fmt(r.domestic_share)+"% of total)");add(a,"p","External: KSh "+fmt(r.external_kes/1e12)+" trillion ("+fmt(r.external_share)+"% of total)");add(a,"p","Domestic / external: "+fmt(r.domestic_external_ratio)+" : 1");if(Number.isFinite(r.total_gdp_pct))add(a,"p","Nominal debt / GDP: "+fmt(r.total_gdp_pct)+"% · domestic "+fmt(r.domestic_gdp_pct)+"% · external "+fmt(r.external_gdp_pct)+"%");add(a,"small",r.classification+" · retrieved/verified "+r.retrieved_at.slice(0,10));const link=add(a,"a","Official source");link.href=r.source;}add(target,"p","Latest matching reporting month unless a month or range is requested. Official stocks are not IMF projections. Source gaps and extraction errors are disclosed in the audit.");}catch(e){add(target,"p","Official debt data unavailable.");}}
 form.addEventListener("submit",e=>{e.preventDefault();show(input.value,out);});show("latest public debt",out);
 window.showOfficialDebt=show;
}
