import React from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

/**
 * Unauthorized page — shown when a user tries to access a route
 * they don't have permission for.
 */
export default function Unauthorized() {
  const { user } = useAuth();

  const getHomeRoute = () => {
    if (!user) return '/';
    switch (user.role) {
      case 'ADMIN': return '/admin/dashboard';
      case 'DOCTOR': return '/doctor/dashboard';
      case 'PATIENT': return '/patient/dashboard';
      default: return '/';
    }
  };

  return (
    <div className="unauthorized-page" id="unauthorized-page">
      <div className="unauthorized-card">
        <div className="unauthorized-icon">
          <i className="bi bi-shield-lock-fill"></i>
        </div>
        <h1>Access Denied</h1>
        <p>You don't have permission to access this page.</p>
        {user && (
          <p className="unauthorized-role">
            Your role: <span className="role-badge">{user.role}</span>
          </p>
        )}
        <div className="unauthorized-actions">
          <Link to={getHomeRoute()} className="btn-go-home">
            <i className="bi bi-house-door-fill"></i>
            Go to Dashboard
          </Link>
          <Link to="/" className="btn-go-search">
            <i className="bi bi-search"></i>
            Find Doctors
          </Link>
        </div>
      </div>

      <style>{`
        .unauthorized-page {
          display: flex;
          align-items: center;
          justify-content: center;
          min-height: 70vh;
          padding: 40px 20px;
        }
        .unauthorized-card {
          text-align: center;
          max-width: 480px;
          padding: 48px 40px;
          background: var(--df-surface);
          border-radius: var(--df-radius-lg);
          box-shadow: var(--df-shadow-lg);
          border: 1px solid var(--df-border);
        }
        .unauthorized-icon {
          font-size: 3.5rem;
          color: #ef4444;
          margin-bottom: 16px;
          animation: shake 0.5s ease-in-out;
        }
        @keyframes shake {
          0%, 100% { transform: translateX(0); }
          25% { transform: translateX(-8px); }
          75% { transform: translateX(8px); }
        }
        .unauthorized-card h1 {
          font-size: 1.6rem;
          font-weight: 800;
          color: var(--df-text);
          margin-bottom: 8px;
        }
        .unauthorized-card p {
          color: var(--df-text-muted);
          font-size: 0.95rem;
          margin-bottom: 20px;
        }
        .role-badge {
          display: inline-block;
          padding: 3px 12px;
          background: var(--df-primary-light);
          color: var(--df-primary);
          border-radius: var(--df-radius-full);
          font-weight: 700;
          font-size: 0.82rem;
        }
        .unauthorized-actions {
          display: flex;
          gap: 12px;
          justify-content: center;
          flex-wrap: wrap;
        }
        .btn-go-home, .btn-go-search {
          display: inline-flex;
          align-items: center;
          gap: 8px;
          padding: 10px 22px;
          border-radius: var(--df-radius-sm);
          text-decoration: none;
          font-weight: 600;
          font-size: 0.9rem;
          transition: all var(--df-transition);
        }
        .btn-go-home {
          background: var(--df-primary);
          color: #fff;
        }
        .btn-go-home:hover {
          background: var(--df-primary-hover);
          color: #fff;
          transform: translateY(-1px);
        }
        .btn-go-search {
          background: var(--df-surface-hover);
          color: var(--df-text);
          border: 1px solid var(--df-border);
        }
        .btn-go-search:hover {
          background: var(--df-primary-light);
          color: var(--df-primary);
        }
      `}</style>
    </div>
  );
}
