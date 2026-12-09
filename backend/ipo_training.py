"""Train the Stockify IPO regression model from the 2010–2025 IPO CSV.

Run: python ipo_training.py --csv "Initial Public Offering 00.csv"
Only pre-listing features are used to predict the recorded listing gain (%).
Evaluation is chronological: pre-2023 training; 2023–2025 holdout.
The deployable Huber and quantile models are then refit on all historical data.
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Lasso, LinearRegression, QuantileRegressor, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.svm import SVR
from sklearn.tree import DecisionTreeRegressor

FEATURES = ["log_issue", "offer_price", "log_qib", "log_hni", "log_rii", "log_total"]
LABELS = ["Issue size", "Offer price", "QIB subscription", "HNI subscription", "Retail subscription", "Total subscription"]
DATA_SOURCE = "https://github.com/nathriddhima/Indian-IPO-EDA/blob/main/Initial%20Public%20Offering%2000.csv"


def load_data(path):
    raw = pd.read_csv(path, encoding="cp1252").iloc[:, :13].copy()
    if len(raw.columns) != 13:
        raise ValueError("Expected the 13 original IPO data columns.")
    raw.columns = ["date", "name", "issue_size", "qib", "hni", "rii", "total",
                   "offer_price", "list_price", "gain", "cmp_bse", "cmp_nse", "cur_gain"]
    for col in ["issue_size", "qib", "hni", "rii", "total", "offer_price", "gain"]:
        raw[col] = pd.to_numeric(raw[col].astype(str).str.replace(",", "", regex=False), errors="coerce")

    def normalize_date(value):
        parts = str(value).strip().split("-")
        if len(parts) == 3 and len(parts[-1]) == 4:
            parts[-1] = parts[-1][-2:]
        return "-".join(parts)

    raw["date"] = pd.to_datetime(raw["date"].map(normalize_date), format="%m-%d-%y", errors="coerce")
    # Deliberately exclude list_price and current market prices: they leak outcomes.
    df = raw[["date", "name", "issue_size", "offer_price", "qib", "hni", "rii", "total", "gain"]].dropna().copy()
    df = df[(df["issue_size"] >= 0) & (df["offer_price"] > 0)]
    for col in ["qib", "hni", "rii", "total"]:
        df = df[df[col] >= 0]
    df = df.sort_values("date").reset_index(drop=True)
    df["log_issue"] = np.log1p(df["issue_size"])
    for col in ["qib", "hni", "rii", "total"]:
        df["log_" + col] = np.log1p(df[col])
    return df


def model_specs():
    return {
        "Baseline (train mean)": None,
        "Linear": make_pipeline(StandardScaler(), LinearRegression()),
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=10)),
        "Lasso": make_pipeline(StandardScaler(), Lasso(alpha=0.5)),
        "Polynomial (deg 2) + Ridge": make_pipeline(StandardScaler(), PolynomialFeatures(2, include_bias=False), StandardScaler(), Ridge(alpha=50)),
        "Decision Tree": DecisionTreeRegressor(max_depth=4, min_samples_leaf=10, random_state=42),
        "Random Forest": RandomForestRegressor(n_estimators=300, max_depth=6, min_samples_leaf=5, random_state=42),
        "Gradient Boosting": GradientBoostingRegressor(n_estimators=200, learning_rate=0.05, max_depth=2, subsample=0.8, random_state=42),
        "SVR (RBF)": make_pipeline(StandardScaler(), SVR(kernel="rbf", C=50, epsilon=5)),
        "Huber": make_pipeline(StandardScaler(), HuberRegressor(epsilon=1.35, alpha=1, max_iter=1000)),
        "Quantile (median)": make_pipeline(StandardScaler(), QuantileRegressor(quantile=0.5, alpha=0.01, solver="highs")),
    }


def serialize_linear_pipeline(pipeline):
    scaler, estimator = pipeline.steps[0][1], pipeline.steps[1][1]
    return {
        "mean": scaler.mean_.tolist(),
        "scale": scaler.scale_.tolist(),
        "coefficients": estimator.coef_.tolist(),
        "intercept": float(estimator.intercept_),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, help="Path to Initial Public Offering 00.csv")
    parser.add_argument("--output", default=str(Path(__file__).with_name("ipo_model.json")))
    args = parser.parse_args()
    df = load_data(args.csv)
    train = df[df.date < pd.Timestamp("2023-01-01")]
    test = df[df.date >= pd.Timestamp("2023-01-01")]
    if len(train) < 50 or len(test) < 20:
        raise ValueError("Dataset needs at least 50 pre-2023 and 20 post-2022 IPOs for the holdout evaluation.")

    X_train, y_train = train[FEATURES], train.gain
    X_test, y_test = test[FEATURES], test.gain
    results = []
    holdout_huber = None
    for name, model in model_specs().items():
        if model is None:
            p_train = np.full(len(train), y_train.mean())
            p_test = np.full(len(test), y_train.mean())
        else:
            model.fit(X_train, y_train)
            p_train = model.predict(X_train)
            p_test = model.predict(X_test)
        results.append({
            "model": name, "train_r2": round(float(r2_score(y_train, p_train)), 4),
            "test_r2": round(float(r2_score(y_test, p_test)), 4),
            "test_mae": round(float(mean_absolute_error(y_test, p_test)), 4),
            "test_rmse": round(float(np.sqrt(mean_squared_error(y_test, p_test))), 4)
        })
        if name == "Huber":
            holdout_huber = p_test.copy()

    qlow_holdout = make_pipeline(StandardScaler(), QuantileRegressor(quantile=0.1, alpha=0.01, solver="highs")).fit(X_train, y_train)
    qhigh_holdout = make_pipeline(StandardScaler(), QuantileRegressor(quantile=0.9, alpha=0.01, solver="highs")).fit(X_train, y_train)
    lows, highs = qlow_holdout.predict(X_test), qhigh_holdout.predict(X_test)
    low, high = np.minimum(lows, highs), np.maximum(lows, highs)
    coverage = float(np.mean((y_test.to_numpy() >= low) & (y_test.to_numpy() <= high)))

    # Final deployment models are fit only AFTER the holdout evaluation.
    final = {
        "huber": make_pipeline(StandardScaler(), HuberRegressor(epsilon=1.35, alpha=1, max_iter=1000)),
        "q10": make_pipeline(StandardScaler(), QuantileRegressor(quantile=0.1, alpha=0.01, solver="highs")),
        "q90": make_pipeline(StandardScaler(), QuantileRegressor(quantile=0.9, alpha=0.01, solver="highs"))
    }
    for model in final.values():
        model.fit(df[FEATURES], df.gain)

    # Sampled, chronological test observations for the chart (all holdout observations).
    scatter = [{"actual": round(float(a), 2), "predicted": round(float(p), 2)}
               for a, p in zip(y_test, holdout_huber)]
    payload = {
        "version": 1,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_source": DATA_SOURCE,
        "sample_count": len(df), "train_count": len(train), "test_count": len(test),
        "date_min": str(df.date.min().date()), "date_max": str(df.date.max().date()),
        "features": FEATURES, "feature_labels": LABELS,
        "model": "Huber regression (scaled features)",
        "models": {name: serialize_linear_pipeline(model) for name, model in final.items()},
        "evaluation": sorted(results, key=lambda x: x["test_mae"]),
        "holdout_band_coverage": round(coverage, 4),
        "holdout_scatter": scatter,
    }
    output = Path(args.output)
    output.write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Saved {output} | {len(df)} IPOs | {len(train)} train, {len(test)} test")
    for item in payload["evaluation"]:
        print(f"{item['model']:<30} Test MAE {item['test_mae']:.2f} | Test R² {item['test_r2']:.3f}")
    print(f"Quantile interval coverage on holdout: {coverage:.1%}")


if __name__ == "__main__":
    main()
