"""Conservative annual time-series forecasts with expanding-origin validation."""
import json
import sys
import warnings
from pathlib import Path
import numpy as np
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.stattools import adfuller
from statsmodels.stats.diagnostic import acorr_ljungbox

MODELS = ("naive", "mean", "drift", "ARIMA(1,0,0)", "ARIMA(1,1,0)", "ARIMA(0,1,1)")

def predict(values, model, horizon):
    values = np.asarray(values, dtype=float)
    if model == "naive":
        return np.repeat(values[-1], horizon)
    if model == "mean":
        return np.repeat(values.mean(), horizon)
    if model == "drift":
        return values[-1] + np.arange(1, horizon+1)*(values[-1]-values[0])/(len(values)-1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = ARIMA(values, order=tuple(int(x) for x in model[6:-1].split(","))).fit()
    if not fit.mle_retvals.get("converged", False):
        raise ValueError("ARIMA failed to converge")
    return np.asarray(fit.forecast(horizon), dtype=float)

def errors_at(v, model, horizon, start, end):
    """All target years stay inside the designated partition."""
    errors = []
    for target in range(start, end):
        origin = target-horizon+1
        if origin < 12:
            continue
        try:
            estimate = predict(v[:origin], model, horizon)[-1]
            if not np.isfinite(estimate):
                return None
            errors.append(float(v[target]-estimate))
        except Exception:
            return None
    return np.array(errors) if errors else None

def metrics(errors):
    if errors is None or not len(errors):
        return None
    return {"mae":float(np.mean(abs(errors))),"rmse":float(np.sqrt(np.mean(errors**2))),"origins":len(errors)}

def finite_or_none(x):
    return float(x) if np.isfinite(x) else None

def analyse(item):
    rows = sorted(item.get("rows", []), key=lambda r:r["year"])
    segment = []
    for row in rows:
        if segment and row["year"] != segment[-1]["year"]+1:
            segment = []
        segment.append(row)
    n = len(segment)
    if n < 20:
        return {"status":"insufficient_data","observations":n,"reason":"At least 20 contiguous annual observations required."}
    v = np.array([r["value"] for r in segment], dtype=float)
    if not np.isfinite(v).all() or np.ptp(v)==0:
        return {"status":"invalid_series"}
    split = n-5
    # Selection is entirely before the holdout. Require common origins across candidates.
    horizon_results = {}
    forecast = []
    for h in (1,2,3):
        calibration = {m:errors_at(v,m,h,11+h,split) for m in MODELS}
        scores = {m:metrics(e) for m,e in calibration.items() if e is not None}
        if "naive" not in scores:
            continue
        chosen = min(scores,key=lambda m:scores[m]["mae"])
        # Report every candidate's holdout performance, but never reselect on holdout.
        holdout = {m:metrics(errors_at(v,m,h,split,n)) for m in MODELS}
        holdout = {m:s for m,s in holdout.items() if s is not None}
        if chosen not in holdout or "naive" not in holdout:
            continue
        # Pre-holdout empirical error envelope; tiny samples cannot calibrate 95% coverage.
        radius = float(np.max(np.abs(calibration[chosen])))
        test_errors = errors_at(v,chosen,h,split,n)
        sensitivity = {}
        for cutoff in (0,3,5):
            if n-cutoff >= 15:
                try:
                    val = predict(v[cutoff:],chosen,h)[-1]
                    if np.isfinite(val):
                        sensitivity[str(segment[cutoff]["year"])] = float(val)
                except Exception:
                    pass
        try:
            point = float(predict(v,chosen,h)[-1])
            if not np.isfinite(point):
                continue
        except Exception:
            continue
        horizon_results[str(h)] = {"model":chosen,"selection":scores,"holdout":holdout,
            "holdout_beats_naive":holdout[chosen]["mae"]<holdout["naive"]["mae"],
            "error_envelope_radius":radius,"envelope_holdout_coverage":float(np.mean(np.abs(test_errors)<=radius)),
            "calibration_origins":len(calibration[chosen]),"sensitivity":sensitivity}
        forecast.append({"year":segment[-1]["year"]+h,"horizon":h,"value":point,
            "lower":point-radius,"upper":point+radius,"model":chosen})
    if "1" not in horizon_results:
        return {"status":"model_failure"}
    diagnostic = {}
    for name,series in (("levels",v),("first_difference",np.diff(v))):
        try:
            result = adfuller(series,maxlag=1,regression="c",autolag=None)
            if np.isfinite(result[1]):
                diagnostic[name]={"statistic":finite_or_none(result[0]),"p_value":float(result[1])}
        except Exception:
            pass
    chosen=horizon_results["1"]["model"]
    try:
        e=errors_at(v,chosen,1,12,n)
        if e is not None and len(e)>=5:
            lb=acorr_ljungbox(e,lags=[min(3,len(e)//5)],return_df=True)
            p=finite_or_none(lb["lb_pvalue"].iloc[0])
            if p is not None:
                diagnostic["forecast_error_ljung_box"]={"p_value":p,"n":len(e)}
    except Exception:
        pass
    # Descriptive break screen in annual changes: largest standardized mean shift.
    changes=np.diff(v)
    candidates=[]
    for k in range(5,len(changes)-4):
        a,b=changes[:k],changes[k:]
        scale=np.sqrt((np.var(a,ddof=1)+np.var(b,ddof=1))/2)
        if scale>0:
            candidates.append((abs(float(b.mean()-a.mean()))/scale,k,float(a.mean()),float(b.mean())))
    break_screen=None
    if candidates:
        effect,k,before,after=max(candidates)
        break_screen={"candidate_year":segment[k+1]["year"],"standardized_shift":effect,
            "mean_change_before":before,"mean_change_after":after,
            "note":"Exploratory scan over candidate breaks; no significance claim or causal interpretation."}
    return {"status":"available","model":chosen,"observations":n,"first_year":segment[0]["year"],
        "last_year":segment[-1]["year"],"selection":horizon_results["1"]["selection"],
        "holdout":horizon_results["1"]["holdout"],"horizons":horizon_results,"diagnostics":diagnostic,
        "break_screen":break_screen,"forecast":forecast,"source":item.get("source"),"retrieved_at":item.get("retrieved_at"),
        "note":"Exploratory forecasts using revised historical data, not real-time vintages. Error envelopes use the largest pre-holdout absolute error; they are not calibrated confidence or prediction intervals. Five holdout targets per horizon; overlapping multi-step errors are dependent. Model choices fixed before holdout; no claim of superiority from small samples."}

def main(path):
    data=json.loads((path/"economic-snapshot.json").read_text())
    # Rates and debt ratio only: avoid misleading unconstrained population forecasts.
    codes=("NY.GDP.MKTP.KD.ZG","FP.CPI.TOTL.ZG","IMF.GGXWDG_NGDP")
    output={code:analyse(data.get(code,{})) for code in codes}
    (path/"forecast-analysis.json").write_text(json.dumps(output,allow_nan=False))
    import hashlib
    from importlib.metadata import version
    manifest={"snapshot_sha256":hashlib.sha256((path/"economic-snapshot.json").read_bytes()).hexdigest(),"numpy":version("numpy"),"statsmodels":version("statsmodels"),"method":"expanding origin; six candidates; horizons 1–3; final five targets held out; no post-holdout reselection"}
    (path/"forecast-methodology.json").write_text(json.dumps(manifest,indent=2))
    print(json.dumps({k:{"status":v["status"],"model":v.get("model"),"observations":v.get("observations"),"holdout":v.get("holdout")} for k,v in output.items()}))

if __name__=="__main__":
    main(Path(sys.argv[1]))
