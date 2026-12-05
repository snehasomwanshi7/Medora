import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useTranslation } from '../i18n';
import { useAuth } from '../context/AuthContext';
import {
  getNotifications,
  markNotificationRead,
  markAllNotificationsRead,
  getDoctorInboxCount,
} from '../api/doctorApi';

/**
 * Global Header / Navbar Component
 */
export default function Header() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, isAuthenticated, logout } = useAuth();
  const { t, i18n } = useTranslation();

  const [notifications, setNotifications] = useState([]);
  const [showNotifs, setShowNotifs] = useState(false);
  const [showUserDropdown, setShowUserDropdown] = useState(false);
  const [doctorPendingCount, setDoctorPendingCount] = useState(0);

  const userMenuRef = useRef(null);

  const handleLanguageChange = (e) => {
    i18n.changeLanguage(e.target.value);
  };

  // Close dropdown on click outside
  useEffect(() => {
    function handleClickOutside(event) {
      if (userMenuRef.current && !userMenuRef.current.contains(event.target)) {
        setShowUserDropdown(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Route condition checks
  const isDashboardRoute =
    location.pathname.startsWith('/patient/dashboard') ||
    location.pathname.startsWith('/doctor/dashboard');

  const loadNotifsAndCounts = useCallback(async () => {
    if (!isAuthenticated || !user) return;
    try {
      const userType = user.role === 'DOCTOR' ? 'DOCTOR' : user.role === 'ADMIN' ? 'ADMIN' : 'PATIENT';
      const [notifs, docCount] = await Promise.all([
        getNotifications(user.profile_id || user.user_id, userType),
        user.role === 'DOCTOR' ? getDoctorInboxCount(user.profile_id || 1) : Promise.resolve(0),
      ]);
      setNotifications(notifs || []);
      setDoctorPendingCount(docCount || 0);
    } catch (err) {
      console.error('Error fetching alerts:', err);
    }
  }, [isAuthenticated, user]);

  useEffect(() => {
    loadNotifsAndCounts();
    const interval = setInterval(loadNotifsAndCounts, 10000);
    return () => clearInterval(interval);
  }, [loadNotifsAndCounts]);

  const unreadNotifs = notifications.filter((n) => !n.is_read).length;

  const handleLogout = () => {
    setShowUserDropdown(false);
    logout();
    navigate('/login');
  };

  const currentLang = (i18n.language || 'en').slice(0, 2);

  return (
    <header className="app-header" id="app-header">
      <div className="app-header__inner">
        {/* Brand Logo */}
        <Link to="/" className="app-header__logo" aria-label="Medora Home">
          <i className="bi bi-heart-pulse-fill"></i>
          <span>Medora</span>
        </Link>

        {/* Navigation Bar */}
        <nav className="app-header__nav">
          {/* Language Selector Dropdown */}
          <div className="app-header__lang-wrapper">
            <i className="bi bi-translate app-header__lang-icon"></i>
            <select
              value={currentLang}
              onChange={handleLanguageChange}
              className="app-header__lang-select"
              aria-label={t('language')}
              id="header-language-select"
            >
              <option value="en">🇬🇧 English</option>
              <option value="de">🇩🇪 Deutsch</option>
              <option value="es">🇪🇸 Español</option>
            </select>
          </div>

          {/* Conditional Active Navigation Link */}
          {isDashboardRoute && user?.role === 'PATIENT' && (
            <Link
              to="/patient/dashboard"
              className="app-header__nav-link app-header__nav-link--active"
              id="header-nav-patient-dashboard"
            >
              <i className="bi bi-calendar-check"></i>
              <span>{t('my_appointments')}</span>
            </Link>
          )}

          {isDashboardRoute && user?.role === 'DOCTOR' && (
            <Link
              to="/doctor/dashboard"
              className="app-header__nav-link app-header__nav-link--active"
              id="header-nav-doctor-dashboard"
            >
              <i className="bi bi-hospital"></i>
              <span>{t('doctor_portal')}</span>
              {doctorPendingCount > 0 && (
                <span className="app-header__inbox-badge">{doctorPendingCount}</span>
              )}
            </Link>
          )}

          {/* Admin Portal link */}
          {location.pathname.startsWith('/admin') && user?.role === 'ADMIN' && (
            <Link
              to="/admin/dashboard"
              className="app-header__nav-link app-header__nav-link--active"
              id="header-nav-admin-dashboard"
            >
              <i className="bi bi-shield-lock-fill"></i>
              <span>{t('admin_portal')}</span>
            </Link>
          )}

          {/* Notifications Dropdown */}
          {isAuthenticated && (
            <div className="app-header__notif-wrapper">
              <button
                className="app-header__notif-btn"
                onClick={() => setShowNotifs((prev) => !prev)}
                title={t('inbox_alerts')}
                id="header-notif-btn"
              >
                <i className="bi bi-bell-fill"></i>
                {unreadNotifs > 0 && (
                  <span className="app-header__notif-badge">{unreadNotifs}</span>
                )}
              </button>

              {showNotifs && (
                <div className="app-header__notif-dropdown">
                  <div className="app-header__notif-header">
                    <strong>{t('notifications_title')}</strong>
                    <button
                      className="btn btn-sm btn-link p-0 text-decoration-none"
                      onClick={() => {
                        markAllNotificationsRead(user?.profile_id || user?.user_id, user?.role);
                        setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
                      }}
                    >
                      {t('mark_all_read')}
                    </button>
                  </div>
                  <div className="app-header__notif-list">
                    {notifications.length === 0 ? (
                      <p className="p-3 text-muted text-center mb-0 small">{t('no_notifications')}</p>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          className={`app-header__notif-item ${n.is_read ? 'app-header__notif-item--read' : ''}`}
                          onClick={() => {
                            markNotificationRead(n.id);
                            setNotifications((prev) =>
                              prev.map((item) => (item.id === n.id ? { ...item, is_read: true } : item))
                            );
                          }}
                        >
                          <p className="mb-1">{n.message}</p>
                          <span className="app-header__notif-time">
                            {new Date(n.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} •{' '}
                            {new Date(n.created_at).toLocaleDateString()}
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Authenticated User Menu Dropdown */}
          {isAuthenticated ? (
            <div className="app-header__auth-section" ref={userMenuRef}>
              <div
                className={`app-header__user-pill ${showUserDropdown ? 'app-header__user-pill--open' : ''}`}
                onClick={() => setShowUserDropdown((prev) => !prev)}
                role="button"
                tabIndex={0}
                id="header-user-menu-trigger"
                aria-expanded={showUserDropdown}
                title={t('account_menu')}
              >
                <div className="app-header__user-avatar">
                  <span>
                    {user?.display_name
                      ? user.display_name.slice(0, 2).toUpperCase()
                      : user?.role?.slice(0, 2)}
                  </span>
                </div>
                <div className="app-header__user-meta">
                  <span className="app-header__user-name">{user?.display_name || user?.email}</span>
                  <span className={`app-header__role-tag app-header__role-tag--${user?.role?.toLowerCase()}`}>
                    {user?.role}
                  </span>
                </div>
                <i className={`bi ${showUserDropdown ? 'bi-chevron-up' : 'bi-chevron-down'} app-header__user-chevron`}></i>
              </div>

              {/* User Dropdown Menu */}
              {showUserDropdown && (
                <div className="app-header__user-dropdown" id="header-user-dropdown">
                  <div className="app-header__user-dropdown-header">
                    <p className="user-dropdown__name">{user?.display_name || 'User'}</p>
                    <p className="user-dropdown__email">{user?.email}</p>
                  </div>

                  <div className="app-header__user-dropdown-divider"></div>

                  <div className="app-header__user-dropdown-links">
                    {/* 1. Dashboard Link (Role-based) */}
                    {user?.role === 'DOCTOR' && (
                      <Link
                        to="/doctor/dashboard"
                        className="app-header__user-dropdown-item"
                        onClick={() => setShowUserDropdown(false)}
                        id="menu-doctor-dashboard"
                      >
                        <i className="bi bi-hospital"></i>
                        <span>{t('doctor_portal')}</span>
                      </Link>
                    )}

                    {user?.role === 'PATIENT' && (
                      <Link
                        to="/patient/dashboard"
                        className="app-header__user-dropdown-item"
                        onClick={() => setShowUserDropdown(false)}
                        id="menu-patient-dashboard"
                      >
                        <i className="bi bi-calendar-check"></i>
                        <span>{t('my_appointments')}</span>
                      </Link>
                    )}

                    {user?.role === 'ADMIN' && (
                      <Link
                        to="/admin/dashboard"
                        className="app-header__user-dropdown-item"
                        onClick={() => setShowUserDropdown(false)}
                        id="menu-admin-dashboard"
                      >
                        <i className="bi bi-shield-lock-fill"></i>
                        <span>{t('admin_portal')}</span>
                      </Link>
                    )}

                    {/* 2. Edit Profile */}
                    <Link
                      to="/profile/edit"
                      className="app-header__user-dropdown-item"
                      onClick={() => setShowUserDropdown(false)}
                      id="menu-edit-profile"
                    >
                      <i className="bi bi-person-gear"></i>
                      <span>{t('change_personal_details')}</span>
                    </Link>
                  </div>

                  <div className="app-header__user-dropdown-divider"></div>

                  {/* 3. Logout */}
                  <button
                    className="app-header__user-dropdown-item app-header__user-dropdown-item--logout"
                    onClick={handleLogout}
                    id="menu-logout-btn"
                  >
                    <i className="bi bi-box-arrow-right"></i>
                    <span>{t('logout')}</span>
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="app-header__guest-actions">
              <Link to="/login" className="app-header__register-btn" id="header-signin-register-link">
                <i className="bi bi-box-arrow-in-right" style={{ marginRight: '6px' }}></i>
                <span>Sign-in / Register</span>
              </Link>
            </div>
          )}
        </nav>
      </div>
    </header>
  );
}
