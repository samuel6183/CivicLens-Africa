"use strict";
document.getElementById("debt-load").onclick=async()=>{
 const out=document.getElementById("debt-results");
 const add=(tag,t)=>{const e=document.createElement(tag);e.textContent=t;out.append(e);return e};
 out.replaceChildren();add("p","Loading debt evaluation…");
 try{const res=await fetch("debt-analysis.json");if(!res.ok)throw Error();const a=await res.json();out.replaceChildren();
 add("p","Matched contiguous annual observations: "+a.aligned_years);
 if(a.status!=="available"){add("p",a.reason||"Insufficient validation data.");return;}
 for(const [h,r] of Object.entries(a.horizons)){add("h3",h+"-year horizon · selected before holdout: "+r.selected);
 for(const [m,s] of Object.entries(r.holdout))add("p",m+" · MAE "+s.mae.toFixed(3)+" · RMSE "+s.rmse.toFixed(3));
 add("p",r.beats_naive===true?"Selected model beat naïve on this small holdout.":"No demonstrated improvement over naïve.");
 if(r.coverage!==null)add("p","Empirical envelope coverage: "+(100*r.coverage).toFixed(0)+"% (not calibrated probability).");}
 add("h3","Conditional debt scenarios");
 for(const [name,s] of Object.entries(a.scenarios)){add("h3",name.replaceAll("_"," "));add("p",Object.entries(s.assumptions).map(([k,v])=>k.replaceAll("_"," ")+": "+v.toFixed(2)).join(" · "));add("p",s.path.map(r=>r.year+": "+r.debt_pct_gdp.toFixed(2)+"%").join(" · "));}
 add("p",a.scenario_note);add("p",a.note);
 }catch(e){out.replaceChildren();add("p","Debt research report unavailable.");}
};
