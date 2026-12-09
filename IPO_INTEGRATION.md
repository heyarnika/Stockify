# Stockify — IPO Listing Gain Predictor

This branch integrates **Indian IPO listing-day gain regression** into the existing Stockify React + Flask application. Existing stock forecasts, FinAdvisor, dashboard, and historical pages are retained.

## Feature

Open **IPO Predictor** in the main navigation or visit `http://localhost:5173/ipo`. Enter issue size (₹ crores), offer price (₹), QIB/HNI/retail/overall subscription (multiples). The app estimates IPO listing-day percentage gain, implied listing price, and a modeled 10th–90th percentile interval.

The **Model Analysis** section compares linear, polynomial, Ridge, Lasso, tree, random forest, gradient boosting, SVR, Huber, and median quantile regression. It shows chronological train/test R², MAE, RMSE, a Huber actual-vs-predicted plot, and quantile-band coverage.

## Start

1. Install frontend packages in repository root: `npm install`.
2. Install backend Python packages: `cd backend` then `pip install -r req.txt`.
3. Obtain the CSV from [Indian IPO dataset source](https://github.com/nathriddhima/Indian-IPO-EDA/blob/main/Initial%20Public%20Offering%2000.csv). In `backend/`, run `python ipo_training.py --csv "path/to/Initial Public Offering 00.csv"`. This generates `backend/ipo_model.json`.
4. Run `python main.py` from `backend/` to start Flask on port 5000 (existing MongoDB configuration and other backend dependencies still apply).
5. In a second terminal at the repo root, run `npm run dev` and visit `http://localhost:5173/ipo`.

The GitHub workflow `.github/workflows/train-ipo.yml` also downloads the public historical dataset, trains the models, performs a prediction smoke test, and commits the portable JSON model coefficients to the feature branch. The model can be trained locally if workflow permissions prevent pushing.

Set `VITE_API_URL` (example: `http://localhost:5000`) if Flask runs on another host/port.

## API

- `POST /ipo/predict` — JSON with six numeric inputs `issue_size`, `offer_price`, `qib`, `hni`, `rii`, `total`.
- `GET /ipo/models` — holdout model comparison and scatter data.
- If the model hasn't been trained, the API returns HTTP 503 and an actionable explanation; predictions are **never faked**.

Example POST:

```json
{"issue_size":500,"offer_price":100,"qib":20,"hni":12,"rii":5,"total":12}
```

## Methodology (for viva)

- Target: CSV's historical **Listing Gain (%)** = (listing price – offer price) / offer price × 100.
- Features: six values known **before IPO listing**. Never use listing price, current market price, or current gain as inputs (this would leak the target).
- Preprocessing: `log1p` on issue size and subscription multiples; scale within estimator pipelines (scaler fits on training data).
- Evaluation: pre-2023 training, 2023–2025 holdout. No random train/test shuffle. Refit deployment models on the full historical dataset only **after** reporting holdout metrics.
- Point estimate: **Huber regression** is comparatively resistant to exceptional listing gains.
- Interval: 10th and 90th **quantile regressions**, fitted separately. This is a modeled prediction interval and is **not guaranteed** to cover 80% of future IPO gains.
- Metrics: MAE and RMSE are errors in percentage points; R² can be negative.
- The project is educational, **not financial advice**. Its trained data ends in August 2025 and does not automatically include 2026 IPOs, market sentiment, sector, or unofficial grey-market premium.

## Notes on integration

The existing Flask server includes MongoDB authentication and stock forecast logic. This feature is additive; it does not replace those routes. The training script uses pandas/scikit-learn/SciPy already in the backend dependency stack (SciPy is a scikit-learn dependency). Model prediction itself uses Python's standard library and the generated JSON artifact.

Historical dataset credit: [nathriddhima/Indian-IPO-EDA](https://github.com/nathriddhima/Indian-IPO-EDA). No source CSV is copied into Stockify.
