"use strict";
document.getElementById("forecast-form").addEventListener("submit",async e=>{
 e.preventDefault();const out=document.getElementById("forecast-results"),code=document.getElementById("forecast-indicator").value;
 const add=(tag,t)=>{const el=document.createElement(tag);el.textContent=t;out.append(el);return el};
 out.replaceChildren();add("p","Loading model evaluation…");
 try{
 const response=await fetch("forecast-analysis.json");if(!response.ok)throw Error();
 const a=(await response.json())[code];out.replaceChildren();
 if(!a||a.status!=="available"){add("p","Forecast unavailable: insufficient or invalid data, or model fitting failed.");return;}
 add("h3","Selected model: "+a.model);add("p",a.observations+" contiguous annual observations, "+a.first_year+"–"+a.last_year);
 add("h3","Independent five-year holdout (rolling one-step forecasts)");
 for(const [m,s] of Object.entries(a.holdout))add("p",m+": MAE "+s.mae.toFixed(3)+" · RMSE "+s.rmse.toFixed(3)+" · "+s.origins+" origins");
 add("h3","Model selection: expanding-window validation");
 for(const [m,s] of Object.entries(a.selection))add("p",m+": MAE "+s.mae.toFixed(3)+" · RMSE "+s.rmse.toFixed(3));
 add("h3","Diagnostics (exploratory)");
 for(const [k,d] of Object.entries(a.diagnostics))add("p",k.replaceAll("_"," ")+": p = "+d.p_value.toFixed(4));
 for(const [h,r] of Object.entries(a.horizons||{})){add("h3",h+"-year horizon · "+r.model);for(const [m,s] of Object.entries(r.holdout))add("p",m+": MAE "+s.mae.toFixed(3)+" · RMSE "+s.rmse.toFixed(3));add("p",r.holdout_beats_naive?"Selected model beat naïve on this holdout (preliminary).":"Selected model did not beat naïve on this holdout.");add("p","Empirical error envelope coverage: "+(100*r.envelope_holdout_coverage).toFixed(0)+"% of holdout targets; calibration origins: "+r.calibration_origins);add("p","Training start sensitivity: "+Object.entries(r.sensitivity).map(([y,v])=>y+": "+v.toFixed(2)).join(" · "));}
 if(a.break_screen)add("p","Candidate structural shift: "+a.break_screen.candidate_year+". "+a.break_screen.note);
 add("h3","Three annual point forecasts after last observation");
 for(const r of a.forecast)add("p",r.year+": "+r.value.toFixed(2)+(code.startsWith("IMF")?"% of GDP":"%")+" · "+r.model+" · empirical error envelope ["+r.lower.toFixed(2)+", "+r.upper.toFixed(2)+"]");
 add("p",a.note);add("p","ADF tests have low power with short samples. Forecast-error autocorrelation diagnostics are indicative, not definitive. Model selection uses earlier years only; final forecasts refit on all available observations.");
 const report=add("a","Download full model evaluation JSON");report.href="forecast-analysis.json";add("p","");const manifest=add("a","Reproducibility manifest");manifest.href="forecast-methodology.json";add("p","");
 const link=add("a","Original data source");link.href=code.startsWith("IMF")?"https://www.imf.org/external/datamapper/GGXWDG_NGDP@WEO/KEN":"https://data.worldbank.org/indicator/"+code+"?locations=KE";
 }catch(err){out.replaceChildren();add("p","Forecast analysis unavailable.");}
});
