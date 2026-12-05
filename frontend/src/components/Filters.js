import React, { useState, useEffect, useRef } from 'react';
import './Filters.css';

const SPECIALIZATIONS = [
  'Pediatrics',
  'Cardiology',
  'Dermatology',
  'Orthopedics',
  'General Practice',
  'Neurology',
  'Ophthalmology',
  'ENT',
  'Gynecology',
];

const FEE_PRESETS = [
  { label: 'Any', min: '', max: '' },
  { label: 'Up to €50', min: '', max: '50' },
  { label: 'Up to €80', min: '', max: '80' },
  { label: 'Up to €120', min: '', max: '120' },
];

const RATING_PRESETS = [
  { label: 'All Ratings', value: '' },
  { label: '4.5+ Stars', value: '4.5' },
  { label: '4.0+ Stars', value: '4.0' },
  { label: '3.0+ Stars', value: '3.0' },
];

const EXPERIENCE_PRESETS = [
  { label: 'Any Experience', value: '' },
  { label: '5+ Years', value: '5' },
  { label: '10+ Years', value: '10' },
  { label: '15+ Years', value: '15' },
];

/**
 * Progressive Filter Strip rendered directly beneath the Unified Search Capsule
 * after search results appear, plus an optional More Filters slide-over drawer.
 */
export default function Filters({ filters, onFilterChange, onClearFilters }) {
  const [openPopover, setOpenPopover] = useState(null); // 'date' | 'fee' | 'rating' | 'experience' | null
  const [drawerOpen, setDrawerOpen] = useState(false);
  const stripRef = useRef(null);

  const todayISO = new Date().toISOString().split('T')[0];
  const isTodayActive = Boolean(filters.available_today || filters.date === todayISO);

  useEffect(() => {
    const onOutside = (e) => {
      if (stripRef.current && !stripRef.current.contains(e.target)) {
        setOpenPopover(null);
      }
    };
    const onEsc = (e) => {
      if (e.key === 'Escape') {
        setOpenPopover(null);
        setDrawerOpen(false);
      }
    };
    document.addEventListener('mousedown', onOutside);
    document.addEventListener('keydown', onEsc);
    return () => {
      document.removeEventListener('mousedown', onOutside);
      document.removeEventListener('keydown', onEsc);
    };
  }, []);

  const updateFilter = (patch) => {
    onFilterChange({ ...filters, ...patch });
  };

  const handleAvailableToday = () => {
    setOpenPopover(null);
    if (isTodayActive) {
      updateFilter({ date: '', available_today: false });
    } else {
      updateFilter({ date: todayISO, available_today: true });
    }
  };

  const handleDateChange = (e) => {
    const newDate = e.target.value;
    updateFilter({
      date: newDate,
      available_today: newDate === todayISO,
    });
    setOpenPopover(null);
  };

  const feeLabel = filters.max_fee
    ? `Up to €${filters.max_fee}`
    : filters.min_fee
    ? `From €${filters.min_fee}`
    : 'Fee (€)';

  const ratingLabel = filters.min_rating ? `Rating ${filters.min_rating}+` : 'Rating 4.5+';
  const expLabel = filters.min_experience ? `${filters.min_experience}+ yrs` : 'Experience';
  const dateLabel = filters.date
    ? new Date(`${filters.date}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })
    : 'Date';

  const hasActiveFilters = Boolean(
    filters.specialization ||
      filters.date ||
      filters.available_today ||
      filters.pincode ||
      (filters.min_fee !== undefined && filters.min_fee !== '') ||
      (filters.max_fee !== undefined && filters.max_fee !== '') ||
      (filters.min_rating !== undefined && filters.min_rating !== '') ||
      (filters.min_experience !== undefined && filters.min_experience !== '')
  );

  const handleResetAll = () => {
    setOpenPopover(null);
    setDrawerOpen(false);
    if (onClearFilters) {
      onClearFilters();
    } else {
      onFilterChange({
        pincode: '',
        specialization: '',
        available_today: false,
        date: '',
        min_fee: '',
        max_fee: '',
        min_rating: '',
        min_experience: '',
      });
    }
  };

  return (
    <>
      <section className="filters-section" id="filters-section" ref={stripRef} aria-label="Search filters">
        <div className="filters-pill-strip">
          {/* 1. Available Today toggle pill */}
          <button
            type="button"
            id="quick-available-today-btn"
            className={`filter-pill${isTodayActive ? ' filter-pill--active' : ''}`}
            onClick={handleAvailableToday}
            aria-pressed={isTodayActive}
          >
            {isTodayActive && <i className="bi bi-check-lg" aria-hidden="true"></i>}
            <span>Available Today</span>
          </button>

          {/* 2. Date pill popover */}
          <div className="filter-pill-dropdown" id="filter-date-group">
            <button
              type="button"
              id="filter-date-pill"
              className={`filter-pill${filters.date ? ' filter-pill--selected' : ''}`}
              onClick={() => setOpenPopover((p) => (p === 'date' ? null : 'date'))}
              aria-expanded={openPopover === 'date'}
            >
              <i className="bi bi-calendar3" aria-hidden="true"></i>
              <span>{dateLabel}</span>
              <i className="bi bi-chevron-down filter-pill__caret" aria-hidden="true"></i>
            </button>
            {openPopover === 'date' && (
              <div className="filter-popover" role="dialog" aria-label="Select date">
                <label className="filter-popover__title" htmlFor="filter-date-picker">
                  Select Availability Date
                </label>
                <input
                  type="date"
                  id="filter-date-picker"
                  className="filter-popover__date-input"
                  value={filters.date || ''}
                  min={todayISO}
                  onChange={handleDateChange}
                />
                {filters.date && (
                  <button
                    type="button"
                    className="filter-popover__clear"
                    onClick={() => {
                      updateFilter({ date: '', available_today: false });
                      setOpenPopover(null);
                    }}
                  >
                    Clear date
                  </button>
                )}
              </div>
            )}
          </div>

          {/* 3. Fee (€) pill dropdown */}
          <div className="filter-pill-dropdown" id="filter-fee-group">
            <button
              type="button"
              id="filter-fee-pill"
              className={`filter-pill${filters.max_fee || filters.min_fee ? ' filter-pill--selected' : ''}`}
              onClick={() => setOpenPopover((p) => (p === 'fee' ? null : 'fee'))}
              aria-expanded={openPopover === 'fee'}
            >
              <span>{feeLabel}</span>
              <i className="bi bi-chevron-down filter-pill__caret" aria-hidden="true"></i>
            </button>
            {openPopover === 'fee' && (
              <div className="filter-popover filter-popover--menu" role="menu">
                {FEE_PRESETS.map((preset) => {
                  const isActive = (filters.max_fee || '') === preset.max && (filters.min_fee || '') === preset.min;
                  return (
                    <button
                      key={preset.label}
                      type="button"
                      className={`filter-popover__option${isActive ? ' filter-popover__option--active' : ''}`}
                      onClick={() => {
                        updateFilter({ min_fee: preset.min, max_fee: preset.max });
                        setOpenPopover(null);
                      }}
                    >
                      <span>{preset.label}</span>
                      {isActive && <i className="bi bi-check-lg"></i>}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* 4. Rating 4.5+ pill dropdown */}
          <div className="filter-pill-dropdown" id="filter-rating-group">
            <button
              type="button"
              id="filter-rating-pill"
              className={`filter-pill${filters.min_rating ? ' filter-pill--selected' : ''}`}
              onClick={() => setOpenPopover((p) => (p === 'rating' ? null : 'rating'))}
              aria-expanded={openPopover === 'rating'}
            >
              <i className="bi bi-star-fill text-warning" aria-hidden="true"></i>
              <span>{ratingLabel}</span>
              <i className="bi bi-chevron-down filter-pill__caret" aria-hidden="true"></i>
            </button>
            {openPopover === 'rating' && (
              <div className="filter-popover filter-popover--menu" role="menu">
                {RATING_PRESETS.map((preset) => {
                  const isActive = String(filters.min_rating || '') === preset.value;
                  return (
                    <button
                      key={preset.label}
                      type="button"
                      className={`filter-popover__option${isActive ? ' filter-popover__option--active' : ''}`}
                      onClick={() => {
                        updateFilter({ min_rating: preset.value });
                        setOpenPopover(null);
                      }}
                    >
                      <span>{preset.label}</span>
                      {isActive && <i className="bi bi-check-lg"></i>}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* 5. Experience pill dropdown */}
          <div className="filter-pill-dropdown" id="filter-experience-group">
            <button
              type="button"
              id="filter-experience-pill"
              className={`filter-pill${filters.min_experience ? ' filter-pill--selected' : ''}`}
              onClick={() => setOpenPopover((p) => (p === 'experience' ? null : 'experience'))}
              aria-expanded={openPopover === 'experience'}
            >
              <span>{expLabel}</span>
              <i className="bi bi-chevron-down filter-pill__caret" aria-hidden="true"></i>
            </button>
            {openPopover === 'experience' && (
              <div className="filter-popover filter-popover--menu" role="menu">
                {EXPERIENCE_PRESETS.map((preset) => {
                  const isActive = String(filters.min_experience || '') === preset.value;
                  return (
                    <button
                      key={preset.label}
                      type="button"
                      className={`filter-popover__option${isActive ? ' filter-popover__option--active' : ''}`}
                      onClick={() => {
                        updateFilter({ min_experience: preset.value });
                        setOpenPopover(null);
                      }}
                    >
                      <span>{preset.label}</span>
                      {isActive && <i className="bi bi-check-lg"></i>}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* 6. More Filters slide-over drawer trigger */}
          <button
            type="button"
            id="more-filters-btn"
            className={`filter-pill${filters.specialization ? ' filter-pill--selected' : ''}`}
            onClick={() => {
              setOpenPopover(null);
              setDrawerOpen(true);
            }}
          >
            <i className="bi bi-sliders2" aria-hidden="true"></i>
            <span>More Filters</span>
          </button>

          {hasActiveFilters && (
            <button
              type="button"
              id="clear-filters-btn"
              className="filter-pill filter-pill--reset"
              onClick={handleResetAll}
            >
              <i className="bi bi-x-circle" aria-hidden="true"></i>
              <span>Clear</span>
            </button>
          )}
        </div>
      </section>

      {/* Slide-Over More Filters Drawer */}
      {drawerOpen && (
        <div
          className="filters-drawer-backdrop"
          id="more-filters-drawer"
          role="dialog"
          aria-modal="true"
          aria-label="More Filters"
          onClick={(e) => {
            if (e.target === e.currentTarget) setDrawerOpen(false);
          }}
        >
          <aside className="filters-drawer">
            <div className="filters-drawer__header">
              <h3>All Search Filters</h3>
              <button
                type="button"
                className="filters-drawer__close"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close filters drawer"
              >
                <i className="bi bi-x-lg"></i>
              </button>
            </div>

            <div className="filters-drawer__body">
              <div className="filters-drawer__field">
                <label htmlFor="filter-specialization">Medical Specialization</label>
                <select
                  id="filter-specialization"
                  value={filters.specialization || ''}
                  onChange={(e) => updateFilter({ specialization: e.target.value })}
                >
                  <option value="">All Specializations</option>
                  {SPECIALIZATIONS.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>

              <div className="filters-drawer__field">
                <label>Consultation Fee Range (€)</label>
                <div className="filters-drawer__row">
                  <input
                    type="number"
                    id="filter-min-fee"
                    placeholder="Min €"
                    min="0"
                    step="5"
                    value={filters.min_fee ?? ''}
                    onChange={(e) => updateFilter({ min_fee: e.target.value })}
                  />
                  <span>to</span>
                  <input
                    type="number"
                    id="filter-max-fee"
                    placeholder="Max €"
                    min="0"
                    step="5"
                    value={filters.max_fee ?? ''}
                    onChange={(e) => updateFilter({ max_fee: e.target.value })}
                  />
                </div>
              </div>

              <div className="filters-drawer__field">
                <label htmlFor="filter-min-rating">Minimum Rating</label>
                <select
                  id="filter-min-rating"
                  value={filters.min_rating ?? ''}
                  onChange={(e) => updateFilter({ min_rating: e.target.value })}
                >
                  {RATING_PRESETS.map((r) => (
                    <option key={r.label} value={r.value}>
                      {r.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="filters-drawer__field">
                <label htmlFor="filter-min-experience">Years of Experience</label>
                <select
                  id="filter-min-experience"
                  value={filters.min_experience ?? ''}
                  onChange={(e) => updateFilter({ min_experience: e.target.value })}
                >
                  {EXPERIENCE_PRESETS.map((exp) => (
                    <option key={exp.label} value={exp.value}>
                      {exp.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="filters-drawer__footer">
              <button
                type="button"
                className="filters-drawer__reset-btn"
                onClick={handleResetAll}
              >
                Reset All
              </button>
              <button
                type="button"
                className="filters-drawer__apply-btn"
                onClick={() => setDrawerOpen(false)}
              >
                Show Results
              </button>
            </div>
          </aside>
        </div>
      )}
    </>
  );
}
