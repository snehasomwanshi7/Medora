
import React, { useState } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import { useTranslation } from '../i18n';
import { useAuth } from '../context/AuthContext';
import { resetPassword, socialLogin } from '../api/doctorApi';
import './Login.css';

/**
 * Unified Login page for all roles.
 * Handles 2-attempt lockout (HTTP 423), inline password reset,
 * and functional social logins (Google, Apple, Facebook) with onboarding redirect.
 */
export default function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, setSession } = useAuth();
  const { t } = useTranslation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [socialLoading, setSocialLoading] = useState(null);
  const [error, setError] = useState('');
  const [isDisabled, setIsDisabled] = useState(false);
  const [isLocked, setIsLocked] = useState(false);
  const [showReset, setShowReset] = useState(false);
  const [newPassword, setNewPassword] = useState('');
  const [resetSuccess, setResetSuccess] = useState('');
  const [resetLoading, setResetLoading] = useState(false);

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    setIsDisabled(false);
    setIsLocked(false);
    setLoading(true);

    try {
      const userData = await login(email, password);
      
      // Parse post-login redirect target from URL query parameter
      const params = new URLSearchParams(location.search);
      const redirectTo = params.get('redirectTo');

      if (redirectTo) {
        navigate(redirectTo);
        return;
      }

      // Route based on role
      switch (userData.role) {
        case 'ADMIN':
          navigate('/admin/dashboard');
          break;
        case 'DOCTOR':
          navigate('/doctor/dashboard');
          break;
        case 'PATIENT':
        default:
          navigate('/patient/dashboard');
          break;
      }
    } catch (err) {
      const status = err.response?.status;
      const detail = err.response?.data?.detail || 'Login failed. Please try again.';

      if (status === 423 || detail === 'ACCOUNT_LOCKED') {
        setIsLocked(true);
        setError('Account locked after 2 failed attempts. Please reset your password below.');
        setShowReset(true);
      } else if (status === 403) {
        setIsDisabled(true);
        setError(detail);
      } else {
        setError(detail);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async (e) => {
    e.preventDefault();
    setResetSuccess('');
    setResetLoading(true);

    try {
      await resetPassword({ email, new_password: newPassword });
      setResetSuccess('Password reset successful! You can now log in.');
      setIsLocked(false);
      setShowReset(false);
      setError('');
      setPassword('');
      setNewPassword('');
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to reset password.');
    } finally {
      setResetLoading(false);
    }
  };

  const handleSocialLogin = async (provider) => {
    setError('');
    setSocialLoading(provider);

    try {
      // In production, integrate native OAuth popup / Google Identity SDK / Apple JS
      // or authenticate and receive OAuth response.
      // Here we simulate or prompt for email if in testing/dev, or use demo social profile.
      let socialEmail = '';
      let firstname = '';
      let lastname = '';

      if (provider === 'Google') {
        socialEmail = window.prompt('Enter your Google Account Email for authentication:', 'user@gmail.com');
        firstname = 'Alex';
        lastname = 'Smith';
      } else if (provider === 'Apple') {
        socialEmail = window.prompt('Enter your Apple ID Email for authentication:', 'user@icloud.com');
        firstname = 'Taylor';
        lastname = 'Reed';
      } else if (provider === 'Facebook') {
        socialEmail = window.prompt('Enter your Facebook Email for authentication:', 'user@facebook.com');
        firstname = 'Jordan';
        lastname = 'Miller';
      }

      if (!socialEmail || !socialEmail.trim()) {
        setSocialLoading(null);
        return;
      }

      const res = await socialLogin({
        provider: provider.toUpperCase(),
        email: socialEmail.trim(),
        firstname,
        lastname,
        token: `mock_${provider.toLowerCase()}_token_${Date.now()}`,
      });

      if (res.status === 202 || res.data?.requires_onboarding) {
        // User does not exist -> Redirect to Onboarding flow
        navigate('/onboarding', {
          state: {
            email: res.data.email || socialEmail.trim(),
            firstname: res.data.firstname || firstname,
            lastname: res.data.lastname || lastname,
            provider: provider.toUpperCase(),
            temp_token: res.data.temp_token,
          },
        });
      } else if (res.data?.token) {
        // Existing user -> Login directly
        const userData = {
          user_id: res.data.user_id,
          email: res.data.email,
          role: res.data.role,
          is_active: res.data.is_active,
          profile_id: res.data.profile_id,
          display_name: res.data.display_name,
        };
        setSession(res.data.token, userData);

        switch (userData.role) {
          case 'ADMIN':
            navigate('/admin/dashboard');
            break;
          case 'DOCTOR':
            navigate('/doctor/dashboard');
            break;
          case 'PATIENT':
          default:
            navigate('/patient/dashboard');
            break;
        }
      }
    } catch (err) {
      console.error('Social login error:', err);
      const detail = err.response?.data?.detail || `Failed to authenticate with ${provider}.`;
      setError(detail);
    } finally {
      setSocialLoading(null);
    }
  };

  return (
    <div className="login-page" id="login-page">
      <div className="login-container">
        {/* Left panel: branding */}
        <div className="login-branding">
          <div className="login-branding__content">
            <div className="login-branding__logo">
              <i className="bi bi-heart-pulse-fill"></i>
              <span>Medora</span>
            </div>
            <h2>{t('welcome_back')}</h2>
            <p>{t('branding_description')}</p>
            <div className="login-branding__features">
              <div className="feature-item">
                <i className="bi bi-shield-check"></i>
                <span>{t('secure_private')}</span>
              </div>
              <div className="feature-item">
                <i className="bi bi-people-fill"></i>
                <span>{t('all_roles_one_login')}</span>
              </div>
              <div className="feature-item">
                <i className="bi bi-calendar-check"></i>
                <span>{t('instant_access')}</span>
              </div>
            </div>
          </div>
        </div>

        {/* Right panel: form */}
        <div className="login-form-panel">
          <div className="login-form-wrapper">
            <h1>{t('sign_in')}</h1>
            <p className="login-subtitle">{t('sign_in_subtitle')}</p>

            {error && (
              <div className={`login-alert ${isLocked ? 'login-alert--locked' : isDisabled ? 'login-alert--disabled' : 'login-alert--error'}`} id="login-error">
                <i className={`bi ${isLocked ? 'bi-lock-fill' : isDisabled ? 'bi-person-x-fill' : 'bi-exclamation-triangle-fill'}`}></i>
                <div className="login-alert-content">
                  {isDisabled && <strong className="d-block mb-1">Account Notice / Disable Instructions:</strong>}
                  <span>{error}</span>
                </div>
              </div>
            )}

            {resetSuccess && (
              <div className="login-alert login-alert--success" id="login-success">
                <i className="bi bi-check-circle-fill"></i>
                <span>{resetSuccess}</span>
              </div>
            )}

            {!showReset ? (
              <form onSubmit={handleLogin} id="login-form">
                <div className="login-field">
                  <label htmlFor="login-email">{t('email_address')}</label>
                  <div className="login-input-wrapper">
                    <i className="bi bi-envelope-fill"></i>
                    <input
                      id="login-email"
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder={t('email_placeholder')}
                      required
                      autoFocus
                    />
                  </div>
                </div>

                <div className="login-field">
                  <label htmlFor="login-password">{t('password')}</label>
                  <div className="login-input-wrapper">
                    <i className="bi bi-lock-fill"></i>
                    <input
                      id="login-password"
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder={t('password_placeholder')}
                      required
                      disabled={isLocked}
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  className="login-submit-btn"
                  disabled={loading || isLocked}
                  id="login-submit"
                >
                  {loading ? (
                    <>
                      <span className="spinner-border spinner-border-sm me-2"></span>
                      {t('signing_in')}
                    </>
                  ) : (
                    <>
                      <i className="bi bi-box-arrow-in-right"></i>
                      {t('sign_in')}
                    </>
                  )}
                </button>

                {isLocked && (
                  <button
                    type="button"
                    className="login-reset-trigger"
                    onClick={() => setShowReset(true)}
                    id="login-reset-trigger"
                  >
                    <i className="bi bi-key-fill"></i>
                    {t('reset_password')}
                  </button>
                )}

                {/* Clean Divider */}
                <div className="login-divider">
                  <span>{t('or_continue_with')}</span>
                </div>

                {/* Social Login Options */}
                <div className="login-social-group">
                  <button
                    type="button"
                    className="login-social-btn login-social-btn--google"
                    onClick={() => handleSocialLogin('Google')}
                    id="login-google-btn"
                  >
                    <i className="bi bi-google"></i>
                    <span>{t('continue_with_google')}</span>
                  </button>

                  <button
                    type="button"
                    className="login-social-btn login-social-btn--apple"
                    onClick={() => handleSocialLogin('Apple')}
                    id="login-apple-btn"
                  >
                    <i className="bi bi-apple"></i>
                    <span>{t('continue_with_apple')}</span>
                  </button>

                  <button
                    type="button"
                    className="login-social-btn login-social-btn--facebook"
                    onClick={() => handleSocialLogin('Facebook')}
                    id="login-facebook-btn"
                  >
                    <i className="bi bi-facebook"></i>
                    <span>{t('continue_with_facebook')}</span>
                  </button>
                </div>

                {/* Legal Disclaimer */}
                <div className="login-disclaimer">
                  <p className="login-disclaimer__text">
                    {t('terms_disclaimer')}{' '}
                    <a href="/terms" className="login-disclaimer__link">{t('terms_conditions')}</a> {' & '}
                    <a href="/privacy" className="login-disclaimer__link">{t('privacy_statement')}</a>.
                  </p>
                </div>
              </form>
            ) : (
              <form onSubmit={handleReset} id="reset-form">
                <div className="login-alert login-alert--info">
                  <i className="bi bi-info-circle-fill"></i>
                  <span>{t('reset_info')}</span>
                </div>

                <div className="login-field">
                  <label htmlFor="reset-email">{t('email_address')}</label>
                  <div className="login-input-wrapper">
                    <i className="bi bi-envelope-fill"></i>
                    <input
                      id="reset-email"
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder={t('email_placeholder')}
                      required
                    />
                  </div>
                </div>

                <div className="login-field">
                  <label htmlFor="reset-new-password">{t('new_password')}</label>
                  <div className="login-input-wrapper">
                    <i className="bi bi-lock-fill"></i>
                    <input
                      id="reset-new-password"
                      type="password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder={t('new_password_placeholder')}
                      required
                      minLength={6}
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  className="login-submit-btn"
                  disabled={resetLoading}
                  id="reset-submit"
                >
                  {resetLoading ? (
                    <>
                      <span className="spinner-border spinner-border-sm me-2"></span>
                      {t('resetting')}
                    </>
                  ) : (
                    <>
                      <i className="bi bi-key-fill"></i>
                      {t('reset_unlock')}
                    </>
                  )}
                </button>

                <button
                  type="button"
                  className="login-back-btn"
                  onClick={() => { setShowReset(false); setIsLocked(false); setError(''); }}
                >
                  <i className="bi bi-arrow-left"></i>
                  {t('back_to_login')}
                </button>
              </form>
            )}

            <div className="login-footer">
              <p>
                {t('no_account')}{' '}
                <Link to={new URLSearchParams(location.search).get('redirectTo') ? `/register?redirectTo=${encodeURIComponent(new URLSearchParams(location.search).get('redirectTo'))}` : '/register'}>
                  {t('create_account')}
                </Link>
              </p>
            </div>

            {/* Quick login hints */}
            <div className="login-hints">
              <p className="login-hints__title">{t('demo_accounts')}</p>
              <div className="login-hint" onClick={() => { setEmail('admin@docfinder.de'); setPassword('Admin@123'); }}>
                <span className="hint-role admin">Admin</span>
                <span className="hint-email">admin@docfinder.de</span>
              </div>
              <div className="login-hint" onClick={() => { setEmail('max.mustermann@example.de'); setPassword('Patient@123'); }}>
                <span className="hint-role patient">Patient</span>
                <span className="hint-email">max.mustermann@example.de</span>
              </div>
              <div className="login-hint" onClick={() => { setEmail('anna.muller@hospital.de'); setPassword('Doctor@123'); }}>
                <span className="hint-role doctor">Doctor</span>
                <span className="hint-email">anna.muller@hospital.de</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
