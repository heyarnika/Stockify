import { Link } from 'react-router-dom';
import './Dashnav.css';

function Historicalnav() {
  return (
    <nav className="dashnav">
      <div className="left-section">
        <Link to="/" style={{ display: 'flex', alignItems: 'center' }}>
          <span className="logo-icon">📈</span> 
          <span className="logo-text">Stockify</span>
        </Link>
      </div>

      <div className="middle-section">
        <Link to="/dashboard" className="nav"><span>☷</span> Dashboard</Link>
        <Link to="/predict" className="nav"><span>✨</span> Predict</Link>
        <Link to="/ipo" className="nav"><span>📊</span> IPO Predictor</Link>
        <Link to="/advisor" className="nav"><span>🤖</span> FinAdvisor</Link>
        <Link to="/historical" className="navactive"><span>📅</span> Historical</Link>
        <Link to="/profile" className="nav"><span>👤</span> Profile</Link>
      </div>

      <div className="right-section">
        <Link to="/" className="nav"><span>⏻</span> Logout</Link>
      </div>
    </nav>
  ); 
}

export default Historicalnav;