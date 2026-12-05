import React from 'react';
import './SpecialtyCards.css';

const SPECIALTY_ITEMS = [
  {
    id: 'gp',
    label: 'General Practitioner',
    subtitle: 'Primary & family medicine',
    icon: 'bi-heart-pulse',
    specialization: 'General Practice',
    query: '',
  },
  {
    id: 'dentist',
    label: 'Dentist',
    subtitle: 'Oral care & checkups',
    icon: 'bi-emoji-smile',
    specialization: '',
    query: 'Dentist',
  },
  {
    id: 'dermatology',
    label: 'Dermatologist',
    subtitle: 'Skin, hair & allergies',
    icon: 'bi-droplet',
    specialization: 'Dermatology',
    query: '',
  },
  {
    id: 'cardiology',
    label: 'Cardiologist',
    subtitle: 'Heart & vascular health',
    icon: 'bi-activity',
    specialization: 'Cardiology',
    query: '',
  },
  {
    id: 'pediatrics',
    label: 'Pediatrician',
    subtitle: 'Infants, children & teens',
    icon: 'bi-balloon-heart',
    specialization: 'Pediatrics',
    query: '',
  },
  {
    id: 'gynecology',
    label: 'Gynecologist',
    subtitle: 'Women’s health & care',
    icon: 'bi-gender-female',
    specialization: 'Gynecology',
    query: '',
  },
  {
    id: 'orthopedics',
    label: 'Orthopedist',
    subtitle: 'Bones, joints & sports care',
    icon: 'bi-bandaid',
    specialization: 'Orthopedics',
    query: '',
  },
  {
    id: 'neurology',
    label: 'Neurologist',
    subtitle: 'Brain, spine & nerves',
    icon: 'bi-lightning-charge',
    specialization: 'Neurology',
    query: '',
  },
];

/**
 * Clickable Specialty Discovery Cards replacing the passive empty state.
 */
export default function SpecialtyCards({ onSelectSpecialty }) {
  return (
    <section className="specialty-cards" id="specialty-cards" aria-label="Browse by specialty">
      <div className="specialty-cards__header">
        <h2 className="specialty-cards__title">Browse by Medical Specialty</h2>
        <p className="specialty-cards__subtitle">
          Select a specialty to explore verified specialists and real-time appointment slots
        </p>
      </div>

      <div className="specialty-cards__grid">
        {SPECIALTY_ITEMS.map((item) => (
          <button
            key={item.id}
            type="button"
            id={`specialty-card-${item.id}`}
            className="specialty-card"
            onClick={() => onSelectSpecialty(item)}
          >
            <span className="specialty-card__icon-wrap">
              <i className={`bi ${item.icon}`} aria-hidden="true"></i>
            </span>
            <span className="specialty-card__content">
              <span className="specialty-card__label">{item.label}</span>
              <span className="specialty-card__sub">{item.subtitle}</span>
            </span>
            <i className="bi bi-arrow-right specialty-card__arrow" aria-hidden="true"></i>
          </button>
        ))}
      </div>
    </section>
  );
}
