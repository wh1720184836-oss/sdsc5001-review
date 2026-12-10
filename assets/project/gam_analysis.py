"""Task 3: natural-cubic-regression-spline GAM, using only Task 1 data.

Run: python gam_analysis.py [--data PATH] [--out PATH] [--bootstrap 400]
Course: Topic 7 slides 13-16,25-26; Topic 3 slides 26-34; Topic 8 bootstrap.
No pyGAM dependency: a Gaussian identity-link GAM with one smooth term is
ordinary least squares on a natural spline basis plus linear/factor terms.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy.interpolate import CubicSpline
from scipy.linalg import lstsq
from sklearn.model_selection import GroupKFold
import sklearn
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SEED = 100019
HERE = Path(__file__).resolve().parent


def metrics(y, pred):
    err = np.asarray(y) - np.asarray(pred)
    return {"RMSE": float(np.sqrt(np.mean(err**2))),
            "MAE": float(np.mean(np.abs(err))),
            "R2": float(1 - err @ err / np.sum((y - np.mean(y))**2))}


class NaturalBasis:
    """Natural cubic cardinal basis; LINEAR extrapolation outside boundary knots.

    A k-knot natural cubic spline has k coefficients including its constant.
    Drop one basis column because city intercepts already contain the constant.
    Scaling area by 1000 improves conditioning without changing the function.
    """
    def __init__(self, k):
        self.k = int(k)

    def fit(self, area):
        self.knots = np.unique(np.quantile(np.asarray(area) / 1000,
                                          np.linspace(.01, .99, self.k)))
        if len(self.knots) != self.k:
            raise ValueError("Tied knot quantiles: reduce candidate knot count.")
        self.spline = CubicSpline(self.knots, np.eye(self.k), bc_type="natural")
        return self

    def transform(self, area, derivative=0):
        x = np.asarray(area, dtype=float).reshape(-1) / 1000
        lo, hi = self.knots[[0, -1]]
        xc = np.clip(x, lo, hi)
        b = self.spline(xc, nu=derivative)
        if derivative == 0:
            b += (x - xc)[:, None] * self.spline(xc, nu=1)
        elif derivative == 1:
            b /= 1000
        else:
            b[(x < lo) | (x > hi)] = 0
            b /= 1000**derivative
        return b[:, 1:]


def fixed_effect_fit(X, y, city_code, n_city, weights=None):
    """Exact city fixed-effects OLS via weighted within-city demeaning.

    The normal equations eliminate all city intercepts. This is equivalent to
    including a dummy for every observed city, without a large dense matrix.
    Unseen cities receive the weighted mean city effect, defined to be zero.
    """
    w = np.ones(len(y)) if weights is None else np.asarray(weights, float)
    count = np.bincount(city_code, weights=w, minlength=n_city)
    denom = np.maximum(count, 1)
    cx = np.column_stack([np.bincount(city_code, weights=w*X[:, j],
                                    minlength=n_city) for j in range(X.shape[1])])
    cy = np.bincount(city_code, weights=w*y, minlength=n_city)
    xbar = cx / denom[:, None]
    ybar = cy / denom
    # Small cross-products avoid building thousands of dummy columns.
    gram = X.T @ (w[:, None]*X) - cx.T @ xbar
    rhs = X.T @ (w*y) - cx.T @ ybar
    beta, _, rank, _ = lstsq(gram, rhs, cond=1e-10, lapack_driver="gelsd")
    city_intercepts = ybar - xbar @ beta
    global_intercept = np.sum(w*(y-X @ beta))/w.sum()
    city_intercepts[count == 0] = global_intercept
    return beta, city_intercepts, global_intercept, int(rank)


class RentalGAM:
    def __init__(self, numeric, k=None):
        self.numeric = numeric
        self.k = k

    def fit(self, df):
        self.medians = df[self.numeric].median().fillna(0)
        z = df[self.numeric].fillna(self.medians).to_numpy(float)
        # Preserve the distinction between unknown and zero for rooms as well.
        z = np.column_stack([z, df.bedrooms.isna(), df.bathrooms.isna()])
        self.center = z.mean(axis=0)
        self.scale = z.std(axis=0)
        self.scale[self.scale < 1e-10] = 1
        controls = (z-self.center)/self.scale
        if self.k is None:
            self.area_center = float(df.square_feet.mean())
            area = (df.square_feet.to_numpy()[:, None]-self.area_center)/1000
        else:
            self.basis = NaturalBasis(self.k).fit(df.square_feet)
            area = self.basis.transform(df.square_feet)
        self.X = np.column_stack([area, controls])
        self.n_area = area.shape[1]
        self.y = df.price.to_numpy(float)
        self.city_code, self.cities = pd.factorize(df.city_key, sort=True)
        self.beta, self.city_intercepts, self.global_intercept, self.rank = fixed_effect_fit(
            self.X, self.y, self.city_code, len(self.cities))
        return self

    def design(self, df):
        z = df[self.numeric].fillna(self.medians).to_numpy(float)
        z = np.column_stack([z, df.bedrooms.isna(), df.bathrooms.isna()])
        controls = (z-self.center)/self.scale
        if self.k is None:
            area = (df.square_feet.to_numpy()[:, None]-self.area_center)/1000
        else:
            area = self.basis.transform(df.square_feet)
        return np.column_stack([area, controls])

    def predict(self, df):
        code = self.cities.get_indexer(df.city_key)
        intercepts = np.full(len(df), self.global_intercept)
        seen = code >= 0
        intercepts[seen] = self.city_intercepts[code[seen]]
        return intercepts + self.design(df) @ self.beta

    def curve(self, grid, reference=900, beta=None, intercept=None):
        beta = self.beta if beta is None else beta
        intercept = self.global_intercept if intercept is None else intercept
        if self.k is None:
            b = (np.asarray(grid)[:, None]-self.area_center)/1000
            r = (reference-self.area_center)/1000
            slope = np.full(len(grid), beta[0]/1000)
        else:
            b = self.basis.transform(grid)
            r = self.basis.transform([reference])[0]
            slope = self.basis.transform(grid, derivative=1) @ beta[:self.n_area]
        rent = intercept + b @ beta[:self.n_area]
        effect = (b-r) @ beta[:self.n_area]
        unit = rent / grid
        unit_slope = (np.asarray(grid)*slope-rent)/np.asarray(grid)**2
        return np.column_stack([effect, rent, unit, slope, unit_slope])


def plot_results(train, curve, linear_curve, cv_summary, folds, out, k):
    plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":10,
                         "axes.spines.top":False, "axes.spines.right":False,
                         "axes.titlesize":12, "figure.dpi":140,
                         "savefig.dpi":240})
    blue, orange = "#176B87", "#BA5B37"
    x = curve.area_sqft
    def save(fig, name):
        fig.savefig(out/"figures"/(name+".png"), bbox_inches="tight")
        fig.savefig(out/"figures"/(name+".pdf"), bbox_inches="tight")
        plt.close(fig)
    def panels(ax1, ax2):
        ax1.fill_between(x, curve.effect_lo, curve.effect_hi, color=blue, alpha=.17)
        ax1.plot(x, curve.effect, color=blue, lw=2, label=f"GAM ({k} knots)")
        ax1.plot(x, linear_curve[:, 0], color=orange, ls="--", lw=1.6,
                 label="Matched linear area")
        ax1.axhline(0,color="0.7",lw=.7)
        ax1.set(xlabel="Apartment area (sq ft)", ylabel="Rent change vs 900 sq ft (USD/month)",
                title="A  Adjusted area effect")
        ax1.legend(frameon=False,fontsize=8,loc="upper left")
        ax2.fill_between(x, curve.unit_lo, curve.unit_hi, color=blue, alpha=.17)
        ax2.plot(x, curve.unit, color=blue,lw=2)
        ax2.plot(x, linear_curve[:, 2], color=orange,ls="--",lw=1.6)
        ax2.set(xlabel="Apartment area (sq ft)",ylabel="Standardized rent / area (USD/sq ft/month)",
                title="B  Adjusted rent per square foot")
        for ax in [ax1,ax2]:
            ax.grid(axis="y",alpha=.16)
            # Data density: training deciles, without scattering 80K points.
            q = np.quantile(train.square_feet,np.linspace(.1,.9,9))
            ax.plot(q,np.full(9,.015),"|",color="0.45",transform=ax.get_xaxis_transform(),
                    markersize=6,clip_on=False)
    fig, axes=plt.subplots(1,2,figsize=(10,3.4),layout="constrained")
    panels(*axes)
    save(fig,"01_report_RQ2")
    fig, axes=plt.subplots(1,3,figsize=(14,4),layout="constrained")
    panels(*axes[:2])
    ax=axes[2]
    ax.fill_between(x,curve.unit_slope_lo,curve.unit_slope_hi,color=blue,alpha=.17)
    ax.plot(x,curve.unit_slope,color=blue,lw=2)
    ax.axhline(0,color=orange,ls="--")
    ax.set(xlabel="Apartment area (sq ft)",ylabel="Change in unit rent per extra sq ft",
           title="C  Unit rent slope")
    ax.grid(axis="y",alpha=.16)
    save(fig,"02_effects_and_unit_rent_slope")
    fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
    gam=cv_summary[cv_summary.model.eq("GAM")].sort_values("knots")
    ax.errorbar(gam.knots,gam.mean_RMSE,yerr=gam.sd_RMSE,fmt="o-",capsize=4,
                color=blue,label="GAM: mean +/- fold SD")
    baseline=cv_summary.loc[cv_summary.model.eq("Linear_area"),"mean_RMSE"].iloc[0]
    ax.axhline(baseline,color=orange,ls="--",label="Matched linear-area model")
    ax.set(xlabel="Total natural spline knots (including boundaries)",
           ylabel="Validation RMSE (USD/month)",title="Grouped 5-fold cross-validation")
    ax.legend(frameon=False,fontsize=8);ax.grid(axis="y",alpha=.16)
    save(fig,"03_cross_validation")


def run(data, out, bootstrap=400):
    out.mkdir(parents=True,exist_ok=True)
    (out/"figures").mkdir(exist_ok=True)
    manifest=json.loads((data.parent/"feature_manifest.json").read_text(encoding="utf-8"))
    numeric=[c for c in manifest["M2_add_amenities"] if c not in ["city_key","square_feet"]]
    df=pd.read_csv(data,dtype={"id":str,"property_group":str})
    train=df[df.split.eq("train")].reset_index(drop=True)
    test=df[df.split.eq("test")].reset_index(drop=True)
    assert set(train.property_group).isdisjoint(set(test.property_group))
    assert train.price.gt(0).all() and train.square_feet.gt(0).all()
    assert not set(numeric)&set(manifest["never_use_as_predictors"])
    splitter=GroupKFold(n_splits=5,shuffle=True,random_state=SEED)
    folds=np.full(len(train),-1)
    partitions=list(splitter.split(train,groups=train.property_group))
    for fold,(fit_idx,val_idx) in enumerate(partitions):
        assert set(train.property_group.iloc[fit_idx]).isdisjoint(
            set(train.property_group.iloc[val_idx]))
        folds[val_idx]=fold
    assignment=df[["id","_raw_row","property_group","split"]].copy()
    assignment["cv_fold"]=-1
    assignment.loc[df.split.eq("train"),"cv_fold"]=folds
    assignment.to_csv(out/"cv_fold_assignment.csv",index=False)
    results=[]
    candidate_knots=[None,4,6,8,10,12]
    oof={k:np.full(len(train),np.nan) for k in candidate_knots}
    for fold,(fit_idx,val_idx) in enumerate(partitions):
        fit,val=train.iloc[fit_idx],train.iloc[val_idx]
        for k in candidate_knots:
            start=time.perf_counter()
            model=RentalGAM(numeric,k).fit(fit)
            fit_time=time.perf_counter()-start
            pred=model.predict(val)
            oof[k][val_idx]=pred
            results.append({"model":"Linear_area" if k is None else "GAM",
                            "knots":0 if k is None else k,"fold":fold,
                            "train_n":len(fit),"valid_n":len(val),
                            "fit_seconds":fit_time,"rank":model.rank,
                            "unseen_city_n":int((~val.city_key.isin(model.cities)).sum()),
                            **metrics(val.price.to_numpy(),pred)})
        print(f"Completed CV fold {fold+1}/5",flush=True)
    cv=pd.DataFrame(results)
    cv.to_csv(out/"cv_fold_results.csv",index=False)
    summary=cv.groupby(["model","knots"]).agg(
        mean_RMSE=("RMSE","mean"),sd_RMSE=("RMSE","std"),
        mean_MAE=("MAE","mean"),mean_R2=("R2","mean"),
        mean_fit_seconds=("fit_seconds","mean")).reset_index()
    summary.to_csv(out/"cv_summary.csv",index=False)
    # ONLY CV RMSE selects the smoother; no test outcomes used here.
    best=int(summary[summary.model.eq("GAM")].sort_values(["mean_RMSE","knots"]).iloc[0].knots)
    start=time.perf_counter()
    model=RentalGAM(numeric,best).fit(train)
    final_fit_seconds=time.perf_counter()-start
    linear=RentalGAM(numeric,None).fit(train)
    pd.DataFrame({"id":train.id,"property_group":train.property_group,"cv_fold":folds,
                  "price":train.price,"gam_oof":oof[best],
                  "matched_linear_oof":oof[None]}).to_csv(out/"oof_predictions.csv",index=False)
    # Standardization averages other terms over TRAINING listing composition.
    # No individual apartment is claimed to have these average characteristics.
    # Primary displayed range is train 5th-95th percentile; tails retained in fitting.
    lo,hi=np.quantile(train.square_feet,[.05,.95])
    grid=np.unique(np.r_[np.linspace(lo,hi,180),600,900,1200])
    grid=grid[(grid>=lo)&(grid<=hi)]
    point=model.curve(grid)
    linear_curve=linear.curve(grid)
    rng=np.random.default_rng(SEED)
    group_code,groups=pd.factorize(train.property_group,sort=True)
    boots=np.empty((bootstrap,len(grid),5))
    contrast_boot=[]
    a=model.basis.transform([600,1200])
    da=model.basis.transform([600,1200],derivative=1)
    for b in range(bootstrap):
        counts=np.bincount(rng.integers(0,len(groups),len(groups)),minlength=len(groups))
        weights=counts[group_code].astype(float)
        beta,city_intercepts,intercept,_=fixed_effect_fit(
            model.X,model.y,model.city_code,len(model.cities),weights)
        boots[b]=model.curve(grid,beta=beta,intercept=intercept)
        r=intercept+a @ beta[:model.n_area]
        contrast_boot.append([r[1]-r[0],r[1]/1200-r[0]/600,
                              100*((r[1]/1200)/(r[0]/600)-1)])
        if (b+1)%100==0: print(f"Training group bootstrap {b+1}/{bootstrap}",flush=True)
    bands=np.quantile(boots,[.025,.975],axis=0)
    curve=pd.DataFrame({"area_sqft":grid})
    for j,name in enumerate(["effect","rent","unit","rent_slope","unit_slope"]):
        curve[name]=point[:,j]
        curve[name+"_lo"]=bands[0,:,j]
        curve[name+"_hi"]=bands[1,:,j]
    curve.to_csv(out/"effect_curves.csv",index=False)
    contrast_point=model.curve(np.array([600.,1200.]))
    cp=[contrast_point[1,1]-contrast_point[0,1],contrast_point[1,2]-contrast_point[0,2],
        100*(contrast_point[1,2]/contrast_point[0,2]-1)]
    contrast_ci=np.quantile(contrast_boot,[.025,.975],axis=0)
    contrast=pd.DataFrame({"contrast":["rent_1200_minus_600_USD","unit_rent_1200_minus_600",
                                       "unit_rent_percent_change_600_to_1200"],
                           "estimate":cp,"ci_lo":contrast_ci[0],"ci_hi":contrast_ci[1]})
    contrast.to_csv(out/"rq2_contrasts.csv",index=False)
    # Saved selected model is enough to reproduce predictions without refitting.
    # Joblib is convenient for teammates; only load trusted local model files.
    import joblib
    import copy
    saved_model=copy.copy(model)
    for attribute in ["X","y","city_code"]:
        delattr(saved_model,attribute)
    joblib.dump(saved_model,out/"gam_model.joblib")
    # Final, single locked holdout evaluation, after all model selection.
    pred=model.predict(test)
    pred_linear=linear.predict(test)
    test_rows=[]
    for label,prediction,k in [("GAM",pred,best),("Linear_area",pred_linear,0)]:
        test_rows.append({"model":label,"knots":k,"n":len(test),
                          "negative_predictions":int((prediction<0).sum()),
                          **metrics(test.price.to_numpy(),prediction)})
    test_table=pd.DataFrame(test_rows)
    test_table.to_csv(out/"test_metrics.csv",index=False)
    pd.DataFrame({"id":test.id,"property_group":test.property_group,
                  "price":test.price,"gam_prediction":pred,
                  "matched_linear_prediction":pred_linear}).to_csv(out/"test_predictions.csv",index=False)
    # No test metric CI: Task 4 owns the common comparison and its bootstrap CIs.
    plot_results(train,curve,linear_curve,summary,cv,out,best)
    best_cv=summary.query("model == 'GAM' and knots == @best").iloc[0]
    base_cv=summary.query("model == 'Linear_area'").iloc[0]
    info={"seed":SEED,"data_sha256":hashlib.sha256(data.read_bytes()).hexdigest(),
          "train_n":len(train),"test_n":len(test),"train_groups":len(groups),
          "train_cities":len(model.cities),"test_unseen_city_n":int((~test.city_key.isin(model.cities)).sum()),
          "selected_total_knots":best,"selected_smooth_df_including_constant":best,
          "knots_sqft":(model.basis.knots*1000).tolist(),
          "fit_seconds":final_fit_seconds,"numeric_predictors":numeric,
          "training_range_sqft":[int(train.square_feet.min()),int(train.square_feet.max())],
          "curve_range_sqft":[float(lo),float(hi)],"reference_area_sqft":900,
          "bootstrap_replicates":bootstrap,"bootstrap_unit":"property_group",
          "bootstrap_conditioning":"selected knots, training imputation/scaling, and design fixed; refit coefficients and city effects; composition reweighted in each replicate",
          "cv_rmse_improvement_percent":float(100*(1-best_cv.mean_RMSE/base_cv.mean_RMSE)),
          "negative_unit_slope_grid_fraction":float(np.mean(point[:,4]<0)),
          "negative_unit_slope_upper_ci_grid_fraction":float(np.mean(bands[1,:,4]<0)),
          "standardized_600_1200":contrast_point[:,1:3].tolist(),
          "versions":{"python":platform.python_version(),"numpy":np.__version__,
                      "pandas":pd.__version__,"scipy":scipy.__version__,
                      "scikit-learn":sklearn.__version__,"matplotlib":matplotlib.__version__}}
    (out/"run_summary.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
    print(summary.to_string(index=False),flush=True)
    print(test_table.to_string(index=False),flush=True)
    print(contrast.to_string(index=False),flush=True)
    return info


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,default=HERE/"source/eda_outputs/apartments_100K_clean.csv")
    parser.add_argument("--out",type=Path,default=HERE/"outputs")
    parser.add_argument("--bootstrap",type=int,default=400)
    args=parser.parse_args()
    # Imported from a module name so saved objects can be loaded by teammates.
    from gam_analysis import run as run_analysis
    run_analysis(args.data,args.out,args.bootstrap)
