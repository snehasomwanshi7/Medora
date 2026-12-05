import axios from 'axios';
import logger from '../utils/logger';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const apiClient = axios.create({
  baseURL: API_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// ---- JWT Interceptor: attach token to every request ----
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('df_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  logger.info(`API Request: ${config.method.toUpperCase()} ${config.url}`);
  return config;
});

// ---- Response interceptor: handle errors & log via logger ----
apiClient.interceptors.response.use(
  (response) => {
    logger.info(`API Response Success: ${response.config.method.toUpperCase()} ${response.config.url} [${response.status}]`);
    return response;
  },
  (error) => {
    const status = error.response ? error.response.status : 'NETWORK_ERROR/TIMEOUT';
    const url = error.config ? error.config.url : 'UNKNOWN_URL';
    const detail = error.response?.data?.detail || error.message || 'API Request Failed';

    logger.error(`API Error [${status}] on ${url}: ${detail}`, {
      status,
      url,
      detail,
      response: error.response?.data,
    });

    if (error.response && error.response.status === 401) {
      // Token expired or invalid — clear storage
      if (detail.includes('expired') || detail.includes('Invalid')) {
        localStorage.removeItem('df_token');
        localStorage.removeItem('df_user');
      }
    }
    return Promise.reject(error);
  }
);


// ===========================================================================
// AUTH API
// ===========================================================================

/**
 * Send 6-digit OTP to mobile number via SMS.
 */
export async function sendOtp(mobile_number) {
  const response = await apiClient.post('/api/auth/send-otp', { mobile_number });
  return response.data;
}

/**
 * Verify 6-digit mobile OTP, auto-registering new patients and returning JWT.
 */
export async function verifyOtp(mobile_number, otp) {
  const response = await apiClient.post('/api/auth/verify-otp', { mobile_number, otp });
  return response.data;
}

/**
 * Login user and get JWT token.
 */
export async function loginUser(payload) {
  const response = await apiClient.post('/api/auth/login', payload);
  return response.data;
}

/**
 * Register a new Patient or Doctor.
 */
export async function registerUser(payload) {
  const response = await apiClient.post('/api/auth/register', payload);
  return response.data;
}

/**
 * Reset password directly.
 */
export async function resetPassword(payload) {
  const response = await apiClient.post('/api/auth/reset-password', payload);
  return response.data;
}

/**
 * Authenticate using social provider (Google, Apple, Facebook).
 * Returns either 200 with JWT (existing user) or 202 with requires_onboarding=true (new user).
 */
export async function socialLogin(payload) {
  const response = await apiClient.post('/api/auth/social', payload);
  return {
    status: response.status,
    data: response.data,
  };
}

/**
 * Complete user profile onboarding and finalize registration.
 */
export async function completeRegistration(payload) {
  const response = await apiClient.post('/api/auth/complete-registration', payload);
  return response.data;
}

/**
 * Get current authenticated user info & notification opt-in settings.
 */
export async function getMe() {
  const response = await apiClient.get('/api/users/me');
  return response.data;
}

/**
 * Partially update current authenticated user settings (e.g. WhatsApp opt-in).
 */
export async function updateMe(payload) {
  const response = await apiClient.patch('/api/users/me', payload);
  return response.data;
}

/**
 * Get profile personal details for editing.
 */
export async function getUserProfile() {
  const response = await apiClient.get('/api/auth/profile');
  return response.data;
}

/**
 * Update personal profile details.
 */
export async function updateUserProfile(payload) {
  const response = await apiClient.put('/api/auth/profile', payload);
  return response.data;
}


// ===========================================================================
// ADMIN API
// ===========================================================================

/**
 * Fetch all pending doctors.
 */
export async function getPendingDoctors() {
  const response = await apiClient.get('/api/admin/doctors/pending');
  return response.data;
}

/**
 * Fetch all approved doctors.
 */
export async function getApprovedDoctors() {
  const response = await apiClient.get('/api/admin/doctors/approved');
  return response.data;
}

/**
 * Fetch all rejected doctors.
 */
export async function getRejectedDoctors() {
  const response = await apiClient.get('/api/admin/doctors/rejected');
  return response.data;
}

/**
 * Approve a doctor with optional verification document upload (Image, PDF, DOC).
 */
export async function approveDoctor(doctorId, file = null) {
  if (file) {
    const formData = new FormData();
    formData.append('document', file);
    const response = await apiClient.post(`/api/admin/doctors/${doctorId}/approve`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }
  const response = await apiClient.post(`/api/admin/doctors/${doctorId}/approve`);
  return response.data;
}

/**
 * Reject a doctor.
 */
export async function rejectDoctor(doctorId) {
  const response = await apiClient.patch(`/api/admin/doctors/${doctorId}/reject`);
  return response.data;
}

/**
 * Admin: edit doctor profile.
 */
export async function adminEditDoctor(doctorId, payload) {
  const response = await apiClient.put(`/api/admin/doctors/${doctorId}`, payload);
  return response.data;
}

/**
 * Fetch all users (admin view).
 */
export async function getAllUsers(role = null) {
  const params = role ? { role } : {};
  const response = await apiClient.get('/api/admin/users', { params });
  return response.data;
}

/**
 * Toggle user active/inactive.
 */
export async function toggleUserStatus(userId) {
  const response = await apiClient.patch(`/api/admin/users/${userId}/toggle-status`);
  return response.data;
}


// ===========================================================================
// PATIENT API
// ===========================================================================

/**
 * Fetch patient appointments.
 */
export async function getPatientAppointments(patientId = 1, statusFilter = null) {
  const params = { patient_id: patientId };
  if (statusFilter && statusFilter !== 'ALL') params.status = statusFilter;
  const response = await apiClient.get('/api/patient/appointments', { params });
  return response.data;
}

/**
 * Cancel an appointment (5-hour rule enforced on backend).
 */
export async function cancelAppointment(appointmentId) {
  const response = await apiClient.patch(`/api/appointments/${appointmentId}/cancel`);
  return response.data;
}

/**
 * Reschedule an appointment to new time slot.
 */
export async function rescheduleAppointment(appointmentId, newStartTime, newEndTime) {
  const response = await apiClient.patch(`/api/appointments/${appointmentId}/reschedule`, {
    new_start_time: newStartTime,
    new_end_time: newEndTime,
  });
  return response.data;
}

/**
 * Export patient data for GDPR compliance.
 */
export async function exportData() {
  const response = await apiClient.get('/api/patients/me/export-data');
  return response.data;
}

/**
 * Anonymize patient account for GDPR compliance.
 */
export async function anonymizeAccount() {
  const response = await apiClient.post('/api/patients/me/anonymize');
  return response.data;
}


// ===========================================================================
// DOCTOR SEARCH & DISCOVERY
// ===========================================================================

/**
 * Search doctors with optional filters and pagination.
 */
export async function searchDoctors(params = {}) {
  const response = await apiClient.get('/api/doctors', { params });
  return response.data;
}

/**
 * Fetch autocomplete suggestions for the search query.
 */
export async function getSuggestions(q) {
  if (!q || !q.trim()) return [];
  try {
    const response = await apiClient.get('/api/doctors/suggestions', {
      params: { q: q.trim() },
    });
    return response.data.suggestions || [];
  } catch (error) {
    console.error('Error fetching suggestions:', error);
    return [];
  }
}

/**
 * Fetch a single doctor's dynamic schedule & generated slots for a given date.
 */
export async function getDoctorDynamicSchedule(doctorId, dateStr = null) {
  const params = dateStr ? { date: dateStr } : {};
  const response = await apiClient.get(`/api/doctors/${doctorId}/schedule`, { params });
  return response.data;
}

/**
 * Create a new appointment request (Patient Booking).
 */
export async function createAppointment(payload) {
  const response = await apiClient.post('/api/appointments', payload);
  return response.data;
}

/**
 * Instant Book nearest doctor slot with travel-time validation.
 */
export async function instantBookAppointment(payload) {
  const response = await apiClient.post('/api/appointments/instant-book', payload);
  return response.data;
}

/**
 * Fetch doctor appointments with status, date, or all history filters.
 */
export async function getDoctorAppointments(status = null, dateFilter = null, doctorId = 1) {
  const params = { doctor_id: doctorId };
  if (status && status !== 'ALL') params.status = status;
  if (dateFilter) params.date = dateFilter;
  const response = await apiClient.get('/api/doctor/appointments', { params });
  return response.data;
}

/**
 * Update appointment status (Approve, Reject, Hold).
 */
export async function updateAppointmentStatus(appointmentId, payload) {
  const response = await apiClient.patch(`/api/appointments/${appointmentId}/status`, payload);
  return response.data;
}

/**
 * Get doctor inbox pending count.
 */
export async function getDoctorInboxCount(doctorId = 1) {
  const response = await apiClient.get('/api/doctor/inbox-count', {
    params: { doctor_id: doctorId },
  });
  return response.data.pending_count || 0;
}

/**
 * Fetch Doctor Schedule Configuration.
 */
export async function getScheduleConfig(doctorId = 1) {
  const response = await apiClient.get('/api/doctor/schedule-config', {
    params: { doctor_id: doctorId },
  });
  return response.data;
}

/**
 * Update Doctor Schedule Configuration.
 */
export async function updateScheduleConfig(payload, doctorId = 1) {
  const response = await apiClient.put('/api/doctor/schedule-config', payload, {
    params: { doctor_id: doctorId },
  });
  return response.data;
}

/**
 * Fetch Doctor Holidays / Unavailable Dates.
 */
export async function getDoctorHolidays(doctorId = 1) {
  const response = await apiClient.get('/api/doctor/holidays', {
    params: { doctor_id: doctorId },
  });
  return response.data;
}

/**
 * Add a Doctor Holiday.
 */
export async function addDoctorHoliday(payload, doctorId = 1) {
  const response = await apiClient.post('/api/doctor/holidays', payload, {
    params: { doctor_id: doctorId },
  });
  return response.data;
}

/**
 * Remove a Doctor Holiday.
 */
export async function removeDoctorHoliday(holidayId, doctorId = 1) {
  const response = await apiClient.delete(`/api/doctor/holidays/${holidayId}`, {
    params: { doctor_id: doctorId },
  });
  return response.data;
}

/**
 * Fetch Doctor Profile Details.
 */
export async function getDoctorProfile(doctorId = 1) {
  const response = await apiClient.get('/api/doctor/profile', {
    params: { doctor_id: doctorId },
  });
  return response.data;
}

/**
 * Update Doctor Profile Details.
 */
export async function updateDoctorProfile(payload, doctorId = 1) {
  const response = await apiClient.put('/api/doctor/profile', payload, {
    params: { doctor_id: doctorId },
  });
  return response.data;
}

/**
 * Fetch Doctor Reviews & Ratings.
 */
export async function getDoctorReviews(doctorId) {
  const response = await apiClient.get(`/api/doctors/${doctorId}/reviews`);
  return response.data;
}

/**
 * Submit Doctor Review & Rating.
 */
export async function submitDoctorReview(doctorId, payload) {
  const response = await apiClient.post(`/api/doctors/${doctorId}/reviews`, payload);
  return response.data;
}

/**
 * AI Symptom Helper: Expand raw keywords into a clinical description.
 */
export async function describeSymptoms(payload) {
  const response = await apiClient.post('/api/ai/describe-symptoms', payload);
  return response.data;
}

/**
 * Notifications: Fetch user notifications.
 */
export async function getNotifications(userId = 1, userType = 'PATIENT') {
  const response = await apiClient.get('/api/notifications', {
    params: { user_id: userId, user_type: userType },
  });
  return response.data;
}

/**
 * Notifications: Mark as read.
 */
export async function markNotificationRead(notificationId) {
  const response = await apiClient.patch(`/api/notifications/${notificationId}/read`);
  return response.data;
}

/**
 * Notifications: Mark all as read.
 */
export async function markAllNotificationsRead(userId = 1, userType = 'PATIENT') {
  const response = await apiClient.patch('/api/notifications/read-all', null, {
    params: { user_id: userId, user_type: userType },
  });
  return response.data;
}

/**
 * Admin: Create a new user manually (Patient or Doctor).
 */
export async function adminCreateUser(payload) {
  const response = await apiClient.post('/api/admin/users', payload);
  return response.data;
}

/**
 * Admin: Update user details and linked profile.
 */
export async function adminUpdateUser(userId, payload) {
  const response = await apiClient.put(`/api/admin/users/${userId}`, payload);
  return response.data;
}

/**
 * Admin: Delete user (Soft delete if history exists, else hard delete).
 */
export async function adminDeleteUser(userId) {
  const response = await apiClient.delete(`/api/admin/users/${userId}`);
  return response.data;
}

/**
 * Admin: Fetch doctor analytics and performance reports.
 */
export async function getDoctorReports() {
  const response = await apiClient.get('/api/admin/reports/doctors');
  return response.data;
}

/**
 * Admin: Fetch all advertisements.
 */
export async function getAdminAds() {
  const response = await apiClient.get('/api/admin/ads');
  return response.data;
}

/**
 * Admin: Create a new advertisement.
 */
export async function createAd(payload) {
  const response = await apiClient.post('/api/admin/ads', payload);
  return response.data;
}

/**
 * Admin: Update advertisement details or toggle status.
 */
export async function updateAd(adId, payload) {
  const response = await apiClient.put(`/api/admin/ads/${adId}`, payload);
  return response.data;
}

/**
 * Admin: Delete an advertisement.
 */
export async function deleteAd(adId) {
  const response = await apiClient.delete(`/api/admin/ads/${adId}`);
  return response.data;
}

/**
 * Public: Fetch active ads for display.
 */
export async function getActiveAds(location = null) {
  const params = location ? { location } : {};
  const response = await apiClient.get('/api/ads', { params });
  return response.data;
}

export default apiClient;

