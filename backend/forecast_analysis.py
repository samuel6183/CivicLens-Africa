"""Conservative annual time-series forecasts with expanding-origin validation."""
import json
import sys
import warnings
from pathlib import Path
import numpy as np
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.stattools import adfuller
from statsmodels.stats.diagnostic import acorr_ljungbox

MODELS = ("naive", "drift", "ARIMA(1,1,0)")

def predict(values, model, horizon):
    values = np.asarray(values, dtype=float)
    if model == "naive":
        return np.repeat(values[-1], horizon)
    if model == "drift":
        return values[-1] + np.arange(1, horizon+1)*(values[-1]-values[0])/(len(values)-1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = ARIMA(values, order=(1,1,0)).fit()
    if not fit.mle_retvals.get("converged", False):
        raise ValueError("ARIMA failed to converge")
    return np.asarray(fit.forecast(horizon), dtype=float)

def analyse(item):
    rows = sorted(item.get("rows", []), key=lambda r:r["year"])
    # Restrict to the most recent contiguous annual segment; do not impute.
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
    # Hold out last five years for independent evaluation; earlier origins select model.
    split = n-5
    scores = {}
    for model in MODELS:
        try:
            errors = np.array([v[t]-predict(v[:t],model,1)[0] for t in range(12,split)])
            if not np.isfinite(errors).all():
                continue
            scores[model] = {"mae":float(np.mean(abs(errors))),"rmse":float(np.sqrt(np.mean(errors**2))),"origins":len(errors)}
        except Exception:
            continue
    if not scores:
        return {"status":"model_failure"}
    chosen = min(scores,key=lambda m:scores[m]["mae"])
    holdout = {}
    for model in ("naive",chosen):
        try:
            errors = np.array([v[t]-predict(v[:t],model,1)[0] for t in range(split,n)])
            if np.isfinite(errors).all():
                holdout[model] = {"mae":float(np.mean(abs(errors))),"rmse":float(np.sqrt(np.mean(errors**2))),"origins":len(errors)}
        except Exception:
            pass
    if chosen not in holdout:
        return {"status":"model_failure"}
    diagnostic = {}
    for name,series in (("levels",v),("first_difference",np.diff(v))):
        try:
            result = adfuller(series, maxlag=1, regression="c", autolag=None)
            diagnostic[name] = {"statistic":float(result[0]),"p_value":float(result[1])}
        except Exception:
            pass
    try:
        # Expanding-origin one-step errors, not in-sample residuals.
        errors = np.array([v[t]-predict(v[:t],chosen,1)[0] for t in range(12,n)])
        lb = acorr_ljungbox(errors,lags=[min(3,len(errors)//5)],return_df=True)
        diagnostic["forecast_error_ljung_box"] = {"p_value":float(lb["lb_pvalue"].iloc[0]),"n":len(errors)}
    except Exception:
        pass
    try:
        pred = predict(v,chosen,3)
        if not np.isfinite(pred).all():
            raise ValueError("Nonfinite forecast")
    except Exception:
        return {"status":"model_failure"}
    return {"status":"available","model":chosen,"observations":n,"first_year":segment[0]["year"],"last_year":segment[-1]["year"],"selection":scores,"holdout":holdout,"diagnostics":diagnostic,"forecast":[{"year":segment[-1]["year"]+i+1,"value":float(y)} for i,y in enumerate(pred)],"source":item.get("source"),"retrieved_at":item.get("retrieved_at"),"note":"Exploratory point forecasts; small annual samples, no calibrated prediction intervals. Historical source estimates may be revised."}

def main(path):
    data=json.loads((path/"economic-snapshot.json").read_text())
    # Rates and debt ratio only: avoid misleading unconstrained population forecasts.
    codes=("NY.GDP.MKTP.KD.ZG","FP.CPI.TOTL.ZG","IMF.GGXWDG_NGDP")
    output={code:analyse(data.get(code,{})) for code in codes}
    (path/"forecast-analysis.json").write_text(json.dumps(output,allow_nan=False))
    print(json.dumps({k:{"status":v["status"],"model":v.get("model"),"observations":v.get("observations"),"holdout":v.get("holdout")} for k,v in output.items()}))

if __name__=="__main__":
    main(Path(sys.argv[1]))
