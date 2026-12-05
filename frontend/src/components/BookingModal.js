import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import { useTranslation } from '../i18n';
import { createAppointment, describeSymptoms, getUserProfile } from '../api/doctorApi';
import { sanitizeText } from '../utils/sanitize';
import './BookingModal.css';

const RELATIONSHIPS = [
  'Father',
  'Mother',
  'Child / Son / Daughter',
  'Spouse / Partner',
  'Sibling',
  'Grandparent',
  'Other Relative',
];

// Helper to calculate age from DOB string YYYY-MM-DD
function calculateAge(dobStr) {
  if (!dobStr) return '';
  const birthDate = new Date(dobStr);
  if (isNaN(birthDate.getTime())) return '';
  const today = new Date();
  let age = today.getFullYear() - birthDate.getFullYear();
  const m = today.getMonth() - birthDate.getMonth();
  if (m < 0 || (m === 0 && today.getDate() < birthDate.getDate())) {
    age--;
  }
  return age >= 0 ? `${age} yrs` : '';
}

/**
 * Appointment Booking Modal
 */
export default function BookingModal({
  doctor,
  selectedSlot,
  selectedDate,
  onClose,
  onBookingSuccess,
}) {
  const { user } = useAuth();
  const { t } = useTranslation();
  const [userProfile, setUserProfile] = useState(null);

  const [bookingType, setBookingType] = useState('SELF'); // SELF or FAMILY
  const [patientName, setPatientName] = useState(() => user?.display_name || '');
  const [phoneNo, setPhoneNo] = useState(() => user?.phone_no || user?.phone || user?.mobile_number || '');
  const [gender, setGender] = useState(() => user?.gender || 'Male');
  const [dob, setDob] = useState(() => (user?.dob ? String(user.dob) : ''));
  const [relationship, setRelationship] = useState('Child / Son / Daughter');
  const [symptoms, setSymptoms] = useState('');
  const [gdprConsent, setGdprConsent] = useState(false);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isAiLoading, setIsAiLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);

  // Helper to populate fields from profile/context
  const populateSelfFields = useCallback((prof) => {
    const fullName = prof
      ? `${prof.firstname || ''} ${prof.lastname || ''}`.trim()
      : user?.display_name || '';
    const resolvedPhone =
      prof?.phone_no || prof?.phone || prof?.mobile_number || user?.phone_no || user?.phone || user?.mobile_number || '';
    setPatientName(fullName);
    setPhoneNo(resolvedPhone);
    setGender(prof?.gender || user?.gender || 'Male');
    setDob(prof?.dob ? String(prof.dob) : (user?.dob ? String(user.dob) : ''));
  }, [user]);

  // Fetch logged in user profile on mount
  useEffect(() => {
    async function loadProfile() {
      try {
        const data = await getUserProfile();
        setUserProfile(data);
        if (data) {
          populateSelfFields(data);
        }
      } catch (err) {
        console.warn('Could not fetch user profile details:', err);
        // Fallback to basic auth context user info
        if (user) {
          setPatientName(user.display_name || '');
          setPhoneNo(user.phone_no || user.phone || user.mobile_number || '');
        }
      }
    }
    loadProfile();
  }, [populateSelfFields, user]);

  // When switching between Self and Family, adjust initial form values
  const handleToggleBookingType = (type) => {
    setBookingType(type);
    if (type === 'SELF') {
      populateSelfFields(userProfile);
    } else {
      setPatientName('');
      setPhoneNo(userProfile?.phone_no || userProfile?.phone || user?.phone_no || user?.phone || '');
      setGender('Female');
      setDob('');
      setRelationship('Child / Son / Daughter');
    }
  };

  const calculatedAge = calculateAge(dob);

  // Clear form
  const handleClear = () => {
    if (bookingType === 'SELF') {
      setSymptoms('');
    } else {
      setPatientName('');
      setDob('');
      setSymptoms('');
      setRelationship('Child / Son / Daughter');
    }
    setGdprConsent(false);
    setError('');
  };

  // AI Symptoms Assistant
  const handleAiDescribe = async () => {
    if (!symptoms.trim()) {
      setError(t('modal.error_ai_keywords'));
      return;
    }

    setError('');
    setIsAiLoading(true);
    try {
      const ageNum = parseInt(calculatedAge, 10) || null;
      const res = await describeSymptoms({
        keywords: symptoms.trim(),
        patient_age: ageNum,
        patient_gender: gender,
      });
      if (res && res.formatted_description) {
        setSymptoms(res.formatted_description);
      }
    } catch (err) {
      console.error('AI assistant error:', err);
      setError(t('modal.error_ai'));
    } finally {
      setIsAiLoading(false);
    }
  };

  // Submit appointment request
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!patientName.trim()) {
      setError(t('modal.error_name'));
      return;
    }
    if (!phoneNo.trim()) {
      setError(t('modal.error_phone'));
      return;
    }
    if (!dob) {
      setError(t('modal.error_dob'));
      return;
    }
    if (!selectedSlot) {
      setError(t('modal.error_slot'));
      return;
    }
    if (!gdprConsent) {
      setError('You must consent to processing your health data according to GDPR Article 9.');
      return;
    }

    setError('');
    setIsSubmitting(true);

    try {
      const payload = {
        doctor_id: doctor.id,
        patient_id: userProfile?.profile_id || user?.profile_id || 1,
        booking_type: bookingType,
        patient_name: patientName.trim(),
        relationship: bookingType === 'FAMILY' ? relationship : null,
        phone_no: phoneNo.trim(),
        gender: gender,
        dob: dob,
        symptoms_description: sanitizeText(symptoms.trim()),
        start_time: selectedSlot.start_time,
        end_time: selectedSlot.end_time,
        gdpr_consent: gdprConsent,
      };

      await createAppointment(payload);
      setSuccess(true);
      if (onBookingSuccess) {
        onBookingSuccess();
      }
    } catch (err) {
      console.error('Booking failed:', err);
      const msg = err.response?.data?.detail || t('modal.error_booking_failed');
      setError(msg);
    } finally {
      setIsSubmitting(false);
    }
  };

  // Close on Escape
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  return (
    <div className="booking-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="booking-modal" role="dialog" aria-modal="true" aria-labelledby="booking-modal-title">
        {/* Header */}
        <div className="booking-modal__header">
          <div>
            <span className="booking-modal__tag">{t('modal.appointment_request')}</span>
            <h2 id="booking-modal-title" className="booking-modal__title">
              {t('modal.book_with_dr', { firstname: doctor.firstname, lastname: doctor.lastname })}
            </h2>
            <div className="booking-modal__slot-pill">
              <i className="bi bi-calendar3"></i>
              <span>{selectedDate}</span>
              <span className="booking-modal__slot-divider">•</span>
              <i className="bi bi-clock"></i>
              <span>{selectedSlot?.time_display}</span>
              <span className="booking-modal__slot-divider">•</span>
              <span className="booking-modal__slot-fee">€{Number(doctor.fees_euro).toFixed(0)}</span>
            </div>
          </div>
          <button className="booking-modal__close" onClick={onClose} aria-label={t('modal.close_modal')}>
            <i className="bi bi-x-lg"></i>
          </button>
        </div>

        {success ? (
          <div className="booking-modal__success">
            <div className="booking-modal__success-icon">
              <i className="bi bi-check-circle-fill"></i>
            </div>
            <h3>Appointment Confirmed!</h3>
            <p>
              {t('modal.request_sent_detail', { date: selectedDate, time: selectedSlot?.time_display, firstname: doctor.firstname, lastname: doctor.lastname })} <code>CONFIRMED</code>.
            </p>
            <p className="text-muted-custom">
              Your appointment is automatically confirmed and a calendar invite (.ics) has been emailed to you.
            </p>
            <button className="booking-modal__btn booking-modal__btn--primary" onClick={onClose}>
              {t('modal.done')}
            </button>
          </div>
        ) : (
          <form className="booking-modal__form" onSubmit={handleSubmit}>
            {/* Top Toggle */}
            <div className="booking-modal__toggle-group">
              <button
                type="button"
                className={`booking-modal__toggle-btn ${bookingType === 'SELF' ? 'booking-modal__toggle-btn--active' : ''}`}
                onClick={() => handleToggleBookingType('SELF')}
              >
                <i className="bi bi-person-fill"></i>
                <span>{t('modal.book_for_self')}</span>
              </button>
              <button
                type="button"
                className={`booking-modal__toggle-btn ${bookingType === 'FAMILY' ? 'booking-modal__toggle-btn--active' : ''}`}
                onClick={() => handleToggleBookingType('FAMILY')}
              >
                <i className="bi bi-people-fill"></i>
                <span>{t('modal.book_for_family')}</span>
              </button>
            </div>

            {error && (
              <div className="booking-modal__error">
                <i className="bi bi-exclamation-triangle-fill"></i>
                <span>{error}</span>
              </div>
            )}

            <div className="booking-modal__grid">
              {/* Patient Name */}
              <div className="booking-modal__field">
                <label className="booking-modal__label" htmlFor="booking-name">
                  {t('modal.patient_name')} <span className="text-danger">*</span>
                </label>
                <input
                  id="booking-name"
                  type="text"
                  className="booking-modal__input"
                  placeholder={t('modal.full_legal_name')}
                  value={patientName}
                  onChange={(e) => setPatientName(e.target.value)}
                  required
                />
              </div>

              {/* Relationship (Family Only) */}
              {bookingType === 'FAMILY' && (
                <div className="booking-modal__field">
                  <label className="booking-modal__label" htmlFor="booking-rel">
                    {t('modal.relationship')} <span className="text-danger">*</span>
                  </label>
                  <select
                    id="booking-rel"
                    className="booking-modal__select"
                    value={relationship}
                    onChange={(e) => setRelationship(e.target.value)}
                  >
                    {RELATIONSHIPS.map((rel) => (
                      <option key={rel} value={rel}>
                        {rel}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Phone */}
              <div className="booking-modal__field">
                <label className="booking-modal__label" htmlFor="booking-phone">
                  {t('modal.contact_phone')} <span className="text-danger">*</span>
                </label>
                <input
                  id="booking-phone"
                  type="tel"
                  className="booking-modal__input"
                  placeholder="+49-..."
                  value={phoneNo}
                  onChange={(e) => setPhoneNo(e.target.value)}
                  required
                />
              </div>

              {/* Gender */}
              <div className="booking-modal__field">
                <label className="booking-modal__label" htmlFor="booking-gender">
                  {t('modal.gender')} <span className="text-danger">*</span>
                </label>
                <select
                  id="booking-gender"
                  className="booking-modal__select"
                  value={gender}
                  onChange={(e) => setGender(e.target.value)}
                >
                  <option value="Male">{t('modal.gender_male')}</option>
                  <option value="Female">{t('modal.gender_female')}</option>
                  <option value="Other">{t('modal.gender_other')}</option>
                </select>
              </div>

              {/* DOB with auto-calculated Age */}
              <div className="booking-modal__field">
                <div className="booking-modal__label-row">
                  <label className="booking-modal__label" htmlFor="booking-dob">
                    {t('modal.dob')} <span className="text-danger">*</span>
                  </label>
                  {calculatedAge && (
                    <span className="booking-modal__age-badge">
                      <i className="bi bi-person-badge"></i> {t('modal.age')}: {calculatedAge}
                    </span>
                  )}
                </div>
                <input
                  id="booking-dob"
                  type="date"
                  className="booking-modal__input"
                  value={dob}
                  max={new Date().toISOString().split('T')[0]}
                  onChange={(e) => setDob(e.target.value)}
                  required
                />
              </div>
            </div>

            {/* Symptoms Description & AI Assistant */}
            <div className="booking-modal__field booking-modal__field--full">
              <div className="booking-modal__symptoms-header">
                <label className="booking-modal__label" htmlFor="booking-symptoms">
                  {t('modal.symptoms_title')}
                </label>
                <button
                  type="button"
                  className="booking-modal__ai-btn"
                  onClick={handleAiDescribe}
                  disabled={isAiLoading}
                  title={t('modal.ai_expand_title')}
                >
                  {isAiLoading ? (
                    <>
                      <span className="spinner-border spinner-border-sm" role="status"></span>
                      <span>{t('modal.ai_consulting')}</span>
                    </>
                  ) : (
                    <>
                      <i className="bi bi-stars"></i>
                      <span>{t('modal.ai_help')}</span>
                    </>
                  )}
                </button>
              </div>
              <textarea
                id="booking-symptoms"
                className="booking-modal__textarea"
                rows="4"
                placeholder={t('modal.symptoms_placeholder')}
                value={symptoms}
                onChange={(e) => setSymptoms(e.target.value)}
              ></textarea>
            </div>

            {/* GDPR Consent */}
            <div className="booking-modal__field booking-modal__field--full">
              <label className="booking-modal__checkbox-label">
                <input
                  type="checkbox"
                  checked={gdprConsent}
                  onChange={(e) => setGdprConsent(e.target.checked)}
                  required
                />
                <span>
                  I consent to Medora processing my appointment details strictly for scheduling and healthcare connectivity in accordance with GDPR Article 9 and the Privacy Policy. <span className="text-danger">*</span>
                </span>
              </label>
            </div>

            {/* Actions */}
            <div className="booking-modal__actions">
              <button type="button" className="booking-modal__btn booking-modal__btn--secondary" onClick={handleClear}>
                {t('modal.clear')}
              </button>
              <button
                type="submit"
                className="booking-modal__btn booking-modal__btn--primary"
                disabled={isSubmitting || !patientName.trim() || !phoneNo.trim() || !dob || !selectedSlot || !gdprConsent}
                title={!patientName.trim() || !phoneNo.trim() || !dob || !gdprConsent ? t('modal.fill_required') : t('modal.submit_request')}
              >
                {isSubmitting ? (
                  <>
                    <span className="spinner-border spinner-border-sm" role="status"></span>
                    <span>{t('modal.submitting')}</span>
                  </>
                ) : (
                  <>
                    <i className="bi bi-send-fill"></i>
                    <span>{t('modal.send_request')}</span>
                  </>
                )}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
