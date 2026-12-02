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
 if(/\b(usd|dollars)\b/.test(q)&&/\bdebt\b/.test(q))return {error:"Debt currency amounts are available in Kenyan shillings only."};
 const wantsKES=/\b(ksh|kes|shillings|nominal|amount)\b/.test(q)&&/\bdebt\b/.test(q);
 const op=/\b(highest|maximum|peak)\b/.test(q)?"max":/\b(lowest|minimum)\b/.test(q)?"min":/\b(average|mean)\b/.test(q)?"mean":/\b(latest|recent)\b/.test(q)?"latest":"rows";
 // Remove compound names before testing overlapping aliases.
 const chosen=[];
 for(const [code,label,unit,provider,pattern] of indicators){
  if(pattern.test(q)){chosen.push({code,label,unit,provider});q=q.replace(pattern," ");}
 }
 if(!chosen.length)return {error:"No supported economic indicator found. Try 2005 debt, 2020 inflation, or 2010 to 2025 GDP growth."};
 if(/\b(gdp)\b/.test(query.toLowerCase())&&/\bdebt\b/.test(query.toLowerCase())&&!/\b(compare|versus|vs|and)\b/.test(query.toLowerCase())){const i=chosen.findIndex(x=>x.code==="NY.GDP.MKTP.KD.ZG");if(i>=0)chosen.splice(i,1);}
 return {results:chosen.map(ind=>{
  const item=snapshot[ind.code]||{}, published=ind.provider==="IMF WEO"&&chosen.length===1&&((years.length>0&&op==="rows")||op==="latest"), sourceRows=published&&Array.isArray(item.all_rows)?item.all_rows:item.rows||[], all=sourceRows.filter(r=>Number.isInteger(r.year)&&Number.isFinite(r.value)).sort((a,b)=>a.year-b.year);
  const rows=all.filter(r=>!years.length||r.year>=years[0]&&r.year<=(years[1]??years[0]));
  let selected=rows,summary=null;
  if(rows.length&&op==="max")selected=rows.filter(r=>r.value===Math.max(...rows.map(x=>x.value)));
  if(rows.length&&op==="min")selected=rows.filter(r=>r.value===Math.min(...rows.map(x=>x.value)));
  if(rows.length&&op==="latest")selected=rows.filter(r=>r.classification!=="projection").slice(-1);
  if(rows.length&&op==="mean")summary=rows.reduce((s,r)=>s+r.value,0)/rows.length;
  if(wantsKES&&ind.code==="IMF.GGXWDG_NGDP"&&!selected.some(r=>Number.isFinite(r.debt_kes)))return {...ind,rows:[],summary:null,op,published,coverage:0,requested:null,note:"Currency scale validation unavailable."};
  return {...ind,rows:selected,summary,op,published,coverage:rows.length,requested:years.length? (years[1]??years[0])-years[0]+1:null,retrieved:item.retrieved_at, note:item.note};
 })};
}
function compareSeries(x,y){
 const map=new Map(y.rows.map(r=>[r.year,r.value]));
 const pairs=x.rows.filter(r=>map.has(r.year)).map(r=>({year:r.year,x:r.value,y:map.get(r.year)}));
 const n=pairs.length;
 if(n<3)return {pairs,error:"At least three overlapping annual observations are required."};
 const mx=pairs.reduce((s,p)=>s+p.x,0)/n,my=pairs.reduce((s,p)=>s+p.y,0)/n;
 const xx=pairs.reduce((s,p)=>s+(p.x-mx)**2,0),yy=pairs.reduce((s,p)=>s+(p.y-my)**2,0),xy=pairs.reduce((s,p)=>s+(p.x-mx)*(p.y-my),0);
 if(xx===0||yy===0)return {pairs,error:"Correlation is undefined for a constant series."};
 const r=Math.max(-1,Math.min(1,xy/Math.sqrt(xx*yy))),slope=xy/xx;
 return {pairs,r,slope,intercept:my-slope*mx,r2:r*r};
}
if(typeof module!=="undefined")module.exports={queryEconomic,compareSeries};
if(typeof document!=="undefined"){
 const form=document.getElementById("economic-search"), input=document.getElementById("economic-query"), out=document.getElementById("economic-results");
 let cache,serial=0;
 const add=(parent,tag,t)=>{const el=document.createElement(tag);el.textContent=t;parent.append(el);return el};
 const fmt=v=>v.toLocaleString(undefined,{maximumFractionDigits:2});
 const money=v=>"KSh "+fmt(v/1e12)+" trillion";
 form.addEventListener("submit",async e=>{
  e.preventDefault();const id=++serial;out.replaceChildren();add(out,"p","Searching published economic data…");
  try{
   if(/\b(domestic|internal|external|public debt|treasury debt|cbk debt)\b/i.test(input.value)||/\b(january|february|march|april|may|june|july|august|september|october|november|december)\b.*\bdebt\b/i.test(input.value)){await window.showOfficialDebt(input.value,out);return;}
   if(!cache){const response=await fetch("economic-snapshot.json",{cache:"no-cache"});if(!response.ok)throw Error("Unavailable");cache=await response.json();}
   if(id!==serial)return;
   const result=queryEconomic(input.value,cache);out.replaceChildren();
   if(result.error){add(out,"p",result.error);return;}
   if(result.results.length===2&&result.results.every(r=>r.op==="rows")){
    const [x,y]=result.results, a=compareSeries(x,y),card=add(out,"article","");
    add(card,"h3","Matched-year statistical comparison");
    add(card,"p",x.label+" (X) vs "+y.label+" (Y) · "+a.pairs.length+" overlapping years");
    if(a.error)add(card,"p",a.error);
    else{
     add(card,"h2","Pearson r = "+fmt(a.r)+" · R² = "+fmt(a.r2));
     add(card,"p","OLS slope: "+fmt(a.slope)+" Y units per X unit; intercept: "+fmt(a.intercept));
     add(card,"p","Coverage: "+a.pairs[0].year+"–"+a.pairs.at(-1).year+". Only matched years included.");
     const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");
     svg.setAttribute("viewBox","0 0 640 340");svg.setAttribute("role","img");svg.setAttribute("aria-label","Scatterplot of paired annual values with fitted regression line");svg.style.width="100%";svg.style.maxHeight="380px";card.append(svg);
     const xmin=Math.min(...a.pairs.map(p=>p.x)),xmax=Math.max(...a.pairs.map(p=>p.x)),ymin=Math.min(...a.pairs.map(p=>p.y),a.intercept+a.slope*xmin,a.intercept+a.slope*xmax),ymax=Math.max(...a.pairs.map(p=>p.y),a.intercept+a.slope*xmin,a.intercept+a.slope*xmax);
     const sx=v=>65+550*(v-xmin)/(xmax-xmin),sy=v=>275-245*(v-ymin)/(ymax-ymin);
     const shape=(tag,attrs,t)=>{const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);if(t!==undefined)el.textContent=t;svg.append(el);return el};
     for(let i=0;i<=4;i++){const xv=xmin+(xmax-xmin)*i/4,yv=ymin+(ymax-ymin)*i/4;shape("line",{x1:65,y1:sy(yv),x2:615,y2:sy(yv),stroke:"#dce5ef"});shape("text",{x:58,y:sy(yv)+4,"text-anchor":"end","font-size":11},fmt(yv));shape("text",{x:sx(xv),y:295,"text-anchor":"middle","font-size":11},fmt(xv));}
     shape("line",{x1:sx(xmin),y1:sy(a.intercept+a.slope*xmin),x2:sx(xmax),y2:sy(a.intercept+a.slope*xmax),stroke:"#64748b","stroke-dasharray":"5 4","stroke-width":2});
     for(const p of a.pairs){const c=shape("circle",{cx:sx(p.x),cy:sy(p.y),r:5,fill:"#08745e"});const title=document.createElementNS(ns,"title");title.textContent=p.year+": "+fmt(p.x)+", "+fmt(p.y);c.append(title);}
     shape("text",{x:340,y:325,"text-anchor":"middle","font-size":12},x.label+" ("+x.unit+")");
     shape("text",{x:65,y:15,"font-size":12},y.label+" ("+y.unit+")");
     add(card,"p","Exploratory association only. Annual time-series trends, autocorrelation, reverse causation and omitted variables can distort this relationship. No causal or forecasting claim is made.");
     const btn=add(card,"button","Download matched-year CSV");btn.type="button";btn.onclick=()=>{const csv="year,"+x.code+","+y.code+"\n"+a.pairs.map(p=>[p.year,p.x,p.y].join(",")).join("\n");const url=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));const link=document.createElement("a");link.href=url;link.download="civiclens-comparison.csv";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
    }
   }
   for(const r of result.results){
    const card=add(out,"article","");add(card,"h3","Kenya · "+r.label);add(card,"small",r.provider+" · "+r.unit);
    if(!r.rows.length){add(card,"p","No matching "+(r.published?"published":"research-eligible")+" observation is available. No value invented.");if(r.note)add(card,"p",r.note);continue;}
    if(r.summary!==null)add(card,"h2","Mean: "+fmt(r.summary)+" "+r.unit);
    else if(r.rows.length===1){add(card,"h2",r.rows[0].year+": "+fmt(r.rows[0].value)+" "+r.unit);if(Number.isFinite(r.rows[0].debt_kes)){add(card,"h2",money(r.rows[0].debt_kes));add(card,"p","Derived IMF debt amount · "+r.rows[0].amount_classification.replaceAll("_"," ")+" · not a directly reported Treasury figure.");}if(r.published)add(card,"p","Source status: "+(r.rows[0].classification||"unverified").replaceAll("_"," "));}
    else{
     const table=add(card,"table",""), header=add(table,"tr","");add(header,"th","Year");add(header,"th",r.unit);const amounts=r.rows.some(row=>Number.isFinite(row.debt_kes));if(amounts)add(header,"th","Derived debt (KSh trillion)");if(r.published)add(header,"th","Source status");
     for(const row of r.rows){const tr=add(table,"tr","");add(tr,"td",row.year);add(tr,"td",fmt(row.value));if(amounts)add(tr,"td",Number.isFinite(row.debt_kes)?fmt(row.debt_kes/1e12):"Unavailable");if(r.published)add(tr,"td",(row.classification||"unverified").replaceAll("_"," "));}
    }
    add(card,"p",r.coverage+" available annual observations"+(r.requested!==null?" of "+r.requested+" requested years":"")+" · "+(r.op==="rows"?(r.published?"Published IMF series (may include estimates and projections)":"Historical data"):r.op==="mean"?"Arithmetic mean":r.op==="max"?"Maximum":r.op==="min"?"Minimum":"Latest available"));
    if(r.retrieved)add(card,"small","Retrieved "+r.retrieved.slice(0,10));
    if(r.note)add(card,"p",r.note);
    const link=add(card,"a","View original source");link.href=r.provider==="IMF WEO"?"https://www.imf.org/external/datamapper/GGXWDG_NGDP@WEO/KEN":"https://data.worldbank.org/indicator/"+r.code+"?locations=KE";
    const chart=add(card,"button",r.published?"Explore latest IMF outlook":"Explore indicator chart");chart.type="button";chart.style.marginLeft="12px";chart.onclick=()=>{if(r.published){document.getElementById("imf-latest").scrollIntoView();return;}const select=document.getElementById("indicator");select.value=r.code;select.dispatchEvent(new Event("change"));document.getElementById("economics").scrollIntoView();};
   }
  }catch(err){if(id===serial){out.replaceChildren();add(out,"p","Published economic snapshot unavailable. Please try again.");}}
 });
}
