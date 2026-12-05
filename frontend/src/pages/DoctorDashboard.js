import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import {
  getDoctorAppointments,
  updateAppointmentStatus,
  getDoctorInboxCount,
  getScheduleConfig,
  updateScheduleConfig,
  getDoctorHolidays,
  addDoctorHoliday,
  removeDoctorHoliday,
  getDoctorProfile,
  updateDoctorProfile,
  getDoctorReviews,
  getNotifications,
  markNotificationRead,
  markAllNotificationsRead,
} from '../api/doctorApi';
import './DoctorDashboard.css';

const DAYS_OF_WEEK = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

export default function DoctorDashboard() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState('CALENDAR'); // CALENDAR, INBOX, APPROVED, REJECTED, HOLD, DAILY, HISTORY, RATINGS, SCHEDULE, PROFILE
  const [doctorId, setDoctorId] = useState(() => user?.profile_id || 1);
  const [calendarWeekStart, setCalendarWeekStart] = useState(() => {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    return today;
  });

  useEffect(() => {
    if (user?.profile_id && user.profile_id !== doctorId) {
      setDoctorId(user.profile_id);
    }
  }, [user, doctorId]);

  // Appointments state
  const [appointments, setAppointments] = useState([]);
  const [inboxCount, setInboxCount] = useState(0);
  const [selectedAppt, setSelectedAppt] = useState(null);
  const [doctorComment, setDoctorComment] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [actionMessage, setActionMessage] = useState({ text: '', type: '' });

  // Rejection Modal state
  const [rejectionModalAppt, setRejectionModalAppt] = useState(null);
  const [rejectionReason, setRejectionReason] = useState('');
  const [isRejecting, setIsRejecting] = useState(false);

  // Schedule Config state
  const [scheduleConfig, setScheduleConfig] = useState(null);
  const [holidays, setHolidays] = useState([]);
  const [newHolidayDate, setNewHolidayDate] = useState('');
  const [newHolidayReason, setNewHolidayReason] = useState('');
  const [isSavingSchedule, setIsSavingSchedule] = useState(false);

  // Profile state
  const [doctorProfile, setDoctorProfile] = useState(null);
  const [isSavingProfile, setIsSavingProfile] = useState(false);

  // Reviews state
  const [reviews, setReviews] = useState([]);

  // Notifications state
  const [notifications, setNotifications] = useState([]);
  const [showNotifications, setShowNotifications] = useState(false);

  // Load Inbox Count & Notifications
  const loadBadgeAndNotifs = useCallback(async () => {
    try {
      const [cnt, notifs] = await Promise.all([
        getDoctorInboxCount(doctorId),
        getNotifications(doctorId, 'DOCTOR'),
      ]);
      setInboxCount(cnt);
      setNotifications(notifs || []);
    } catch (err) {
      console.error('Error loading badge / notifications:', err);
    }
  }, [doctorId]);

  // Load Appointments based on active tab
  const loadAppointments = useCallback(async () => {
    setIsLoading(true);
    setActionMessage({ text: '', type: '' });
    try {
      let data = [];
      if (activeTab === 'CALENDAR') {
        data = await getDoctorAppointments('CALENDAR', null, doctorId);
      } else if (activeTab === 'INBOX') {
        data = await getDoctorAppointments('PENDING', null, doctorId);
      } else if (activeTab === 'APPROVED') {
        data = await getDoctorAppointments('CALENDAR', null, doctorId);
      } else if (activeTab === 'REJECTED') {
        data = await getDoctorAppointments('REJECTED', null, doctorId);
      } else if (activeTab === 'HOLD') {
        data = await getDoctorAppointments('HOLD', null, doctorId);
      } else if (activeTab === 'DAILY') {
        data = await getDoctorAppointments(null, 'today', doctorId);
      } else if (activeTab === 'HISTORY') {
        data = await getDoctorAppointments('ALL', null, doctorId);
      }
      setAppointments(data);
      if (data.length > 0) {
        setSelectedAppt(data[0]);
        setDoctorComment(data[0].doctor_comment || '');
      } else {
        setSelectedAppt(null);
        setDoctorComment('');
      }
    } catch (err) {
      console.error('Failed to load appointments:', err);
    } finally {
      setIsLoading(false);
    }
  }, [activeTab, doctorId]);

  // Load Schedule Config & Holidays
  const loadScheduleData = useCallback(async () => {
    try {
      const [cfg, hols] = await Promise.all([
        getScheduleConfig(doctorId),
        getDoctorHolidays(doctorId),
      ]);
      setScheduleConfig(cfg);
      setHolidays(hols);
    } catch (err) {
      console.error('Failed to load schedule config:', err);
    }
  }, [doctorId]);

  // Load Profile & Reviews
  const loadProfileAndReviews = useCallback(async () => {
    try {
      const [prof, revs] = await Promise.all([
        getDoctorProfile(doctorId),
        getDoctorReviews(doctorId),
      ]);
      setDoctorProfile(prof);
      setReviews(revs);
    } catch (err) {
      console.error('Failed to load profile / reviews:', err);
    }
  }, [doctorId]);

  useEffect(() => {
    loadBadgeAndNotifs();
  }, [loadBadgeAndNotifs]);

  useEffect(() => {
    if (['CALENDAR', 'INBOX', 'APPROVED', 'REJECTED', 'HOLD', 'DAILY', 'HISTORY'].includes(activeTab)) {
      loadAppointments();
    } else if (activeTab === 'SCHEDULE') {
      loadScheduleData();
    } else if (activeTab === 'PROFILE' || activeTab === 'RATINGS') {
      loadProfileAndReviews();
    }
  }, [activeTab, loadAppointments, loadScheduleData, loadProfileAndReviews]);

  // Handle Approve / Hold
  const handleStatusChange = async (newStatus) => {
    if (!selectedAppt) return;
    setIsLoading(true);
    try {
      const updated = await updateAppointmentStatus(selectedAppt.id, {
        status: newStatus,
        doctor_comment: doctorComment.trim() || null,
      });

      setActionMessage({
        text: `Appointment for ${selectedAppt.patient_name} has been ${newStatus.toLowerCase()}.`,
        type: 'success',
      });

      // Update in state
      setAppointments((prev) => prev.filter((a) => a.id !== selectedAppt.id));
      setSelectedAppt(null);
      loadBadgeAndNotifs();
    } catch (err) {
      console.error('Failed to update status:', err);
      setActionMessage({ text: 'Failed to update appointment status.', type: 'danger' });
    } finally {
      setIsLoading(false);
    }
  };

  // Open Rejection Modal
  const openRejectionModal = (appt) => {
    setRejectionModalAppt(appt);
    setRejectionReason('Schedule conflict / Emergency surgery');
  };

  // Submit Rejection
  const handleConfirmRejection = async () => {
    if (!rejectionReason.trim()) return;
    setIsRejecting(true);
    try {
      await updateAppointmentStatus(rejectionModalAppt.id, {
        status: 'REJECTED',
        rejection_reason: rejectionReason.trim(),
        doctor_comment: doctorComment.trim() || null,
      });

      setActionMessage({
        text: `Appointment for ${rejectionModalAppt.patient_name} has been declined.`,
        type: 'warning',
      });

      setRejectionModalAppt(null);
      setAppointments((prev) => prev.filter((a) => a.id !== rejectionModalAppt.id));
      setSelectedAppt(null);
      loadBadgeAndNotifs();
    } catch (err) {
      console.error('Failed to reject appointment:', err);
    } finally {
      setIsRejecting(false);
    }
  };

  // Save Schedule Config
  const handleSaveScheduleConfig = async (e) => {
    e.preventDefault();
    setIsSavingSchedule(true);
    try {
      const res = await updateScheduleConfig(scheduleConfig, doctorId);
      setScheduleConfig(res);
      setActionMessage({ text: 'Schedule configuration updated successfully!', type: 'success' });
    } catch (err) {
      console.error('Failed to save schedule:', err);
      setActionMessage({ text: 'Error saving schedule configuration.', type: 'danger' });
    } finally {
      setIsSavingSchedule(false);
    }
  };

  // Add Holiday
  const handleAddHoliday = async (e) => {
    e.preventDefault();
    if (!newHolidayDate) return;
    try {
      const res = await addDoctorHoliday(
        { holiday_date: newHolidayDate, reason: newHolidayReason || 'Clinic Closed' },
        doctorId
      );
      setHolidays((prev) => [...prev, res]);
      setNewHolidayDate('');
      setNewHolidayReason('');
    } catch (err) {
      console.error('Failed to add holiday:', err);
      alert('Could not add holiday. Check if date already exists.');
    }
  };

  // Remove Holiday
  const handleRemoveHoliday = async (holidayId) => {
    try {
      await removeDoctorHoliday(holidayId, doctorId);
      setHolidays((prev) => prev.filter((h) => h.id !== holidayId));
    } catch (err) {
      console.error('Failed to delete holiday:', err);
    }
  };

  // Save Profile Details
  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setIsSavingProfile(true);
    try {
      const res = await updateDoctorProfile(
        {
          qualifications: doctorProfile.qualifications,
          experience_details: doctorProfile.experience_details,
          clinic_or_hospital_details: doctorProfile.clinic_or_hospital_details,
          fees_euro: doctorProfile.fees_euro,
          phone: doctorProfile.phone,
          hospital_address: doctorProfile.hospital_address,
        },
        doctorId
      );
      setDoctorProfile(res);
      setActionMessage({ text: 'Doctor profile details saved successfully!', type: 'success' });
    } catch (err) {
      console.error('Failed to update profile:', err);
      setActionMessage({ text: 'Error updating doctor profile.', type: 'danger' });
    } finally {
      setIsSavingProfile(false);
    }
  };

  const unreadNotifCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="doc-dashboard">
      {/* Dashboard Top Header */}
      <header className="doc-dashboard__header">
        <div className="doc-dashboard__header-left">
          <span className="doc-dashboard__role-badge">Doctor Workspace</span>
          <h1 className="doc-dashboard__title">Dr. Anna Müller — Charité Berlin</h1>
        </div>

        <div className="doc-dashboard__header-right">
          {/* Notifications Bell */}
          <div className="doc-dashboard__notif-wrapper">
            <button
              className="doc-dashboard__notif-btn"
              onClick={() => setShowNotifications((prev) => !prev)}
              aria-label="Doctor Notifications"
            >
              <i className="bi bi-bell-fill"></i>
              {unreadNotifCount > 0 && (
                <span className="doc-dashboard__notif-badge">{unreadNotifCount}</span>
              )}
            </button>

            {showNotifications && (
              <div className="doc-dashboard__notif-dropdown">
                <div className="doc-dashboard__notif-header">
                  <strong>Activity & Alerts</strong>
                  <button
                    className="btn btn-sm btn-link p-0 text-decoration-none"
                    onClick={() => {
                      markAllNotificationsRead(doctorId, 'DOCTOR');
                      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
                    }}
                  >
                    Mark all read
                  </button>
                </div>
                <div className="doc-dashboard__notif-list">
                  {notifications.length === 0 ? (
                    <p className="p-3 text-muted text-center mb-0 small">No notifications.</p>
                  ) : (
                    notifications.map((n) => (
                      <div
                        key={n.id}
                        className={`doc-dashboard__notif-item ${n.is_read ? 'doc-dashboard__notif-item--read' : ''}`}
                        onClick={() => {
                          markNotificationRead(n.id);
                          setNotifications((prev) =>
                            prev.map((item) => (item.id === n.id ? { ...item, is_read: true } : item))
                          );
                        }}
                      >
                        <p className="mb-1">{n.message}</p>
                        <span className="doc-dashboard__notif-time">
                          {new Date(n.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Main Layout: Sidebar + Content */}
      <div className="doc-dashboard__body">
        {/* Left Sidebar Navigation */}
        <aside className="doc-dashboard__sidebar">
          <div className="doc-dashboard__nav-group">
            <span className="doc-dashboard__nav-label">Appointments</span>
            <button
              className={`doc-dashboard__nav-item ${activeTab === 'CALENDAR' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('CALENDAR')}
              id="doc-tab-calendar"
            >
              <i className="bi bi-calendar3-week text-success"></i>
              <span>Calendar View</span>
            </button>

            <button
              className={`doc-dashboard__nav-item ${activeTab === 'INBOX' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('INBOX')}
            >
              <i className="bi bi-inbox-fill text-primary"></i>
              <span>Inbox (Requests)</span>
              {inboxCount > 0 && <span className="doc-dashboard__badge-count">{inboxCount}</span>}
            </button>

            <button
              className={`doc-dashboard__nav-item ${activeTab === 'DAILY' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('DAILY')}
            >
              <i className="bi bi-calendar-check-fill text-success"></i>
              <span>Today's Schedule</span>
            </button>

            <button
              className={`doc-dashboard__nav-item ${activeTab === 'APPROVED' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('APPROVED')}
            >
              <i className="bi bi-check-circle-fill text-success"></i>
              <span>Confirmed & Approved</span>
            </button>

            <button
              className={`doc-dashboard__nav-item ${activeTab === 'HOLD' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('HOLD')}
            >
              <i className="bi bi-pause-circle-fill text-warning"></i>
              <span>On-Hold</span>
            </button>

            <button
              className={`doc-dashboard__nav-item ${activeTab === 'REJECTED' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('REJECTED')}
            >
              <i className="bi bi-x-circle-fill text-danger"></i>
              <span>Rejected</span>
            </button>

            <button
              className={`doc-dashboard__nav-item ${activeTab === 'HISTORY' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('HISTORY')}
            >
              <i className="bi bi-clock-history"></i>
              <span>All History</span>
            </button>
          </div>

          <div className="doc-dashboard__nav-group">
            <span className="doc-dashboard__nav-label">Management</span>
            <button
              className={`doc-dashboard__nav-item ${activeTab === 'SCHEDULE' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('SCHEDULE')}
            >
              <i className="bi bi-sliders text-info"></i>
              <span>Schedule Config</span>
            </button>

            <button
              className={`doc-dashboard__nav-item ${activeTab === 'PROFILE' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('PROFILE')}
            >
              <i className="bi bi-person-bounding-box text-secondary"></i>
              <span>Doctor Profile</span>
            </button>

            <button
              className={`doc-dashboard__nav-item ${activeTab === 'RATINGS' ? 'doc-dashboard__nav-item--active' : ''}`}
              onClick={() => setActiveTab('RATINGS')}
            >
              <i className="bi bi-star-fill text-warning"></i>
              <span>Reviews & Ratings</span>
            </button>
          </div>
        </aside>

        {/* Content Area */}
        <main className="doc-dashboard__content">
          {actionMessage.text && (
            <div className={`alert alert-${actionMessage.type} alert-dismissible fade show`} role="alert">
              {actionMessage.text}
              <button
                type="button"
                className="btn-close"
                onClick={() => setActionMessage({ text: '', type: '' })}
              ></button>
            </div>
          )}

          {/* VIEW: INTERACTIVE CALENDAR VIEW */}
          {activeTab === 'CALENDAR' && (() => {
            const todayStr = new Date().toISOString().split('T')[0];
            const weekDays = Array.from({ length: 7 }, (_, i) => {
              const d = new Date(calendarWeekStart);
              d.setDate(d.getDate() + i);
              const iso = d.toISOString().split('T')[0];
              const dayAppts = appointments.filter(
                (a) => a.start_time && String(a.start_time).slice(0, 10) === iso
              );
              return { date: d, iso, dayAppts };
            });

            const shiftWeek = (days) => {
              setCalendarWeekStart((prev) => {
                const next = new Date(prev);
                next.setDate(next.getDate() + days);
                return next;
              });
            };

            return (
              <div className="doc-calendar-view" id="doc-calendar-view">
                <div className="doc-calendar-toolbar">
                  <div>
                    <h2 className="h5 fw-bold mb-1">Medora Doctor Calendar</h2>
                    <p className="text-muted small mb-0">
                      Showing confirmed & approved patient appointments ({appointments.length} total scheduled)
                    </p>
                  </div>
                  <div className="d-flex flex-wrap gap-2">
                    <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => shiftWeek(-7)}>
                      <i className="bi bi-chevron-left"></i> Prev 7 Days
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-primary"
                      onClick={() => {
                        const t = new Date();
                        t.setHours(0, 0, 0, 0);
                        setCalendarWeekStart(t);
                      }}
                    >
                      Today
                    </button>
                    <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => shiftWeek(7)}>
                      Next 7 Days <i className="bi bi-chevron-right"></i>
                    </button>
                    <button type="button" className="btn btn-sm btn-primary" onClick={loadAppointments}>
                      <i className="bi bi-arrow-clockwise me-1"></i> Refresh
                    </button>
                  </div>
                </div>

                {isLoading ? (
                  <div className="doc-dashboard__loading">
                    <div className="spinner-border spinner-border-sm text-primary" role="status"></div>
                    <span>Loading calendar...</span>
                  </div>
                ) : (
                  <>
                    <div className="doc-calendar-grid">
                      {weekDays.map(({ date, iso, dayAppts }) => (
                        <div
                          key={iso}
                          className={`doc-calendar-day-col ${iso === todayStr ? 'doc-calendar-day-col--today' : ''}`}
                        >
                          <div className="doc-calendar-day-header">
                            <span>{date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })}</span>
                            <span className="badge bg-light text-dark">{dayAppts.length}</span>
                          </div>
                          {dayAppts.length === 0 ? (
                            <p className="text-muted small mb-0">No appointments</p>
                          ) : (
                            dayAppts.map((appt) => (
                              <div
                                key={appt.id}
                                className="doc-calendar-event"
                                onClick={() => {
                                  setSelectedAppt(appt);
                                  setDoctorComment(appt.doctor_comment || '');
                                  setActiveTab('APPROVED');
                                }}
                              >
                                <div className="doc-calendar-event__time">
                                  {new Date(appt.start_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                                  {' - '}
                                  {new Date(appt.end_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                                </div>
                                <div className="doc-calendar-event__patient">{appt.patient_name}</div>
                                <div className="d-flex flex-wrap align-items-center gap-1 mt-1">
                                  <span className={`doc-dashboard__status-pill doc-dashboard__status-pill--${appt.status.toLowerCase()}`}>
                                    {appt.status}
                                  </span>
                                  {(appt.calendar_sequence || 0) > 0 && (
                                    <span className="doc-dashboard__status-pill doc-dashboard__status-pill--rescheduled">
                                      Rescheduled
                                    </span>
                                  )}
                                </div>
                              </div>
                            ))
                          )}
                        </div>
                      ))}
                    </div>

                    {appointments.length > 0 && (
                      <div className="mt-4 pt-3 border-top">
                        <h3 className="h6 fw-bold mb-2">All Scheduled Upcoming Appointments</h3>
                        <div className="list-group">
                          {appointments.map((appt) => (
                            <button
                              type="button"
                              key={appt.id}
                              className="list-group-item list-group-item-action d-flex justify-content-between align-items-center"
                              onClick={() => {
                                setSelectedAppt(appt);
                                setDoctorComment(appt.doctor_comment || '');
                                setActiveTab('APPROVED');
                              }}
                            >
                              <div>
                                <strong>{appt.patient_name}</strong>{' '}
                                <span className="text-muted small ms-2">
                                  {new Date(appt.start_time).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}
                                </span>
                              </div>
                              <div>
                                <span className={`doc-dashboard__status-pill doc-dashboard__status-pill--${appt.status.toLowerCase()}`}>
                                  {appt.status}
                                </span>
                                {(appt.calendar_sequence || 0) > 0 && (
                                  <span className="doc-dashboard__status-pill doc-dashboard__status-pill--rescheduled">
                                    Rescheduled
                                  </span>
                                )}
                              </div>
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>
            );
          })()}

          {/* VIEW: APPOINTMENT LIST & DETAIL (INBOX / APPROVED / REJECTED / HOLD / DAILY / HISTORY) */}
          {['INBOX', 'APPROVED', 'REJECTED', 'HOLD', 'DAILY', 'HISTORY'].includes(activeTab) && (
            <div className="doc-dashboard__split-view">
              {/* List Pane */}
              <div className="doc-dashboard__list-pane">
                <div className="doc-dashboard__pane-header">
                  <h2>
                    {activeTab === 'INBOX' && 'Inbox — Pending Requests'}
                    {activeTab === 'DAILY' && "Today's Patient Lineup"}
                    {activeTab === 'APPROVED' && 'Confirmed & Approved Appointments'}
                    {activeTab === 'REJECTED' && 'Declined Appointments'}
                    {activeTab === 'HOLD' && 'On-Hold Appointments'}
                    {activeTab === 'HISTORY' && 'All Appointments History'}
                  </h2>
                  <span className="badge bg-light text-dark">{appointments.length} Total</span>
                </div>

                {isLoading ? (
                  <div className="doc-dashboard__loading">
                    <div className="spinner-border spinner-border-sm text-primary" role="status"></div>
                    <span>Loading appointments...</span>
                  </div>
                ) : appointments.length === 0 ? (
                  <div className="doc-dashboard__empty-pane">
                    <i className="bi bi-folder2-open"></i>
                    <p>No appointments in this category.</p>
                  </div>
                ) : (
                  <div className="doc-dashboard__items-list">
                    {appointments.map((appt) => {
                      const isSelected = selectedAppt?.id === appt.id;
                      const dateFormatted = new Date(appt.start_time).toLocaleDateString('en-US', {
                        month: 'short',
                        day: 'numeric',
                      });
                      const timeFormatted = new Date(appt.start_time).toLocaleTimeString([], {
                        hour: '2-digit',
                        minute: '2-digit',
                      });

                      return (
                        <div
                          key={appt.id}
                          className={`doc-dashboard__item-card ${isSelected ? 'doc-dashboard__item-card--active' : ''}`}
                          onClick={() => {
                            setSelectedAppt(appt);
                            setDoctorComment(appt.doctor_comment || '');
                          }}
                        >
                          <div className="doc-dashboard__item-header">
                            <strong>{appt.patient_name}</strong>
                            <div>
                              <span className={`doc-dashboard__status-pill doc-dashboard__status-pill--${appt.status.toLowerCase()}`}>
                                {appt.status}
                              </span>
                              {(appt.calendar_sequence || 0) > 0 && (
                                <span className="doc-dashboard__status-pill doc-dashboard__status-pill--rescheduled">
                                  Rescheduled
                                </span>
                              )}
                            </div>
                          </div>
                          <div className="doc-dashboard__item-meta">
                            <span><i className="bi bi-calendar3"></i> {dateFormatted} at {timeFormatted}</span>
                            <span><i className="bi bi-person"></i> Age: {appt.age || '—'} yrs</span>
                            <span><i className="bi bi-tag"></i> {appt.booking_type}</span>
                          </div>
                          {appt.symptoms_description && (
                            <p className="doc-dashboard__item-snippet">
                              {appt.symptoms_description.substring(0, 75)}...
                            </p>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Detail Pane */}
              <div className="doc-dashboard__detail-pane">
                {selectedAppt ? (
                  <div className="doc-dashboard__detail-card">
                    <div className="doc-dashboard__detail-header">
                      <div>
                        <span className="doc-dashboard__detail-badge">{selectedAppt.booking_type} BOOKING</span>
                        <h2 className="doc-dashboard__detail-name">{selectedAppt.patient_name}</h2>
                        <span className="text-muted-custom small">
                          Requested for: {new Date(selectedAppt.start_time).toLocaleString()}
                        </span>
                      </div>
                      <span className={`doc-dashboard__status-pill doc-dashboard__status-pill--${selectedAppt.status.toLowerCase()}`}>
                        {selectedAppt.status}
                      </span>
                    </div>

                    {/* Patient Vital Info */}
                    <div className="doc-dashboard__patient-grid">
                      <div>
                        <label>Phone</label>
                        <p>{selectedAppt.phone_no}</p>
                      </div>
                      <div>
                        <label>Gender</label>
                        <p>{selectedAppt.gender}</p>
                      </div>
                      <div>
                        <label>Date of Birth / Age</label>
                        <p>{selectedAppt.dob} ({selectedAppt.age} years)</p>
                      </div>
                      {selectedAppt.relationship && (
                        <div>
                          <label>Relationship</label>
                          <p>{selectedAppt.relationship}</p>
                        </div>
                      )}
                    </div>

                    {/* Symptoms Box */}
                    <div className="doc-dashboard__symptoms-box">
                      <label><i className="bi bi-clipboard-pulse"></i> Patient Symptoms & Health Concerns</label>
                      <div className="doc-dashboard__symptoms-content">
                        {selectedAppt.symptoms_description || 'No specific symptoms described.'}
                      </div>
                    </div>

                    {/* Rejection Reason (If Rejected) */}
                    {selectedAppt.status === 'REJECTED' && selectedAppt.rejection_reason && (
                      <div className="alert alert-danger">
                        <strong>Reason for Rejection:</strong> {selectedAppt.rejection_reason}
                      </div>
                    )}

                    {/* Doctor's Comment Input */}
                    <div className="doc-dashboard__comment-box">
                      <label htmlFor="doctor-comment-input">Doctor's Comment / Clinical Instructions</label>
                      <textarea
                        id="doctor-comment-input"
                        className="form-control"
                        rows="3"
                        placeholder="Add preparation instructions or clinical notes for the patient (sent via notification)..."
                        value={doctorComment}
                        onChange={(e) => setDoctorComment(e.target.value)}
                      ></textarea>
                    </div>

                    {/* Action Buttons */}
                    <div className="doc-dashboard__actions">
                      <button
                        className="btn btn-success"
                        disabled={isLoading || selectedAppt.status === 'APPROVED' || selectedAppt.status === 'CONFIRMED'}
                        onClick={() => handleStatusChange('APPROVED')}
                      >
                        <i className="bi bi-check-lg"></i> Approve Appointment
                      </button>

                      <button
                        className="btn btn-warning"
                        disabled={isLoading || selectedAppt.status === 'HOLD'}
                        onClick={() => handleStatusChange('HOLD')}
                      >
                        <i className="bi bi-pause-fill"></i> Place on Hold
                      </button>

                      <button
                        className="btn btn-danger"
                        disabled={isLoading || selectedAppt.status === 'REJECTED'}
                        onClick={() => openRejectionModal(selectedAppt)}
                      >
                        <i className="bi bi-x-lg"></i> Reject Request
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="doc-dashboard__empty-detail">
                    <i className="bi bi-arrow-left-circle"></i>
                    <p>Select an appointment from the list to view clinical details and take action.</p>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* VIEW: SCHEDULE CONFIGURATION */}
          {activeTab === 'SCHEDULE' && scheduleConfig && (
            <div className="doc-dashboard__config-view">
              <div className="doc-dashboard__config-header">
                <h2>Doctor Working Shifts & Dynamic Slot Rules</h2>
                <p className="text-muted-custom">
                  Slots are automatically calculated for patient booking according to these parameters.
                </p>
              </div>

              <form onSubmit={handleSaveScheduleConfig} className="doc-dashboard__config-form">
                {/* Working Days */}
                <div className="mb-4">
                  <label className="form-label fw-bold">Working Days</label>
                  <div className="d-flex flex-wrap gap-2">
                    {DAYS_OF_WEEK.map((day) => {
                      const isChecked = scheduleConfig.working_days.includes(day);
                      return (
                        <button
                          type="button"
                          key={day}
                          className={`btn btn-sm ${isChecked ? 'btn-primary' : 'btn-outline-secondary'}`}
                          onClick={() => {
                            const newDays = isChecked
                              ? scheduleConfig.working_days.filter((d) => d !== day)
                              : [...scheduleConfig.working_days, day];
                            setScheduleConfig({ ...scheduleConfig, working_days: newDays });
                          }}
                        >
                          {isChecked && <i className="bi bi-check2 me-1"></i>}
                          {day}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="row g-3 mb-4">
                  {/* Morning Shift */}
                  <div className="col-md-6">
                    <div className="p-3 border rounded bg-light">
                      <h5 className="fw-bold text-primary"><i className="bi bi-sunrise-fill me-2"></i>Morning Shift</h5>
                      <div className="row g-2 mt-2">
                        <div className="col-6">
                          <label className="small text-muted">Start Time</label>
                          <input
                            type="time"
                            className="form-control"
                            value={scheduleConfig.morning_shift_start.substring(0, 5)}
                            onChange={(e) =>
                              setScheduleConfig({ ...scheduleConfig, morning_shift_start: e.target.value + ':00' })
                            }
                            required
                          />
                        </div>
                        <div className="col-6">
                          <label className="small text-muted">End Time</label>
                          <input
                            type="time"
                            className="form-control"
                            value={scheduleConfig.morning_shift_end.substring(0, 5)}
                            onChange={(e) =>
                              setScheduleConfig({ ...scheduleConfig, morning_shift_end: e.target.value + ':00' })
                            }
                            required
                          />
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Evening Shift */}
                  <div className="col-md-6">
                    <div className="p-3 border rounded bg-light">
                      <h5 className="fw-bold text-primary"><i className="bi bi-sunset-fill me-2"></i>Evening Shift</h5>
                      <div className="row g-2 mt-2">
                        <div className="col-6">
                          <label className="small text-muted">Start Time</label>
                          <input
                            type="time"
                            className="form-control"
                            value={scheduleConfig.evening_shift_start.substring(0, 5)}
                            onChange={(e) =>
                              setScheduleConfig({ ...scheduleConfig, evening_shift_start: e.target.value + ':00' })
                            }
                            required
                          />
                        </div>
                        <div className="col-6">
                          <label className="small text-muted">End Time</label>
                          <input
                            type="time"
                            className="form-control"
                            value={scheduleConfig.evening_shift_end.substring(0, 5)}
                            onChange={(e) =>
                              setScheduleConfig({ ...scheduleConfig, evening_shift_end: e.target.value + ':00' })
                            }
                            required
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="row g-3 mb-4">
                  {/* Slot Duration */}
                  <div className="col-md-4">
                    <label className="form-label fw-bold">Appointment Duration</label>
                    <div className="input-group">
                      <input
                        type="number"
                        className="form-control"
                        min="10"
                        max="120"
                        step="5"
                        value={scheduleConfig.appointment_duration}
                        onChange={(e) =>
                          setScheduleConfig({
                            ...scheduleConfig,
                            appointment_duration: parseInt(e.target.value, 10) || 30,
                          })
                        }
                        required
                      />
                      <span className="input-group-text">Minutes</span>
                    </div>
                  </div>

                  {/* Lunch / Break Time */}
                  <div className="col-md-4">
                    <label className="form-label fw-bold">Break / Lunch Time</label>
                    <div className="d-flex gap-2">
                      <input
                        type="time"
                        className="form-control"
                        value={scheduleConfig.break_time_start.substring(0, 5)}
                        onChange={(e) =>
                          setScheduleConfig({ ...scheduleConfig, break_time_start: e.target.value + ':00' })
                        }
                        required
                      />
                      <input
                        type="time"
                        className="form-control"
                        value={scheduleConfig.break_time_end.substring(0, 5)}
                        onChange={(e) =>
                          setScheduleConfig({ ...scheduleConfig, break_time_end: e.target.value + ':00' })
                        }
                        required
                      />
                    </div>
                  </div>

                  {/* Max Daily Appointments */}
                  <div className="col-md-4">
                    <label className="form-label fw-bold">Daily Appointment Cap</label>
                    <input
                      type="number"
                      className="form-control"
                      min="1"
                      max="100"
                      value={scheduleConfig.max_daily_appointments}
                      onChange={(e) =>
                        setScheduleConfig({
                          ...scheduleConfig,
                          max_daily_appointments: parseInt(e.target.value, 10) || 16,
                        })
                      }
                      required
                    />
                  </div>
                </div>

                <button type="submit" className="btn btn-primary px-4" disabled={isSavingSchedule}>
                  {isSavingSchedule ? 'Saving...' : 'Save Schedule Settings'}
                </button>
              </form>

              {/* Holiday & Unavailable Dates Manager */}
              <div className="mt-5 pt-4 border-top">
                <h3 className="h5 fw-bold mb-3"><i className="bi bi-calendar-x text-danger me-2"></i>Clinic Holidays & Doctor Leaves</h3>

                {/* Add Holiday Form */}
                <form onSubmit={handleAddHoliday} className="row g-2 align-items-end mb-4">
                  <div className="col-md-4">
                    <label className="form-label small text-muted">Holiday Date</label>
                    <input
                      type="date"
                      className="form-control"
                      value={newHolidayDate}
                      min={new Date().toISOString().split('T')[0]}
                      onChange={(e) => setNewHolidayDate(e.target.value)}
                      required
                    />
                  </div>
                  <div className="col-md-5">
                    <label className="form-label small text-muted">Reason / Note</label>
                    <input
                      type="text"
                      className="form-control"
                      placeholder="e.g., Annual Medical Conference, Personal Leave"
                      value={newHolidayReason}
                      onChange={(e) => setNewHolidayReason(e.target.value)}
                    />
                  </div>
                  <div className="col-md-3">
                    <button type="submit" className="btn btn-outline-danger w-100">
                      <i className="bi bi-plus-lg me-1"></i> Block Date
                    </button>
                  </div>
                </form>

                {/* Holidays List */}
                <div className="doc-dashboard__holidays-table">
                  {holidays.length === 0 ? (
                    <p className="text-muted small">No upcoming holidays scheduled.</p>
                  ) : (
                    <table className="table table-sm table-bordered align-middle">
                      <thead className="table-light">
                        <tr>
                          <th>Date</th>
                          <th>Reason</th>
                          <th style={{ width: '80px' }}>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {holidays.map((h) => (
                          <tr key={h.id}>
                            <td className="fw-bold">{h.holiday_date}</td>
                            <td>{h.reason}</td>
                            <td>
                              <button
                                className="btn btn-sm btn-outline-danger"
                                onClick={() => handleRemoveHoliday(h.id)}
                              >
                                <i className="bi bi-trash"></i>
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* VIEW: DOCTOR PROFILE SETTINGS */}
          {activeTab === 'PROFILE' && doctorProfile && (
            <div className="doc-dashboard__config-view">
              <div className="doc-dashboard__config-header">
                <h2>Doctor Profile & Clinical Credentials</h2>
                <p className="text-muted-custom">
                  Update your publicly displayed qualifications, clinic capabilities, and consultation charges.
                </p>
              </div>

              <form onSubmit={handleSaveProfile} className="doc-dashboard__config-form">
                <div className="row g-3 mb-3">
                  <div className="col-md-6">
                    <label className="form-label fw-bold">Doctor Full Name</label>
                    <input
                      type="text"
                      className="form-control"
                      value={`Dr. ${doctorProfile.firstname} ${doctorProfile.lastname}`}
                      disabled
                    />
                  </div>
                  <div className="col-md-6">
                    <label className="form-label fw-bold">Specialization & License</label>
                    <input
                      type="text"
                      className="form-control"
                      value={`${doctorProfile.specialization} (${doctorProfile.license_no})`}
                      disabled
                    />
                  </div>
                </div>

                <div className="row g-3 mb-3">
                  <div className="col-md-6">
                    <label className="form-label fw-bold">Consultation Fee (€)</label>
                    <input
                      type="number"
                      className="form-control"
                      value={doctorProfile.fees_euro}
                      onChange={(e) => setDoctorProfile({ ...doctorProfile, fees_euro: e.target.value })}
                      required
                    />
                  </div>
                  <div className="col-md-6">
                    <label className="form-label fw-bold">Direct Phone / Hotline</label>
                    <input
                      type="text"
                      className="form-control"
                      value={doctorProfile.phone}
                      onChange={(e) => setDoctorProfile({ ...doctorProfile, phone: e.target.value })}
                      required
                    />
                  </div>
                </div>

                <div className="mb-3">
                  <label className="form-label fw-bold">Hospital / Clinic Address</label>
                  <input
                    type="text"
                    className="form-control"
                    value={doctorProfile.hospital_address}
                    onChange={(e) => setDoctorProfile({ ...doctorProfile, hospital_address: e.target.value })}
                    required
                  />
                </div>

                <div className="mb-3">
                  <label className="form-label fw-bold">Qualifications & Board Certifications</label>
                  <textarea
                    className="form-control"
                    rows="2"
                    value={doctorProfile.qualifications}
                    onChange={(e) => setDoctorProfile({ ...doctorProfile, qualifications: e.target.value })}
                  ></textarea>
                </div>

                <div className="mb-3">
                  <label className="form-label fw-bold">Experience & Clinical Background</label>
                  <textarea
                    className="form-control"
                    rows="3"
                    value={doctorProfile.experience_details}
                    onChange={(e) => setDoctorProfile({ ...doctorProfile, experience_details: e.target.value })}
                  ></textarea>
                </div>

                <div className="mb-4">
                  <label className="form-label fw-bold">Clinic / Hospital Equipment & Diagnostic Facilities</label>
                  <textarea
                    className="form-control"
                    rows="3"
                    value={doctorProfile.clinic_or_hospital_details}
                    onChange={(e) => setDoctorProfile({ ...doctorProfile, clinic_or_hospital_details: e.target.value })}
                  ></textarea>
                </div>

                <button type="submit" className="btn btn-primary px-4" disabled={isSavingProfile}>
                  {isSavingProfile ? 'Saving Profile...' : 'Save Profile Changes'}
                </button>
              </form>
            </div>
          )}

          {/* VIEW: REVIEWS & RATINGS */}
          {activeTab === 'RATINGS' && (
            <div className="doc-dashboard__config-view">
              <div className="doc-dashboard__config-header">
                <h2>Patient Reviews & Ratings ({reviews.length})</h2>
                <p className="text-muted-custom">Feedback submitted by verified patients after their consultations.</p>
              </div>

              {reviews.length === 0 ? (
                <p className="text-muted">No reviews recorded yet.</p>
              ) : (
                <div className="doc-dashboard__reviews-grid">
                  {reviews.map((r) => (
                    <div key={r.id} className="p-3 border rounded bg-white shadow-sm">
                      <div className="d-flex justify-content-between align-items-center mb-2">
                        <strong>{r.patient_name}</strong>
                        <span className="text-warning">
                          {[...Array(r.rating)].map((_, i) => (
                            <i key={i} className="bi bi-star-fill me-1"></i>
                          ))}
                        </span>
                      </div>
                      <p className="text-muted small mb-1">"{r.review_text}"</p>
                      <span className="text-muted" style={{ fontSize: '0.72rem' }}>
                        {new Date(r.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </main>
      </div>

      {/* REJECTION REASON MODAL */}
      {rejectionModalAppt && (
        <div className="doc-dashboard__modal-overlay">
          <div className="doc-dashboard__modal-card">
            <div className="doc-dashboard__modal-header">
              <h3>Decline Appointment Request</h3>
              <button
                className="btn-close"
                onClick={() => setRejectionModalAppt(null)}
                aria-label="Close"
              ></button>
            </div>

            <div className="doc-dashboard__modal-body">
              <p>
                Please specify a reason for declining the appointment request for{' '}
                <strong>{rejectionModalAppt.patient_name}</strong> on{' '}
                <strong>
                  {new Date(rejectionModalAppt.start_time).toLocaleDateString()} at{' '}
                  {new Date(rejectionModalAppt.start_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </strong>
                . This reason will be sent to the patient.
              </p>

              <div className="mb-3">
                <label className="form-label fw-bold">Rejection Reason <span className="text-danger">*</span></label>
                <select
                  className="form-select mb-2"
                  value={rejectionReason}
                  onChange={(e) => setRejectionReason(e.target.value)}
                >
                  <option value="Schedule conflict / Emergency surgery">Schedule conflict / Emergency surgery</option>
                  <option value="Specialist unavailable on requested day">Specialist unavailable on requested day</option>
                  <option value="Please consult general emergency ward">Please consult general emergency ward</option>
                  <option value="Clinic closed for hospital maintenance">Clinic closed for hospital maintenance</option>
                  <option value="Other (specify below)">Other (specify below)</option>
                </select>

                <textarea
                  className="form-control"
                  rows="3"
                  placeholder="Enter detailed reason for the patient..."
                  value={rejectionReason}
                  onChange={(e) => setRejectionReason(e.target.value)}
                  required
                ></textarea>
              </div>
            </div>

            <div className="doc-dashboard__modal-footer">
              <button
                className="btn btn-secondary"
                onClick={() => setRejectionModalAppt(null)}
                disabled={isRejecting}
              >
                Cancel
              </button>
              <button
                className="btn btn-danger"
                onClick={handleConfirmRejection}
                disabled={isRejecting || !rejectionReason.trim()}
              >
                {isRejecting ? 'Rejecting...' : 'Confirm Rejection'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
