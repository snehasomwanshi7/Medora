import React, { useState, useEffect, useCallback } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import {
  getPatientAppointments,
  cancelAppointment,
  rescheduleAppointment,
  getDoctorDynamicSchedule,
  exportData,
  anonymizeAccount,
} from '../api/doctorApi';
import ReviewModal from '../components/ReviewModal';
import './PatientDashboard.css';

const CANCELLATION_LIMIT_HOURS = 5;

export default function PatientDashboard() {
  const { user } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [cancellingId, setCancellingId] = useState(null);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);
  const [activeTab, setActiveTab] = useState('upcoming'); // 'upcoming' | 'history'

  // Reschedule Modal State
  const [reschedAppt, setReschedAppt] = useState(null);
  const [reschedDate, setReschedDate] = useState(() => new Date().toISOString().split('T')[0]);
  const [reschedSlots, setReschedSlots] = useState([]);
  const [reschedLoadingSlots, setReschedLoadingSlots] = useState(false);
  const [selectedNewSlot, setSelectedNewSlot] = useState(null);
  const [reschedSubmitting, setReschedSubmitting] = useState(false);
  const [reschedError, setReschedError] = useState('');

  // Review Modal State
  const [reviewModalData, setReviewModalData] = useState(null);

  const fetchAppointments = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    try {
      // profile_id corresponds to patient id, default to 1 if not set
      const patientId = user.profile_id || 1;
      const data = await getPatientAppointments(patientId);
      setAppointments(data || []);
    } catch (err) {
      console.error('Failed to load patient appointments:', err);
      setError('Could not load your appointments. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    fetchAppointments();
  }, [fetchAppointments]);

  const loadSlotsForReschedule = useCallback(async (doctorId, targetDate) => {
    setReschedLoadingSlots(true);
    setReschedError('');
    setSelectedNewSlot(null);
    try {
      const schedule = await getDoctorDynamicSchedule(doctorId, targetDate);
      const now = new Date();
      const combined = [...(schedule.morning_slots || []), ...(schedule.evening_slots || [])].filter(
        (s) => s.is_available && new Date(s.start_time) > now
      );
      setReschedSlots(combined);
    } catch (err) {
      console.error('Failed to fetch reschedule slots:', err);
      setReschedError('Unable to load available time slots for this date.');
      setReschedSlots([]);
    } finally {
      setReschedLoadingSlots(false);
    }
  }, []);

  const openRescheduleModal = useCallback(
    (appt) => {
      const defaultDate = new Date(appt.start_time) > new Date()
        ? String(appt.start_time).slice(0, 10)
        : new Date().toISOString().split('T')[0];
      setReschedAppt(appt);
      setReschedDate(defaultDate);
      loadSlotsForReschedule(appt.doctor_id, defaultDate);
    },
    [loadSlotsForReschedule]
  );

  // Support deep link /patient/appointments/:id/reschedule from Email / WhatsApp CTA
  useEffect(() => {
    const match = location.pathname.match(/\/patient\/appointments\/(\d+)\/reschedule\/?$/);
    if (match && appointments.length > 0) {
      const targetId = Number(match[1]);
      const found = appointments.find((a) => a.id === targetId);
      if (found && ['CONFIRMED', 'APPROVED', 'PENDING'].includes(found.status)) {
        openRescheduleModal(found);
        navigate('/patient/dashboard', { replace: true });
      }
    }
  }, [location.pathname, appointments, openRescheduleModal, navigate]);

  const handleConfirmReschedule = async (e) => {
    e.preventDefault();
    if (!reschedAppt || !selectedNewSlot) return;
    setReschedSubmitting(true);
    setReschedError('');
    try {
      await rescheduleAppointment(reschedAppt.id, selectedNewSlot.start_time, selectedNewSlot.end_time);
      setSuccessMsg('Appointment rescheduled! Updated confirmation & calendar invite (.ics) have been sent.');
      setReschedAppt(null);
      await fetchAppointments();
    } catch (err) {
      setReschedError(err.response?.data?.detail || 'Failed to reschedule appointment.');
    } finally {
      setReschedSubmitting(false);
    }
  };

  const handleCancel = async (apptId) => {
    if (!window.confirm('Are you sure you want to cancel this appointment?')) return;
    setCancellingId(apptId);
    setError(null);
    setSuccessMsg(null);
    try {
      await cancelAppointment(apptId);
      setSuccessMsg('Appointment cancelled successfully.');
      await fetchAppointments();
    } catch (err) {
      const msg = err.response?.data?.detail || 'Failed to cancel appointment.';
      setError(msg);
    } finally {
      setCancellingId(null);
    }
  };

  const isWithinCancellationWindow = (startTimeStr) => {
    const start = new Date(startTimeStr);
    const now = new Date();
    const diffHours = (start.getTime() - now.getTime()) / (1000 * 60 * 60);
    return diffHours < CANCELLATION_LIMIT_HOURS;
  };

  const hasAppointmentEnded = (endTimeStr) => {
    const end = new Date(endTimeStr);
    const now = new Date();
    return now.getTime() >= end.getTime();
  };

  const now = new Date();
  const upcomingAppointments = appointments.filter((a) => {
    const end = new Date(a.end_time);
    return end >= now && a.status !== 'CANCELLED' && a.status !== 'REJECTED';
  });

  const historyAppointments = appointments.filter((a) => {
    const end = new Date(a.end_time);
    return end < now || a.status === 'CANCELLED' || a.status === 'REJECTED';
  });

  const handleExportData = async () => {
    try {
      setLoading(true);
      const data = await exportData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `gdpr_export_${new Date().toISOString().split('T')[0]}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      setSuccessMsg('Your data has been successfully exported.');
    } catch (err) {
      console.error(err);
      setError('Failed to export data.');
    } finally {
      setLoading(false);
    }
  };

  const handleAnonymize = async () => {
    const confirmText = "WARNING: This will permanently anonymize your account and delete your personal data. You will be logged out and cannot undo this action. Type 'DELETE' to confirm.";
    const userInput = window.prompt(confirmText);
    if (userInput === 'DELETE') {
      try {
        setLoading(true);
        await anonymizeAccount();
        // Clear local storage and redirect to home
        localStorage.removeItem('df_token');
        localStorage.removeItem('df_user');
        window.location.href = '/';
      } catch (err) {
        console.error(err);
        setError('Failed to anonymize account.');
        setLoading(false);
      }
    }
  };

  const displayedAppointments = activeTab === 'upcoming' ? upcomingAppointments : historyAppointments;

  return (
    <div className="patient-dashboard" id="patient-dashboard">
      <div className="patient-dashboard__header">
        <div>
          <h1 className="patient-dashboard__title">
            <i className="bi bi-calendar-heart"></i> My Health & Appointments
          </h1>
          <p className="patient-dashboard__subtitle">
            Welcome back, {user?.display_name || 'Patient'}! Track and manage your scheduled consultations.
          </p>
        </div>
        <div style={{display: 'flex', gap: '10px', alignItems: 'center'}}>
          <button 
            className="patient-btn patient-btn--cancel" 
            style={{backgroundColor: '#6c757d', color: 'white'}}
            onClick={handleExportData}
            title="Download your data (GDPR Right of Access)"
          >
            <i className="bi bi-download"></i> Export Data
          </button>
          <button 
            className="patient-btn patient-btn--cancel" 
            onClick={handleAnonymize}
            title="Anonymize your account (GDPR Right to Erasure)"
          >
            <i className="bi bi-trash"></i> Delete Account
          </button>
          <a href="/" className="patient-dashboard__book-btn" id="new-booking-btn">
            <i className="bi bi-plus-circle-fill"></i>
            Book New Consultation
          </a>
        </div>
      </div>

      {error && (
        <div className="patient-alert patient-alert--error" role="alert">
          <i className="bi bi-exclamation-triangle-fill"></i>
          <span>{error}</span>
          <button className="patient-alert__close" onClick={() => setError(null)}>×</button>
        </div>
      )}

      {successMsg && (
        <div className="patient-alert patient-alert--success" role="alert">
          <i className="bi bi-check-circle-fill"></i>
          <span>{successMsg}</span>
          <button className="patient-alert__close" onClick={() => setSuccessMsg(null)}>×</button>
        </div>
      )}

      {/* Tabs */}
      <div className="patient-tabs">
        <button
          className={`patient-tab ${activeTab === 'upcoming' ? 'patient-tab--active' : ''}`}
          onClick={() => setActiveTab('upcoming')}
          id="tab-upcoming"
        >
          <i className="bi bi-clock-history"></i>
          Upcoming ({upcomingAppointments.length})
        </button>
        <button
          className={`patient-tab ${activeTab === 'history' ? 'patient-tab--active' : ''}`}
          onClick={() => setActiveTab('history')}
          id="tab-history"
        >
          <i className="bi bi-journal-medical"></i>
          History ({historyAppointments.length})
        </button>
      </div>

      {/* Content */}
      {loading ? (
        <div className="patient-loading">
          <div className="spinner-border text-primary" role="status"></div>
          <p>Loading your appointments...</p>
        </div>
      ) : displayedAppointments.length === 0 ? (
        <div className="patient-empty">
          <div className="patient-empty__icon">
            <i className={activeTab === 'upcoming' ? 'bi bi-calendar-x' : 'bi bi-archive'}></i>
          </div>
          <h3>{activeTab === 'upcoming' ? 'No Upcoming Appointments' : 'No Past Appointments'}</h3>
          <p>
            {activeTab === 'upcoming'
              ? "You don't have any scheduled appointments right now."
              : 'Your past consultations and status history will appear here.'}
          </p>
          {activeTab === 'upcoming' && (
            <a href="/" className="patient-empty__action">
              Find Doctors & Book Slots
            </a>
          )}
        </div>
      ) : (
        <div className="patient-appointments-grid">
          {displayedAppointments.map((appt) => {
            const isTooLateToCancel = isWithinCancellationWindow(appt.start_time);
            const canModify = ['CONFIRMED', 'APPROVED', 'PENDING'].includes(appt.status) && activeTab === 'upcoming';
            const canCancel = canModify;
            const ended = hasAppointmentEnded(appt.end_time);
            const canReview = ended && ['CONFIRMED', 'APPROVED', 'HOLD'].includes(appt.status);

            return (
              <div
                key={appt.id}
                className={`patient-appt-card patient-appt-card--${appt.status.toLowerCase()}`}
                id={`patient-appt-${appt.id}`}
              >
                <div className="patient-appt-card__header">
                  <div className="patient-appt-card__doc-info">
                    <div className="patient-appt-card__avatar">
                      <i className="bi bi-person-fill"></i>
                    </div>
                    <div>
                      <h3 className="patient-appt-card__doc-name">{appt.doctor_name || 'Specialist Doctor'}</h3>
                      <span className="patient-appt-card__doc-spec">{appt.doctor_specialization || 'Healthcare Provider'}</span>
                    </div>
                  </div>
                  <span className={`patient-status-badge patient-status-badge--${appt.status.toLowerCase()}`}>
                    {appt.status === 'PENDING' && <i className="bi bi-hourglass-split"></i>}
                    {(appt.status === 'APPROVED' || appt.status === 'CONFIRMED') && <i className="bi bi-check-circle-fill"></i>}
                    {appt.status === 'REJECTED' && <i className="bi bi-x-circle-fill"></i>}
                    {appt.status === 'CANCELLED' && <i className="bi bi-slash-circle"></i>}
                    {appt.status === 'HOLD' && <i className="bi bi-pause-circle"></i>}
                    {appt.status}
                    {(appt.calendar_sequence || 0) > 0 ? ' (Rescheduled)' : ''}
                  </span>
                </div>

                <div className="patient-appt-card__body">
                  <div className="patient-appt-detail">
                    <i className="bi bi-calendar-event"></i>
                    <span>
                      <strong>Date & Time:</strong>{' '}
                      {new Date(appt.start_time).toLocaleDateString(undefined, {
                        weekday: 'short',
                        month: 'short',
                        day: 'numeric',
                        year: 'numeric',
                      })}{' '}
                      at{' '}
                      {new Date(appt.start_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} -{' '}
                      {new Date(appt.end_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>

                  <div className="patient-appt-detail">
                    <i className="bi bi-geo-alt"></i>
                    <span>
                      <strong>Location:</strong> {appt.hospital_address || 'Clinic / Hospital facility'}
                    </span>
                  </div>

                  <div className="patient-appt-detail">
                    <i className="bi bi-person"></i>
                    <span>
                      <strong>Patient:</strong> {appt.patient_name}{' '}
                      <span className="patient-appt-badge">{appt.booking_type}</span>
                    </span>
                  </div>

                  {appt.symptoms_description && (
                    <div className="patient-appt-detail patient-appt-detail--full">
                      <i className="bi bi-chat-left-text"></i>
                      <span>
                        <strong>Symptoms/Reason:</strong> {appt.symptoms_description}
                      </span>
                    </div>
                  )}

                  {appt.doctor_comment && (
                    <div className="patient-appt-notice patient-appt-notice--comment">
                      <i className="bi bi-info-circle-fill"></i>
                      <span>
                        <strong>Doctor Note:</strong> "{appt.doctor_comment}"
                      </span>
                    </div>
                  )}

                  {appt.rejection_reason && (
                    <div className="patient-appt-notice patient-appt-notice--rejected">
                      <i className="bi bi-exclamation-octagon-fill"></i>
                      <span>
                        <strong>Decline Reason:</strong> "{appt.rejection_reason}"
                      </span>
                    </div>
                  )}
                </div>

                <div className="patient-appt-card__footer">
                  {canModify && (
                    <button
                      type="button"
                      className="patient-btn patient-btn--reschedule"
                      onClick={() => openRescheduleModal(appt)}
                      id={`reschedule-appt-btn-${appt.id}`}
                    >
                      <i className="bi bi-calendar2-week"></i>
                      Reschedule
                    </button>
                  )}

                  {canCancel && (
                    <div className="patient-cancel-wrapper">
                      <button
                        className="patient-btn patient-btn--cancel"
                        onClick={() => handleCancel(appt.id)}
                        disabled={isTooLateToCancel || cancellingId === appt.id}
                        id={`cancel-appt-btn-${appt.id}`}
                        title={
                          isTooLateToCancel
                            ? 'Cancellations only allowed 5+ hours in advance'
                            : 'Cancel this scheduled consultation'
                        }
                      >
                        {cancellingId === appt.id ? (
                          <>
                            <span className="spinner-border spinner-border-sm me-2"></span>
                            Cancelling...
                          </>
                        ) : (
                          <>
                            <i className="bi bi-x-circle"></i>
                            Cancel Appointment
                          </>
                        )}
                      </button>
                      {isTooLateToCancel && (
                        <span className="patient-cancel-tooltip">
                          <i className="bi bi-info-circle"></i> Cancellations only allowed 5+ hours in advance
                        </span>
                      )}
                    </div>
                  )}

                  {canReview && (
                    <button
                      className="patient-btn patient-btn--review"
                      onClick={() =>
                        setReviewModalData({
                          doctorId: appt.doctor_id,
                          doctorName: appt.doctor_name || 'Dr. Specialist',
                          patientId: user?.profile_id || 1,
                          patientName: user?.display_name || appt.patient_name || 'Patient',
                          appointmentId: appt.id,
                        })
                      }
                      id={`review-btn-${appt.id}`}
                    >
                      <i className="bi bi-star-fill"></i>
                      Leave Review
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Reschedule Modal */}
      {reschedAppt && (
        <div className="patient-resched-backdrop" role="dialog" aria-modal="true" aria-label="Reschedule Appointment">
          <div className="patient-resched-modal">
            <div className="d-flex justify-content-between align-items-center mb-3">
              <h3 className="h5 fw-bold mb-0">
                <i className="bi bi-calendar2-week me-2 text-primary"></i>
                Reschedule Appointment
              </h3>
              <button
                type="button"
                className="btn-close"
                aria-label="Close reschedule modal"
                onClick={() => setReschedAppt(null)}
              ></button>
            </div>
            <p className="text-muted small mb-3">
              With <strong>{reschedAppt.doctor_name}</strong>
            </p>
            {reschedError && <div className="alert alert-danger py-2 small">{reschedError}</div>}
            <form onSubmit={handleConfirmReschedule}>
              <div className="mb-3">
                <label className="form-label fw-semibold" htmlFor="resched-date-input">Select New Date</label>
                <input
                  id="resched-date-input"
                  type="date"
                  className="form-control"
                  min={new Date().toISOString().split('T')[0]}
                  value={reschedDate}
                  onChange={(e) => {
                    const nextDate = e.target.value;
                    setReschedDate(nextDate);
                    loadSlotsForReschedule(reschedAppt.doctor_id, nextDate);
                  }}
                  required
                />
              </div>
              <div className="mb-3">
                <label className="form-label fw-semibold">Available Time Slots</label>
                {reschedLoadingSlots ? (
                  <div className="text-muted small"><span className="spinner-border spinner-border-sm me-2"></span>Loading slots...</div>
                ) : reschedSlots.length === 0 ? (
                  <p className="text-muted small mb-0">No open future slots on this date. Try another day.</p>
                ) : (
                  <div className="patient-resched-slots">
                    {reschedSlots.map((slot) => (
                      <button
                        key={slot.slot_id}
                        type="button"
                        className={`patient-resched-slot-btn ${
                          selectedNewSlot?.slot_id === slot.slot_id ? 'patient-resched-slot-btn--active' : ''
                        }`}
                        onClick={() => setSelectedNewSlot(slot)}
                      >
                        {slot.time_display}
                      </button>
                    ))}
                  </div>
                )}
              </div>
              <div className="d-flex justify-content-end gap-2 mt-4">
                <button type="button" className="btn btn-outline-secondary" onClick={() => setReschedAppt(null)}>
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={!selectedNewSlot || reschedSubmitting}
                >
                  {reschedSubmitting ? 'Updating...' : 'Confirm Reschedule'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Review Modal */}
      {reviewModalData && (
        <ReviewModal
          doctorId={reviewModalData.doctorId}
          doctorName={reviewModalData.doctorName}
          patientId={reviewModalData.patientId}
          patientName={reviewModalData.patientName}
          appointmentId={reviewModalData.appointmentId}
          onClose={() => setReviewModalData(null)}
          onSubmitted={() => {
            setSuccessMsg('Thank you! Your review has been submitted.');
            fetchAppointments();
          }}
        />
      )}
    </div>
  );
}
