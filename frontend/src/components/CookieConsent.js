import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import './CookieConsent.css';

const CONSENT_KEY = 'medora_cookie_consent';
const LEGACY_CONSENT_KEY = 'docfinder_cookie_consent';

/**
 * GDPR-Compliant Cookie Consent Banner & Preferences Modal.
 * Displays a fixed bottom banner for new visitors.
 * Stores consent state in localStorage; does not re-render once consent is given.
 */
export default function CookieConsent() {
  const [visible, setVisible] = useState(false);
  const [showPreferences, setShowPreferences] = useState(false);
  const [preferences, setPreferences] = useState({
    functional: true,  // Always ON — locked
    statistics: false,
    marketing: false,
  });

  useEffect(() => {
    const stored = localStorage.getItem(CONSENT_KEY) || localStorage.getItem(LEGACY_CONSENT_KEY);
    if (!stored) {
      // Small delay so the banner slides in after page load
      const timer = setTimeout(() => setVisible(true), 600);
      return () => clearTimeout(timer);
    }
  }, []);

  const saveConsent = useCallback((consentState) => {
    const record = {
      ...consentState,
      timestamp: new Date().toISOString(),
    };
    localStorage.setItem(CONSENT_KEY, JSON.stringify(record));
    setVisible(false);
    setShowPreferences(false);
  }, []);

  const handleAcceptAll = () => {
    saveConsent({ functional: true, statistics: true, marketing: true });
  };

  const handleRefuseAll = () => {
    saveConsent({ functional: true, statistics: false, marketing: false });
  };

  const handleSavePreferences = () => {
    saveConsent(preferences);
  };

  const togglePref = (key) => {
    if (key === 'functional') return; // Cannot toggle functional
    setPreferences((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  if (!visible) return null;

  return (
    <>
      {/* Overlay for preferences modal */}
      {showPreferences && (
        <div
          className="cc-overlay"
          onClick={() => setShowPreferences(false)}
          id="cookie-preferences-overlay"
        />
      )}

      {/* Main Cookie Consent Banner */}
      <div
        className={`cc-banner ${showPreferences ? 'cc-banner--with-modal' : ''}`}
        id="cookie-consent-banner"
        role="dialog"
        aria-label="Cookie Consent"
      >
        <div className="cc-banner__inner">
          <div className="cc-banner__icon-area">
            <div className="cc-banner__icon">
              <i className="bi bi-shield-lock-fill"></i>
            </div>
          </div>

          <div className="cc-banner__content">
            <h3 className="cc-banner__title">Cookies</h3>
            <p className="cc-banner__text">
              We use cookies to enhance your experience. Do you agree to let us process some
              data like your browsing? You can decline, but some features may be affected.
            </p>
          </div>

          <div className="cc-banner__actions">
            <button
              className="cc-btn cc-btn--accept"
              onClick={handleAcceptAll}
              id="cookie-accept-btn"
            >
              <i className="bi bi-check-lg"></i>
              Accept
            </button>
            <button
              className="cc-btn cc-btn--refuse"
              onClick={handleRefuseAll}
              id="cookie-refuse-btn"
            >
              <i className="bi bi-x-lg"></i>
              Refuse
            </button>
            <button
              className="cc-btn cc-btn--preferences"
              onClick={() => setShowPreferences(true)}
              id="cookie-preferences-btn"
            >
              <i className="bi bi-sliders"></i>
              Preferences
            </button>
          </div>
        </div>
      </div>

      {/* Preferences Modal */}
      {showPreferences && (
        <div className="cc-modal" id="cookie-preferences-modal" role="dialog" aria-label="Cookie Preferences">
          <div className="cc-modal__header">
            <div className="cc-modal__header-icon">
              <i className="bi bi-gear-fill"></i>
            </div>
            <h3 className="cc-modal__title">Cookie Preferences</h3>
            <button
              className="cc-modal__close"
              onClick={() => setShowPreferences(false)}
              aria-label="Close preferences"
              id="cookie-modal-close-btn"
            >
              <i className="bi bi-x-lg"></i>
            </button>
          </div>

          <div className="cc-modal__body">
            {/* Functional — Always Active */}
            <div className="cc-pref-card cc-pref-card--locked">
              <div className="cc-pref-card__header">
                <div className="cc-pref-card__label">
                  <i className="bi bi-wrench-adjustable-circle-fill cc-pref-icon cc-pref-icon--functional"></i>
                  <span className="cc-pref-card__name">Functional</span>
                </div>
                <div className="cc-toggle cc-toggle--locked" title="Always activated">
                  <input type="checkbox" checked disabled id="cookie-toggle-functional" />
                  <span className="cc-toggle__slider"></span>
                  <span className="cc-toggle__label">Always Active</span>
                </div>
              </div>
              <p className="cc-pref-card__desc">
                Technical access or storage is strictly necessary for the purpose of legitimate
                interest to allow the use of a specific service explicitly requested by the
                subscriber or user, or for the sole purpose of transmitting a communication
                over an electronic communications network.
              </p>
            </div>

            {/* Statistics */}
            <div className={`cc-pref-card ${preferences.statistics ? 'cc-pref-card--active' : ''}`}>
              <div className="cc-pref-card__header">
                <div className="cc-pref-card__label">
                  <i className="bi bi-bar-chart-line-fill cc-pref-icon cc-pref-icon--statistics"></i>
                  <span className="cc-pref-card__name">Statistics</span>
                </div>
                <div className="cc-toggle" onClick={() => togglePref('statistics')}>
                  <input
                    type="checkbox"
                    checked={preferences.statistics}
                    onChange={() => togglePref('statistics')}
                    id="cookie-toggle-statistics"
                  />
                  <span className="cc-toggle__slider"></span>
                </div>
              </div>
              <p className="cc-pref-card__desc">
                Storage or technical access that is used exclusively for statistical purposes.
              </p>
            </div>

            {/* Marketing */}
            <div className={`cc-pref-card ${preferences.marketing ? 'cc-pref-card--active' : ''}`}>
              <div className="cc-pref-card__header">
                <div className="cc-pref-card__label">
                  <i className="bi bi-megaphone-fill cc-pref-icon cc-pref-icon--marketing"></i>
                  <span className="cc-pref-card__name">Marketing</span>
                </div>
                <div className="cc-toggle" onClick={() => togglePref('marketing')}>
                  <input
                    type="checkbox"
                    checked={preferences.marketing}
                    onChange={() => togglePref('marketing')}
                    id="cookie-toggle-marketing"
                  />
                  <span className="cc-toggle__slider"></span>
                </div>
              </div>
              <p className="cc-pref-card__desc">
                Technical access or storage is necessary to create user profiles in order to
                send advertisements, or to track the user on a website or on several websites
                with similar marketing purposes.
              </p>
            </div>
          </div>

          <div className="cc-modal__footer">
            <div className="cc-modal__footer-links">
              <Link to="/cookies-policy" className="cc-modal__link" id="cookie-link-policy">
                <i className="bi bi-file-earmark-text"></i> Cookies Policy
              </Link>
              <Link to="/privacy-policy" className="cc-modal__link" id="cookie-link-privacy">
                <i className="bi bi-shield-check"></i> Privacy Policy
              </Link>
            </div>
            <button
              className="cc-btn cc-btn--save"
              onClick={handleSavePreferences}
              id="cookie-save-preferences-btn"
            >
              <i className="bi bi-check2-circle"></i>
              Save Preferences
            </button>
          </div>
        </div>
      )}
    </>
  );
}
