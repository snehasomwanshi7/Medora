import React, { useState, useCallback } from 'react';
import { Routes, Route } from 'react-router-dom';
import Header from './components/Header';
import SearchBar from './components/SearchBar';
import Filters from './components/Filters';
import DoctorList from './components/DoctorList';
import Pagination from './components/Pagination';
import BookAppointment from './pages/BookAppointment';
import DoctorDashboard from './pages/DoctorDashboard';
import PatientDashboard from './pages/PatientDashboard';
import AdminDashboard from './pages/AdminDashboard';
import Login from './pages/Login';
import Register from './pages/Register';
import Onboarding from './pages/Onboarding';
import ProfileEdit from './pages/ProfileEdit';
import Unauthorized from './pages/Unauthorized';
import ProtectedRoute from './components/ProtectedRoute';
import { AuthProvider } from './context/AuthContext';
import { searchDoctors } from './api/doctorApi';
import AdBanner from './components/AdBanner';
import CookieConsent from './components/CookieConsent';
import ClinicMapModal from './components/ClinicMapModal';
import './App.css';

/**
 * Main Home Search View (Public Discovery)
 */
function HomeView() {
  const [doctors, setDoctors] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [isLoading, setIsLoading] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [error, setError] = useState(null);
  const [userCoords, setUserCoords] = useState(null);
  const [isMapOpen, setIsMapOpen] = useState(false);

  // Search & filter state
  const [searchQuery, setSearchQuery] = useState('');
  const [filters, setFilters] = useState({
    pincode: '',
    specialization: '',
    available_today: false,
    date: '',
    min_fee: '',
    max_fee: '',
    min_rating: '',
    min_experience: '',
  });

  const performSearch = useCallback(async (query, currentFilters, currentPage) => {
    setIsLoading(true);
    setError(null);
    try {
      const params = { page: currentPage };

      if (query && query.trim()) {
        params.q = query.trim();
      }
      if (currentFilters.pincode && currentFilters.pincode.trim()) {
        params.pincode = currentFilters.pincode.trim();
      }
      if (currentFilters.specialization) {
        params.specialization = currentFilters.specialization;
      }
      if (currentFilters.available_today) {
        params.available_today = true;
      }
      if (currentFilters.date && currentFilters.date.trim()) {
        params.date = currentFilters.date.trim();
      }
      if (currentFilters.min_fee !== undefined && currentFilters.min_fee !== '') {
        params.min_fee = currentFilters.min_fee;
      }
      if (currentFilters.max_fee !== undefined && currentFilters.max_fee !== '') {
        params.max_fee = currentFilters.max_fee;
      }
      if (currentFilters.min_rating !== undefined && currentFilters.min_rating !== '') {
        params.min_rating = currentFilters.min_rating;
      }
      if (currentFilters.min_experience !== undefined && currentFilters.min_experience !== '') {
        params.min_experience = currentFilters.min_experience;
      }

      const data = await searchDoctors(params);
      setDoctors(data.doctors || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || 1);
      setPage(data.page || 1);
      setHasSearched(true);
    } catch (err) {
      console.error('Search failed:', err);
      setError('Failed to search doctors. Please check your connection and try again.');
      setDoctors([]);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const handleSearch = useCallback((query, location, date, availableToday) => {
    let q = typeof query === 'string' ? query : '';
    let loc = location;
    let d = date;
    let avToday = availableToday;

    if (query && typeof query === 'object') {
      q = query.q || query.query || '';
      loc = query.location;
      d = query.date;
      avToday = query.available_today;
    }

    setSearchQuery(q);
    setFilters((prev) => {
      const updated = {
        ...prev,
        pincode: loc !== undefined ? (loc || '') : prev.pincode,
        date: d !== undefined ? (d || '') : prev.date,
        available_today: avToday !== undefined ? !!avToday : prev.available_today,
      };
      performSearch(q, updated, 1);
      return updated;
    });
    setPage(1);
  }, [performSearch]);

  const handleFilterChange = useCallback((newFilters) => {
    setFilters(newFilters);
    setPage(1);
    performSearch(searchQuery, newFilters, 1);
  }, [searchQuery, performSearch]);

  const handleClearFilters = useCallback(() => {
    // 1. Reset search state variables to default/empty values
    setSearchQuery('');
    const resetFilters = {
      pincode: '',          // location set to ""
      specialization: '',   // specialization set to ""
      available_today: false,
      date: '',             // selectedDate set to ""
      min_fee: '',
      max_fee: '',
      min_rating: '',
      min_experience: '',
    };
    setFilters(resetFilters);
    setPage(1);

    // 2. Automatically trigger search with no query parameters
    performSearch('', resetFilters, 1);
  }, [performSearch]);

  const handleSelectSpecialty = useCallback(
    (item) => {
      const nextQuery = item.query || '';
      const nextSpec = item.specialization || '';
      setSearchQuery(nextQuery);
      setFilters((prev) => {
        const updated = {
          ...prev,
          specialization: nextSpec,
        };
        performSearch(nextQuery, updated, 1);
        return updated;
      });
      setPage(1);
    },
    [performSearch]
  );

  const handlePageChange = useCallback((newPage) => {
    setPage(newPage);
    performSearch(searchQuery, filters, newPage);
    document.getElementById('filters-section')?.scrollIntoView({ behavior: 'smooth' });
  }, [searchQuery, filters, performSearch]);

  return (
    <main className="home-main-container">
      <div className="home-3col-layout" id="home-3col-layout">
        {/* Left Vertical Ad Sidebar */}
        <aside className="home-col-sidebar home-col-sidebar--left">
          <AdBanner location="HOME_LEFT" />
        </aside>

        {/* Center Main Discovery Content */}
        <div className="home-col-center">
          <SearchBar
            onSearch={handleSearch}
            onOpenMap={() => setIsMapOpen(true)}
            onLocationResolved={(coords) => setUserCoords(coords)}
            isLoading={isLoading}
            searchQueryValue={searchQuery}
            locationValue={filters.pincode}
          />
          {hasSearched && (
            <Filters
              filters={filters}
              onFilterChange={handleFilterChange}
              onClearFilters={handleClearFilters}
            />
          )}

          {error && (
            <div className="app-error" role="alert" id="error-alert">
              <i className="bi bi-exclamation-triangle-fill"></i>
              <span>{error}</span>
            </div>
          )}

          <DoctorList
            doctors={doctors}
            isLoading={isLoading}
            hasSearched={hasSearched}
            total={total}
            onSelectSpecialty={handleSelectSpecialty}
            onClearFilters={handleClearFilters}
          />

          <Pagination
            page={page}
            totalPages={totalPages}
            onPageChange={handlePageChange}
          />
        </div>

        {/* Right Vertical Ad Sidebar */}
        <aside className="home-col-sidebar home-col-sidebar--right">
          <AdBanner location="HOME_RIGHT" />
        </aside>
      </div>

      <ClinicMapModal
        isOpen={isMapOpen}
        onClose={() => setIsMapOpen(false)}
        doctors={doctors}
        userCoords={userCoords}
        locationLabel={filters.pincode}
      />
    </main>
  );
}

/**
 * App Inner Content (Consumes AuthContext)
 */
function AppContent() {
  return (
    <div className="app" id="app">
      {/* Global Header */}
      <Header />

      {/* GDPR Cookie Consent Banner */}
      <CookieConsent />

      {/* Routes */}
      <Routes>
        {/* Public Routes */}
        <Route path="/" element={<HomeView />} />
        <Route path="/book-appointment/:doctorId" element={<BookAppointment />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/onboarding" element={<Onboarding />} />
        <Route path="/profile/edit" element={<ProfileEdit />} />
        <Route path="/unauthorized" element={<Unauthorized />} />

        {/* Protected Patient Routes */}
        <Route
          path="/patient/*"
          element={
            <ProtectedRoute allowedRoles={['PATIENT']}>
              <PatientDashboard />
            </ProtectedRoute>
          }
        />

        {/* Protected Doctor Routes */}
        <Route
          path="/doctor/*"
          element={
            <ProtectedRoute allowedRoles={['DOCTOR']}>
              <DoctorDashboard />
            </ProtectedRoute>
          }
        />

        {/* Protected Admin Routes */}
        <Route
          path="/admin/*"
          element={
            <ProtectedRoute allowedRoles={['ADMIN']}>
              <AdminDashboard />
            </ProtectedRoute>
          }
        />
      </Routes>

      {/* Footer */}
      <footer className="app-footer" id="app-footer">
        <p>© 2026 Medora — Doctor Appointment & Discovery Platform</p>
      </footer>
    </div>
  );
}

import { I18nProvider } from './i18n';

/**
 * Root Application Component wrapped with AuthProvider & I18nProvider
 */
export default function App() {
  return (
    <I18nProvider>
      <AuthProvider>
        <AppContent />
      </AuthProvider>
    </I18nProvider>
  );
}
