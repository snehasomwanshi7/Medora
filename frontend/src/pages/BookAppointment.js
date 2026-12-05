import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useTranslation } from '../i18n';
import { getDoctorDynamicSchedule, getDoctorReviews, getDoctorProfile } from '../api/doctorApi';
import BookingModal from '../components/BookingModal';
import InlineBookingFlow from '../components/InlineBookingFlow';
import './BookAppointment.css';

// Helper to generate a 7-day date strip starting from a given date
function generateDateStrip(baseDate) {
  const days = [];
  const start = new Date(baseDate);
  for (let i = 0; i < 7; i++) {
    const d = new Date(start);
    d.setDate(start.getDate() + i);
    days.push({
      dateStr: d.toISOString().split('T')[0],
      dayName: d.toLocaleDateString('en-US', { weekday: 'short' }),
      dayNumber: d.getDate(),
      monthName: d.toLocaleDateString('en-US', { month: 'short' }),
      isPast: d < new Date(new Date().setHours(0, 0, 0, 0)),
    });
  }
  return days;
}

export default function BookAppointment() {
  const { doctorId } = useParams();
  const navigate = useNavigate();
  const { t } = useTranslation();

  const [selectedDate, setSelectedDate] = useState(() => new Date().toISOString().split('T')[0]);
  const [baseDate, setBaseDate] = useState(() => new Date().toISOString().split('T')[0]);

  const [scheduleData, setScheduleData] = useState(null);
  const [doctorProfile, setDoctorProfile] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const [selectedSlot, setSelectedSlot] = useState(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [showInlineBooking, setShowInlineBooking] = useState(false);

  // Fetch doctor profile, reviews, and schedule
  const loadSchedule = useCallback(async (dateStr) => {
    setIsLoading(true);
    setError('');
    try {
      const [sched, prof, revs] = await Promise.all([
        getDoctorDynamicSchedule(doctorId, dateStr),
        getDoctorProfile(doctorId),
        getDoctorReviews(doctorId),
      ]);
      setScheduleData(sched);
      setDoctorProfile(prof);
      setReviews(revs || []);
    } catch (err) {
      console.error('Failed to load schedule:', err);
      setError(t('booking.error_load'));
    } finally {
      setIsLoading(false);
    }
  }, [doctorId, t]);

  useEffect(() => {
    loadSchedule(selectedDate);
  }, [selectedDate, loadSchedule]);

  const dateStrip = generateDateStrip(baseDate);

  const handlePrevWeek = () => {
    const d = new Date(baseDate);
    d.setDate(d.getDate() - 7);
    const newBase = d.toISOString().split('T')[0];
    setBaseDate(newBase);
    setSelectedDate(newBase);
  };

  const handleNextWeek = () => {
    const d = new Date(baseDate);
    d.setDate(d.getDate() + 7);
    const newBase = d.toISOString().split('T')[0];
    setBaseDate(newBase);
    setSelectedDate(newBase);
  };

  const handleSlotClick = (slot) => {
    if (!slot.is_available) return;

    const token = localStorage.getItem('df_token');
    const storedUser = localStorage.getItem('df_user');
    let user = null;
    try {
      if (storedUser) user = JSON.parse(storedUser);
    } catch (e) {}

    if (user && user.role && user.role !== 'PATIENT') {
      alert(t('booking.role_restricted', { role: user.role }));
      return;
    }

    if (!token || !user) {
      // Frictionless inline booking flow for unauthenticated guests
      setShowInlineBooking(true);
      return;
    }

    setSelectedSlot(slot);
    setIsModalOpen(true);
  };

  const handleBookingSuccess = () => {
    // Refresh slots after booking
    loadSchedule(selectedDate);
  };

  return (
    <div className="book-page">
      <div className="book-page__container">
        {/* Navigation Breadcrumb */}
        <div className="book-page__nav">
          <button className="book-page__back-btn" onClick={() => navigate('/')}>
            <i className="bi bi-arrow-left"></i>
            <span>{t('booking.back_to_doctors')}</span>
          </button>
        </div>

        {/* Doctor Summary Banner */}
        {doctorProfile && (
          <div className="book-page__doctor-card">
            <div className="book-page__avatar">
              <span>{doctorProfile.firstname[0]}{doctorProfile.lastname[0]}</span>
            </div>
            <div className="book-page__doctor-info">
              <div className="book-page__doctor-title-row">
                <h1 className="book-page__doctor-name">
                  Dr. {doctorProfile.firstname} {doctorProfile.lastname}
                </h1>
                <span className="book-page__badge">
                  <i className="bi bi-star-fill"></i> {doctorProfile.rating_avg ? doctorProfile.rating_avg.toFixed(1) : '4.9'} ({reviews.length} {t('booking.reviews')})
                </span>
              </div>
              <p className="book-page__spec">
                <i className="bi bi-clipboard2-pulse"></i>
                <strong>{doctorProfile.specialization}</strong> • {doctorProfile.degree}
              </p>
              <p className="book-page__hospital">
                <i className="bi bi-hospital"></i>
                {doctorProfile.hospital_address}
              </p>
              <div className="book-page__doctor-meta">
                <span><i className="bi bi-award"></i> {doctorProfile.experience_years} {t('booking.years_experience')}</span>
                <span><i className="bi bi-cash-stack"></i> {t('booking.consultation')}: <strong>€{Number(doctorProfile.fees_euro).toFixed(0)}</strong></span>
              </div>
            </div>
          </div>
        )}

        {/* Calendar Section */}
        <div className="book-page__calendar-section">
          <div className="book-page__section-header">
            <div>
              <h2 className="book-page__section-title">{t('booking.select_date_time')}</h2>
              <p className="book-page__section-subtitle">
                {t('booking.slots_subtitle')}
              </p>
            </div>

            {/* Week navigation controls */}
            <div className="book-page__week-controls">
              <button className="book-page__week-btn" onClick={handlePrevWeek} title={t('booking.previous_week')}>
                <i className="bi bi-chevron-left"></i>
              </button>
              <button
                className="book-page__today-btn"
                onClick={() => {
                  const todayStr = new Date().toISOString().split('T')[0];
                  setBaseDate(todayStr);
                  setSelectedDate(todayStr);
                }}
              >
                {t('booking.today')}
              </button>
              <button className="book-page__week-btn" onClick={handleNextWeek} title={t('booking.next_week')}>
                <i className="bi bi-chevron-right"></i>
              </button>
            </div>
          </div>

          {/* Date Picker Strip */}
          <div className="book-page__date-strip">
            {dateStrip.map((item) => {
              const isSelected = item.dateStr === selectedDate;
              return (
                <button
                  key={item.dateStr}
                  className={`book-page__date-btn ${isSelected ? 'book-page__date-btn--active' : ''} ${item.isPast ? 'book-page__date-btn--past' : ''}`}
                  onClick={() => setSelectedDate(item.dateStr)}
                >
                  <span className="book-page__date-day">{item.dayName}</span>
                  <span className="book-page__date-num">{item.dayNumber}</span>
                  <span className="book-page__date-month">{item.monthName}</span>
                </button>
              );
            })}
          </div>

          {/* Slots View */}
          {isLoading ? (
            <div className="book-page__loading">
              <div className="spinner-border text-primary" role="status"></div>
              <p>{t('booking.loading', { date: selectedDate })}</p>
            </div>
          ) : error ? (
            <div className="book-page__error">
              <i className="bi bi-exclamation-triangle-fill"></i>
              <span>{error}</span>
            </div>
          ) : !scheduleData?.is_working_day || scheduleData?.is_holiday ? (
            <div className="book-page__closed-state">
              <div className="book-page__closed-icon">
                <i className="bi bi-calendar-x"></i>
              </div>
              <h3>{t('booking.doctor_unavailable', { day: scheduleData?.day_name, date: selectedDate })}</h3>
              <p>
                {scheduleData?.is_holiday
                  ? t('booking.holiday_reason', { reason: scheduleData.holiday_reason || t('booking.holiday_default') })
                  : t('booking.no_practice_day', { name: doctorProfile?.lastname || '', day: scheduleData?.day_name, days: scheduleData?.working_days?.join(', ') })}
              </p>
              <p className="text-muted-custom">{t('booking.select_another_date')}</p>
            </div>
          ) : (
            <div className="book-page__slots-container">
              {/* Morning Shift */}
              <div className="book-page__shift-block">
                <div className="book-page__shift-header">
                  <i className="bi bi-sunrise-fill text-warning"></i>
                  <h3>{t('booking.morning_slots')}</h3>
                  <span className="book-page__shift-badge">
                    {scheduleData.morning_slots.filter((s) => s.is_available).length} {t('booking.available')}
                  </span>
                </div>

                {scheduleData.morning_slots.length === 0 ? (
                  <p className="book-page__no-slots">{t('booking.no_morning_slots')}</p>
                ) : (
                  <div className="book-page__slots-grid">
                    {scheduleData.morning_slots.map((slot) => (
                      <button
                        key={slot.slot_id}
                        className={`book-page__slot-btn ${slot.is_available ? 'book-page__slot-btn--available' : 'book-page__slot-btn--disabled'}`}
                        disabled={!slot.is_available}
                        onClick={() => handleSlotClick(slot)}
                        title={slot.reason || t('booking.click_to_book')}
                      >
                        <i className={`bi ${slot.is_available ? 'bi-clock' : slot.status === 'BREAK' ? 'bi-cup-hot' : 'bi-lock-fill'}`}></i>
                        <span>{slot.time_display.split(' - ')[0]}</span>
                        {slot.status !== 'AVAILABLE' && (
                          <span className="book-page__slot-tag">{slot.status}</span>
                        )}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* Evening Shift */}
              <div className="book-page__shift-block">
                <div className="book-page__shift-header">
                  <i className="bi bi-sunset-fill text-primary"></i>
                  <h3>{t('booking.evening_slots')}</h3>
                  <span className="book-page__shift-badge">
                    {scheduleData.evening_slots.filter((s) => s.is_available).length} {t('booking.available')}
                  </span>
                </div>

                {scheduleData.evening_slots.length === 0 ? (
                  <p className="book-page__no-slots">{t('booking.no_evening_slots')}</p>
                ) : (
                  <div className="book-page__slots-grid">
                    {scheduleData.evening_slots.map((slot) => (
                      <button
                        key={slot.slot_id}
                        className={`book-page__slot-btn ${slot.is_available ? 'book-page__slot-btn--available' : 'book-page__slot-btn--disabled'}`}
                        disabled={!slot.is_available}
                        onClick={() => handleSlotClick(slot)}
                        title={slot.reason || t('booking.click_to_book')}
                      >
                        <i className={`bi ${slot.is_available ? 'bi-clock' : slot.status === 'BREAK' ? 'bi-cup-hot' : 'bi-lock-fill'}`}></i>
                        <span>{slot.time_display.split(' - ')[0]}</span>
                        {slot.status !== 'AVAILABLE' && (
                          <span className="book-page__slot-tag">{slot.status}</span>
                        )}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Doctor Details & Reviews Section */}
        {doctorProfile && (
          <div className="book-page__details-grid">
            <div className="book-page__info-card">
              <h3><i className="bi bi-mortarboard-fill"></i> {t('booking.qualifications_title')}</h3>
              <p><strong>{t('booking.education')}:</strong> {doctorProfile.qualifications}</p>
              <p><strong>{t('booking.experience')}:</strong> {doctorProfile.experience_details}</p>
              <p><strong>{t('booking.clinic_facilities')}:</strong> {doctorProfile.clinic_or_hospital_details}</p>
            </div>

            <div className="book-page__info-card">
              <h3><i className="bi bi-chat-square-quote-fill"></i> {t('booking.patient_reviews')} ({reviews.length})</h3>
              {reviews.length === 0 ? (
                <p className="text-muted-custom">{t('booking.no_reviews')}</p>
              ) : (
                <div className="book-page__reviews-list">
                  {reviews.slice(0, 3).map((r) => (
                    <div key={r.id} className="book-page__review-item">
                      <div className="book-page__review-header">
                        <strong>{r.patient_name}</strong>
                        <span className="book-page__stars">
                          {[...Array(r.rating)].map((_, i) => (
                            <i key={i} className="bi bi-star-fill"></i>
                          ))}
                        </span>
                      </div>
                      <p className="book-page__review-text">"{r.review_text}"</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Booking Modal (for logged-in patients) */}
      {isModalOpen && doctorProfile && selectedSlot && (
        <BookingModal
          doctor={doctorProfile}
          selectedSlot={selectedSlot}
          selectedDate={selectedDate}
          onClose={() => setIsModalOpen(false)}
          onBookingSuccess={handleBookingSuccess}
        />
      )}

      {/* Frictionless Inline Booking Drawer (for unauthenticated guests) */}
      {showInlineBooking && doctorProfile && (
        <InlineBookingFlow
          doctor={{ ...doctorProfile, id: doctorId }}
          onClose={() => setShowInlineBooking(false)}
          onSuccess={() => {
            setShowInlineBooking(false);
            loadSchedule(selectedDate);
          }}
        />
      )}
    </div>
  );
}
