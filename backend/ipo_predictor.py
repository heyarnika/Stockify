"""Small, dependency-light runtime for Stockify's trained IPO regressors."""
import json
import math
from pathlib import Path

MODEL_PATH = Path(__file__).with_name("ipo_model.json")
FIELDS = ("issue_size", "offer_price", "qib", "hni", "rii", "total")
LOG_FIELDS = (0, 2, 3, 4, 5)


class IPOModelUnavailable(Exception):
    pass


def load_model():
    if not MODEL_PATH.is_file():
        raise IPOModelUnavailable(
            "IPO model is not trained yet. Download the historical IPO CSV and run "
            'python ipo_training.py --csv "Initial Public Offering 00.csv" in backend/.'
        )
    with MODEL_PATH.open(encoding="utf-8") as file:
        model = json.load(file)
    if model.get("version") != 1 or not all(key in model.get("models", {}) for key in ("huber", "q10", "q90")):
        raise IPOModelUnavailable("IPO model file is invalid or incompatible; please retrain.")
    return model


def evaluate_linear(model, feature_vector):
    normalized = [(x - mean) / scale for x, mean, scale in
                  zip(feature_vector, model["mean"], model["scale"])]
    return model["intercept"] + sum(coef * value for coef, value in zip(model["coefficients"], normalized))


def predict_ipo(data):
    if not isinstance(data, dict):
        raise ValueError("Send an object containing IPO inputs.")
    values = []
    for field in FIELDS:
        try:
            value = float(data[field])
        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError(f"Please enter a valid number for {field}.") from None
        if not math.isfinite(value) or value < 0 or (field == "offer_price" and value == 0):
            raise ValueError(f"{field} must be a finite positive number (or zero for subscriptions).")
        if value > 1e10:
            raise ValueError(f"{field} is outside the supported input range.")
        values.append(value)

    model = load_model()
    feature_vector = [math.log1p(value) if i in LOG_FIELDS else value for i, value in enumerate(values)]
    middle = evaluate_linear(model["models"]["huber"], feature_vector)
    q10 = evaluate_linear(model["models"]["q10"], feature_vector)
    q90 = evaluate_linear(model["models"]["q90"], feature_vector)
    low, high = min(q10, q90), max(q10, q90)
    # Percentile predictions are estimates, not guaranteed confidence limits.
    return {
        "status": "success",
        "predicted_gain": round(middle, 2),
        "estimated_listing_price": round(values[1] * (1 + middle / 100), 2),
        "range_low": round(low, 2),
        "range_high": round(high, 2),
        "model": model["model"],
        "dataset_end": model["date_max"],
        "note": "Statistical estimates based on historical IPOs, not investment advice. Actual gains can differ substantially."
    }


def model_information():
    model = load_model()
    return {
        "status": "success",
        "sample_count": model["sample_count"],
        "train_count": model["train_count"],
        "test_count": model["test_count"],
        "date_min": model["date_min"],
        "date_max": model["date_max"],
        "dataset_source": model["dataset_source"],
        "evaluation": model["evaluation"],
        "holdout_band_coverage": model["holdout_band_coverage"],
        "holdout_scatter": model["holdout_scatter"],
    }
