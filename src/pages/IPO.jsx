import { useEffect, useState } from 'react';
import axios from 'axios';
import { ScatterChart, Scatter, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from 'recharts';
import Iponav from '../components/Iponav';
import './IPO.css';

const API = import.meta.env.VITE_API_URL || 'http://localhost:5000';
const fields = [
  { name: 'issue_size', label: 'Issue size (₹ crore)', hint: 'Total value of shares offered' },
  { name: 'offer_price', label: 'Offer price (₹)', hint: 'Issue price per share' },
  { name: 'qib', label: 'QIB subscription (×)', hint: 'Institutional investor demand' },
  { name: 'hni', label: 'HNI subscription (×)', hint: 'High net-worth investor demand' },
  { name: 'rii', label: 'Retail subscription (×)', hint: 'Retail investor demand' },
  { name: 'total', label: 'Total subscription (×)', hint: 'Overall demand' },
];
const initial = { issue_size: 500, offer_price: 100, qib: 20, hni: 12, rii: 5, total: 12 };
const pct = (value) => (value > 0 ? '+' : '') + Number(value).toFixed(2) + '%';
const money = (value) => '₹' + Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 });

function IPO() {
  const [inputs, setInputs] = useState(initial);
  const [result, setResult] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [error, setError] = useState('');
  const [metricsError, setMetricsError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let active = true;
    axios.get(`${API}/ipo/models`)
      .then(({ data }) => { if (active) setMetrics(data); })
      .catch((err) => { if (active) setMetricsError(err.response?.data?.error || 'Model metrics unavailable.'); });
    return () => { active = false; };
  }, []);

  const submit = async (event) => {
    event.preventDefault();
    setError('');
    setResult(null);
    setLoading(true);
    try {
      const payload = Object.fromEntries(Object.entries(inputs).map(([key, value]) => [key, Number(value)]));
      const { data } = await axios.post(`${API}/ipo/predict`, payload);
      setResult(data);
    } catch (err) {
      setError(err.response?.data?.error || 'Prediction failed. Check that the Flask server is running.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="pagebg">
      <Iponav />
      <main className="ipo-page">
        <div className="ipo-heading">
          <span className="ipo-eyebrow">STOCKIFY · FINTECH ANALYTICS</span>
          <h1>IPO Listing Gain Predictor</h1>
          <p>Estimate the listing-day return of an Indian IPO using demand and issue details available before listing.</p>
        </div>
        <div className="ipo-grid">
          <section className="ipo-panel">
            <div className="ipo-panel-head"><h2>Enter IPO details</h2><span>6 inputs</span></div>
            <form onSubmit={submit}>
              <div className="ipo-fields">
                {fields.map((field) => (
                  <label className="ipo-field" key={field.name}>
                    <span>{field.label}</span>
                    <input type="number" inputMode="decimal" step="any" min={field.name === 'offer_price' ? '0.01' : '0'} required
                      value={inputs[field.name]} onChange={(e) => setInputs({ ...inputs, [field.name]: e.target.value })} />
                    <small>{field.hint}</small>
                  </label>
                ))}
              </div>
              <button className="ipo-button" type="submit" disabled={loading}>{loading ? 'Calculating…' : 'Predict Listing Gain →'}</button>
              {error && <p className="ipo-alert" role="alert">{error}</p>}
            </form>
          </section>
          <section className="ipo-panel ipo-results" aria-live="polite">
            <div className="ipo-panel-head"><h2>Prediction summary</h2><span>Huber + Quantile</span></div>
            {result ? (
              <>
                <p className="ipo-muted">Estimated listing gain</p>
                <div className={'ipo-gain ' + (result.predicted_gain >= 0 ? 'positive' : 'negative')}>{pct(result.predicted_gain)}</div>
                <div className="ipo-price"><span>Estimated listing price</span><strong>{money(result.estimated_listing_price)}</strong></div>
                <div className="ipo-range"><span>Estimated 10th–90th percentile range</span>
                  <strong>{pct(result.range_low)} to {pct(result.range_high)}</strong>
                  <small>This is a modeled range, not a guaranteed outcome or a calibrated confidence interval.</small>
                </div>
                <p className="ipo-note">{result.note}</p>
              </>
            ) : (
              <div className="ipo-empty"><div className="ipo-empty-icon">📈</div>
                <h3>Your analysis appears here</h3><p>Enter the IPO subscription figures and click Predict Listing Gain. No example estimates are shown as real results.</p></div>
            )}
          </section>
        </div>
        <section className="ipo-panel ipo-analysis">
          <div className="ipo-panel-head"><div><h2>Regression Model Analysis</h2><p className="ipo-muted">Chronological evaluation: older IPOs for training, IPOs from 2023 onward for testing.</p></div><span>Capstone diagnostics</span></div>
          {metrics ? (
            <>
              <div className="ipo-stat-row">
                <div><span>Historical IPOs</span><strong>{metrics.sample_count}</strong></div>
                <div><span>Train / test</span><strong>{metrics.train_count} / {metrics.test_count}</strong></div>
                <div><span>Historical coverage</span><strong>{metrics.date_min} to {metrics.date_max}</strong></div>
                <div><span>Quantile band coverage (holdout)</span><strong>{(metrics.holdout_band_coverage * 100).toFixed(1)}%</strong></div>
              </div>
              <div className="ipo-table-scroll"><table className="ipo-table">
                <thead><tr><th>Regression model</th><th>Train R²</th><th>Test R²</th><th>Test MAE (percentage points)</th><th>Test RMSE (percentage points)</th></tr></thead>
                <tbody>{metrics.evaluation.map((row) => <tr key={row.model} className={row.model === 'Huber' ? 'ipo-highlight' : ''}>
                  <td>{row.model}</td><td>{row.train_r2.toFixed(3)}</td><td>{row.test_r2.toFixed(3)}</td>
                  <td>{row.test_mae.toFixed(2)}</td><td>{row.test_rmse.toFixed(2)}</td>
                </tr>)}</tbody>
              </table></div>
              <h3 className="ipo-chart-title">Actual vs predicted listing gains · Huber holdout</h3>
              <div className="ipo-chart"><ResponsiveContainer width="100%" height={320}>
                <ScatterChart margin={{ top: 14, right: 26, bottom: 24, left: 12 }}>
                  <CartesianGrid strokeDasharray="3 3" /><XAxis type="number" dataKey="actual" name="Actual gain" unit="%" label={{ value: 'Actual gain (%)', position: 'insideBottom', offset: -12 }} />
                  <YAxis type="number" dataKey="predicted" name="Predicted gain" unit="%" label={{ value: 'Predicted gain (%)', angle: -90, position: 'insideLeft' }} />
                  <Tooltip cursor={{ strokeDasharray: '3 3' }} formatter={(v) => pct(v)} /><ReferenceLine y={0} stroke="#94a3b8" strokeDasharray="4 4" />
                  <Scatter name="IPOs" data={metrics.holdout_scatter} fill="#3b82f6" />
                </ScatterChart>
              </ResponsiveContainer></div>
              <p className="ipo-note">MAE and RMSE measure errors in percentage points. Test R² can be negative. The deployment model is refitted on all historical IPOs after this holdout evaluation.</p>
              <p className="ipo-source">Historical data: <a href={metrics.dataset_source} target="_blank" rel="noreferrer">Indian IPO dataset (2010–2025)</a>.</p>
            </>
          ) : <p className="ipo-note">{metricsError || 'Loading metrics…'} The analysis becomes available after training the model.</p>}
        </section>
      </main>
    </div>
  );
}

export default IPO;
