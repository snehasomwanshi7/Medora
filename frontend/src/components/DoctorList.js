import React from 'react';
import DoctorCard from './DoctorCard';
import EmptyState from './EmptyState';
import SpecialtyCards from './SpecialtyCards';
import './DoctorList.css';

/**
 * Renders Specialty Discovery Cards before search, and DoctorCards / empty reset after search.
 */
export default function DoctorList({
  doctors,
  isLoading,
  hasSearched,
  total,
  onSelectSpecialty,
  onClearFilters,
}) {
  if (isLoading) {
    return (
      <section className="doctor-list" id="doctor-list">
        <div className="doctor-list__loading">
          <div className="doctor-list__spinner">
            <div className="spinner-border text-primary" role="status">
              <span className="visually-hidden">Loading...</span>
            </div>
          </div>
          <p className="doctor-list__loading-text">Searching for the best doctors...</p>
        </div>
      </section>
    );
  }

  if (!hasSearched) {
    return <SpecialtyCards onSelectSpecialty={onSelectSpecialty} />;
  }

  if (doctors.length === 0) {
    return (
      <section className="doctor-list" id="doctor-list">
        <EmptyState
          title="No Doctors Found"
          description="We couldn't find any doctors matching your current filters. Try adjusting your location, specialty, or fee range."
          icon="bi-search-heart"
          actionButton={
            onClearFilters
              ? { label: 'Reset All Filters', onClick: onClearFilters, icon: 'bi-arrow-counterclockwise' }
              : null
          }
        />
      </section>
    );
  }

  return (
    <section className="doctor-list" id="doctor-list">
      <div className="doctor-list__header">
        <p className="doctor-list__count">
          <i className="bi bi-people-fill"></i>
          <strong>{total}</strong> doctor{total !== 1 ? 's' : ''} found
        </p>
      </div>
      <div className="doctor-list__items">
        {doctors.map((doc) => (
          <DoctorCard key={doc.id} doctor={doc} />
        ))}
      </div>
    </section>
  );
}
