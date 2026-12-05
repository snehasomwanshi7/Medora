import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from '../i18n';
import DirectionsModal from './DirectionsModal';
import InlineBookingFlow from './InlineBookingFlow';
import './DoctorCard.css';

/**
 * Individual doctor result card.
 */
export default function DoctorCard({ doctor }) {
  const navigate = useNavigate();
  const { t } = useTranslation();
  const [showDirections, setShowDirections] = useState(false);
  const [bookingMode, setBookingMode] = useState(null); // 'manual' | 'instant' | null

  const fullName = `Dr. ${doctor.firstname} ${doctor.lastname}`;
  const initials = `${doctor.firstname[0]}${doctor.lastname[0]}`;

  const handleBook = () => {
    const storedUser = localStorage.getItem('df_user');
    let user = null;
    try {
      if (storedUser) user = JSON.parse(storedUser);
    } catch (e) {}

    // Logged in as Doctor or Admin -> Restriction notice
    if (user && user.role && user.role !== 'PATIENT') {
      alert(`Appointment booking is strictly restricted to Patient accounts. You are currently logged in as ${user.role}.`);
      return;
    }

    // Frictionless inline booking flow — unauthenticated guests and patients can book directly
    setBookingMode('manual');
  };

  const handleInstantBook = () => {
    const storedUser = localStorage.getItem('df_user');
    let user = null;
    try {
      if (storedUser) user = JSON.parse(storedUser);
    } catch (e) {}

    // Logged in as Doctor or Admin -> Restriction notice
    if (user && user.role && user.role !== 'PATIENT') {
      alert(`Appointment booking is strictly restricted to Patient accounts. You are currently logged in as ${user.role}.`);
      return;
    }

    // Trigger Instant Booking flow (bypasses manual slot selection)
    setBookingMode('instant');
  };

  // Determine available today
  const today = new Date().toISOString().slice(0, 10);
  const slotsToday = (doctor.available_slots || []).filter((s) =>
    s.startsWith(today)
  );
  const isAvailableToday = slotsToday.length > 0;

  return (
    <>
      <article className="doctor-card" id={`doctor-card-${doctor.id}`}>
        {/* Avatar */}
        <div className="doctor-card__avatar">
          <span className="doctor-card__initials">{initials}</span>
        </div>

        {/* Info */}
        <div className="doctor-card__info">
          <div className="doctor-card__header">
            <h2 className="doctor-card__name">{fullName}</h2>
            {isAvailableToday ? (
              <span className="doctor-card__badge doctor-card__badge--available">
                <i className="bi bi-circle-fill"></i> {t('available_today')}
              </span>
            ) : (
              <span className="doctor-card__badge doctor-card__badge--unavailable">
                <i className="bi bi-circle-fill"></i> Unavailable
              </span>
            )}
            <span className="doctor-card__rating">
              <i className="bi bi-star-fill"></i>
              <span>{doctor.rating_avg ? doctor.rating_avg.toFixed(1) : '4.9'}</span>
            </span>
          </div>

          <p className="doctor-card__specialization">
            <i className="bi bi-clipboard2-pulse"></i>
            {doctor.specialization}
            <span className="doctor-card__degree">• {doctor.degree}</span>
          </p>

          <p className="doctor-card__hospital">
            <i className="bi bi-hospital"></i>
            <span>{doctor.hospital_address}</span>
            <button
              className="doctor-card__directions-btn"
              onClick={() => setShowDirections(true)}
              aria-label={`Get directions to ${doctor.hospital_address}`}
              title="Get Directions"
            >
              <i className="bi bi-sign-turn-right-fill"></i>
            </button>
          </p>

          <div className="doctor-card__meta">
            <span className="doctor-card__experience">
              <i className="bi bi-award"></i>
              {doctor.experience_years} {t('years_exp')}
            </span>
            {slotsToday.length > 0 && (
              <span className="doctor-card__slots">
                <i className="bi bi-clock"></i>
                {slotsToday.length} slot{slotsToday.length > 1 ? 's' : ''} today
              </span>
            )}
          </div>
        </div>

        {/* Price & Book Actions */}
        <div className="doctor-card__action">
          <div className="doctor-card__fees">
            <span className="doctor-card__fees-label">{t('consultation_fee')}</span>
            <span className="doctor-card__fees-value">€{Number(doctor.fees_euro).toFixed(0)}</span>
          </div>
          <div className="doctor-card__btn-group">
            <button
              id={`instant-book-btn-${doctor.id}`}
              className="doctor-card__instant-book-btn"
              onClick={handleInstantBook}
              title={`Instant Book nearest available slot today with ${fullName}`}
            >
              <i className="bi bi-lightning-fill"></i>
              <span>Instant Book</span>
            </button>
            <button
              id={`book-btn-${doctor.id}`}
              className="doctor-card__book-btn"
              onClick={handleBook}
              title={`Book appointment with ${fullName}`}
            >
              <i className="bi bi-calendar-plus"></i>
              <span>{t('book')}</span>
            </button>
          </div>
        </div>
      </article>

      {/* Directions Modal */}
      {showDirections && (
        <DirectionsModal
          destination={doctor.hospital_address}
          doctorName={fullName}
          onClose={() => setShowDirections(false)}
        />
      )}

      {/* Frictionless Inline Booking Drawer (Standard or Instant) */}
      {bookingMode && (
        <InlineBookingFlow
          doctor={doctor}
          isInstantBook={bookingMode === 'instant'}
          onClose={() => setBookingMode(null)}
          onSuccess={(appointment) => {
            // Can optionally navigate to patient dashboard or show confirmed state
          }}
        />
      )}
    </>
  );
}
