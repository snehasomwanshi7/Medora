/**
 * InlineBookingFlow.js
 * ---------------------------------------------------------------
 * Frictionless, multi-step booking drawer that works for both
 * authenticated users and unauthenticated guests.
 *
 * Steps:
 *   1. Slot selection (Morning / Evening slots)
 *   2. Patient details + OTP send (guest-only)
 *   3. OTP verification (guest-only)
 *   4. Finalize booking → calls POST /api/appointments
 *
 * For already-authenticated users Step 1 goes directly to Step 4.
 * ---------------------------------------------------------------
 */

import React, { useState, useEffect, useCallback, useRef } from "react";
import { useAuth } from "../context/AuthContext";
import {
  getDoctorDynamicSchedule,
  getUserProfile,
} from "../api/doctorApi";
import apiClient from "../api/doctorApi";
import "./InlineBookingFlow.css";

const STEP = { SLOTS: 1, DETAILS: 2, OTP: 3, FINALIZING: 4, SUCCESS: 5 };

// ---- OTP API helpers ----
async function sendOTP(mobile_number) {
  const res = await apiClient.post("/api/auth/send-otp", { mobile_number });
  return res.data;
}
async function verifyOTP(mobile_number, otp) {
  const res = await apiClient.post("/api/auth/verify-otp", { mobile_number, otp });
  return res.data;
}

// ---- Geolocation helper ----
async function getPatientCoordinates() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve(null);
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        resolve({
          latitude: pos.coords.latitude,
          longitude: pos.coords.longitude,
        });
      },
      (err) => {
        console.warn("Geolocation unavailable or denied:", err);
        // Fallback default coordinates (Berlin center) for testing or denied permissions
        resolve({ latitude: 52.5200, longitude: 13.4050 });
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
    );
  });
}

// ---- Date helpers ----
function formatDateLabel(dateStr) {
  const d = new Date(dateStr);
  return d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
}
function todayISO() { return new Date().toISOString().split("T")[0]; }
function addDays(dateStr, n) {
  const d = new Date(dateStr);
  d.setDate(d.getDate() + n);
  return d.toISOString().split("T")[0];
}

// ============================================================
// Main Component
// ============================================================

export default function InlineBookingFlow({ doctor, isInstantBook = false, onClose, onSuccess }) {
  const { user, isAuthenticated, setSession } = useAuth();

  // --- Step initialization ---
  // If Instant Booking: authenticated user goes directly to FINALIZING, guest goes to DETAILS (bypassing SLOTS)
  const [step, setStep] = useState(() => {
    if (isInstantBook) {
      return isAuthenticated ? STEP.FINALIZING : STEP.DETAILS;
    }
    return STEP.SLOTS;
  });

  // --- Coordinates ---
  const [coords, setCoords] = useState(null);
  const [isLocating, setIsLocating] = useState(false);
  const hasTriggeredInstantAuth = useRef(false);

  // --- Date picker ---
  const dates = [todayISO(), addDays(todayISO(), 1), addDays(todayISO(), 2), addDays(todayISO(), 3), addDays(todayISO(), 4), addDays(todayISO(), 5), addDays(todayISO(), 6)];
  const [selectedDate, setSelectedDate] = useState(dates[0]);

  // --- Slots ---
  const [schedule, setSchedule] = useState(null);
  const [isLoadingSlots, setIsLoadingSlots] = useState(false);
  const [selectedSlot, setSelectedSlot] = useState(null);

  // --- Guest details ---
  const [guestName, setGuestName] = useState("");
  const [guestMobile, setGuestMobile] = useState("");
  const [guestDob, setGuestDob] = useState("");
  const [guestGender, setGuestGender] = useState("Other");
  const [gdprConsent, setGdprConsent] = useState(false);
  const [symptoms, setSymptoms] = useState("");

  // --- OTP ---
  const [otpValue, setOtpValue] = useState("");
  const [otpTimer, setOtpTimer] = useState(0);
  const [verifiedToken, setVerifiedToken] = useState(null);
  const [verifiedUser, setVerifiedUser] = useState(null);

  // --- Status ---
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successData, setSuccessData] = useState(null);
  const [authProfile, setAuthProfile] = useState(null);
  const authProfileRef = useRef(null);

  // Helper to resolve a non-empty phone_no from form state, user session, or fetched profile
  const resolvePhoneNo = useCallback((userObj, profObj, fallbackMobile) => {
    const raw =
      fallbackMobile ||
      userObj?.phone_no ||
      userObj?.mobile_number ||
      userObj?.phone ||
      profObj?.phone_no ||
      profObj?.phone ||
      profObj?.mobile_number ||
      "";
    return String(raw).trim();
  }, []);

  // Pre-load authenticated user profile so phone_no / dob / gender are populated cleanly
  useEffect(() => {
    if (!isAuthenticated) return;
    let cancelled = false;
    getUserProfile()
      .then((prof) => {
        if (!cancelled && prof) {
          authProfileRef.current = prof;
          setAuthProfile(prof);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [isAuthenticated]);

  // ---- Fetch coordinates on mount ----
  useEffect(() => {
    getPatientCoordinates().then((loc) => {
      if (loc) setCoords(loc);
    });
  }, []);

  // ---- Load slots when date changes (for manual flow or fallback) ----
  const loadSlots = useCallback(async (dateStr) => {
    setIsLoadingSlots(true);
    setSchedule(null);
    setSelectedSlot(null);
    try {
      const data = await getDoctorDynamicSchedule(doctor.id, dateStr);
      setSchedule(data);
    } catch {
      setError("Failed to load available slots. Please try again.");
    } finally {
      setIsLoadingSlots(false);
    }
  }, [doctor.id]);

  useEffect(() => {
    if (!isInstantBook || step === STEP.SLOTS) {
      loadSlots(selectedDate);
    }
  }, [selectedDate, loadSlots, isInstantBook, step]);

  // ---- OTP countdown timer ----
  useEffect(() => {
    if (otpTimer <= 0) return;
    const id = setInterval(() => setOtpTimer((t) => t - 1), 1000);
    return () => clearInterval(id);
  }, [otpTimer]);

  // ================================================================
  // Step handlers
  // ================================================================

  const handleSlotSelect = (slot) => {
    if (!slot.is_available) return;
    setSelectedSlot(slot);
    setError("");
  };

  const handleProceedFromSlots = () => {
    if (!selectedSlot) { setError("Please select an available time slot."); return; }
    setError("");
    if (isAuthenticated) {
      setStep(STEP.FINALIZING);
      finalizeBooking(null, null);
    } else {
      setStep(STEP.DETAILS);
    }
  };

  const handleSendOTP = async (e) => {
    e.preventDefault();
    if (!guestName.trim()) { setError("Please enter your full name."); return; }
    if (!guestMobile.trim()) { setError("Please enter your mobile number."); return; }
    if (!guestDob) { setError("Please enter your date of birth."); return; }
    if (!gdprConsent) { setError("Please accept the GDPR consent to continue."); return; }
    setError(""); setIsSubmitting(true);
    try {
      await sendOTP(guestMobile.trim());
      setStep(STEP.OTP);
      setOtpTimer(300); // 5 min countdown
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to send OTP. Please check the mobile number and try again.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleVerifyOTP = async (e) => {
    e.preventDefault();
    if (otpValue.length !== 6) { setError("Please enter the 6-digit OTP."); return; }
    setError(""); setIsSubmitting(true);
    try {
      const verifiedMobile = guestMobile.trim();
      const data = await verifyOTP(verifiedMobile, otpValue.trim());
      const enrichedUser = {
        user_id: data.user_id,
        email: data.email,
        role: data.role,
        is_active: data.is_active,
        profile_id: data.profile_id,
        display_name: guestName.trim() || data.display_name,
        phone: data.phone || verifiedMobile,
        phone_no: data.phone_no || verifiedMobile,
        mobile_number: data.mobile_number || verifiedMobile,
      };
      setVerifiedToken(data.token);
      setVerifiedUser(enrichedUser);
      setStep(STEP.FINALIZING);

      if (isInstantBook) {
        finalizeInstantBooking(data.token, enrichedUser);
      } else {
        finalizeBooking(data.token, enrichedUser);
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Invalid or expired OTP. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  };

  // ---- Finalize Manual Booking ----
  const finalizeBooking = useCallback(async (tokenOverride, userData) => {
    setIsSubmitting(true);
    setError("");

    const activeToken = tokenOverride || localStorage.getItem("df_token");
    const headers = activeToken ? { Authorization: `Bearer ${activeToken}` } : {};
    const activeUser = userData || user;

    try {
      let currentCoords = coords;
      if (!currentCoords) {
        currentCoords = await getPatientCoordinates();
        if (currentCoords) setCoords(currentCoords);
      }

      let profileObj = authProfileRef.current || authProfile;
      let resolvedPhone = resolvePhoneNo(activeUser, profileObj, isAuthenticated && !tokenOverride ? "" : guestMobile);
      if (!resolvedPhone && isAuthenticated && !tokenOverride) {
        try {
          profileObj = await getUserProfile();
          if (profileObj) {
            authProfileRef.current = profileObj;
            setAuthProfile(profileObj);
            resolvedPhone = resolvePhoneNo(activeUser, profileObj, "");
          }
        } catch {
          // Proceed with backend fallback if profile fetch unavailable
        }
      }

      const resolvedName = isAuthenticated || userData
        ? (activeUser?.display_name || `${profileObj?.firstname || ""} ${profileObj?.lastname || ""}`.trim() || guestName)
        : guestName;
      const resolvedDob = guestDob || profileObj?.dob || activeUser?.dob || "1995-01-01";
      const resolvedGender = (guestGender !== "Other" ? guestGender : "") || profileObj?.gender || activeUser?.gender || guestGender;

      const payload = {
        doctor_id: doctor.id,
        patient_id: activeUser?.profile_id || profileObj?.profile_id || 1,
        booking_type: "SELF",
        patient_name: resolvedName,
        relationship: null,
        phone_no: resolvedPhone,
        gender: resolvedGender,
        dob: resolvedDob,
        symptoms_description: symptoms.trim() || null,
        start_time: selectedSlot.start_time,
        end_time: selectedSlot.end_time,
        gdpr_consent: true,
        latitude: currentCoords?.latitude || null,
        longitude: currentCoords?.longitude || null,
      };

      const res = await apiClient.post("/api/appointments", payload, { headers });

      if (tokenOverride && userData) {
        setSession(tokenOverride, userData);
      }

      setSuccessData(res.data);
      setStep(STEP.SUCCESS);
      if (onSuccess) onSuccess(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Booking failed. Please try again.");
      setStep(isAuthenticated ? STEP.SLOTS : STEP.OTP);
    } finally {
      setIsSubmitting(false);
    }
  }, [doctor, selectedSlot, guestName, guestMobile, guestDob, guestGender, symptoms, isAuthenticated, user, authProfile, resolvePhoneNo, setSession, onSuccess, coords]);

  // ---- Finalize Instant Booking (Bypasses slot picker, validates travel time) ----
  const finalizeInstantBooking = useCallback(async (tokenOverride, userData) => {
    setIsSubmitting(true);
    setIsLocating(true);
    setError("");

    const activeToken = tokenOverride || localStorage.getItem("df_token");
    const headers = activeToken ? { Authorization: `Bearer ${activeToken}` } : {};
    const activeUser = userData || user;

    try {
      let currentCoords = coords;
      if (!currentCoords) {
        currentCoords = await getPatientCoordinates();
        if (currentCoords) setCoords(currentCoords);
      }
      setIsLocating(false);

      if (!currentCoords) {
        currentCoords = { latitude: 52.5200, longitude: 13.4050 };
      }

      let profileObj = authProfileRef.current || authProfile;
      let resolvedPhone = resolvePhoneNo(activeUser, profileObj, isAuthenticated && !tokenOverride ? "" : guestMobile);
      if (!resolvedPhone && isAuthenticated && !tokenOverride) {
        try {
          profileObj = await getUserProfile();
          if (profileObj) {
            authProfileRef.current = profileObj;
            setAuthProfile(profileObj);
            resolvedPhone = resolvePhoneNo(activeUser, profileObj, "");
          }
        } catch {
          // Proceed with backend fallback if profile fetch unavailable
        }
      }

      const resolvedName = isAuthenticated || userData
        ? (activeUser?.display_name || `${profileObj?.firstname || ""} ${profileObj?.lastname || ""}`.trim() || guestName)
        : guestName;
      const resolvedDob = guestDob || profileObj?.dob || activeUser?.dob || "1995-01-01";
      const resolvedGender = (guestGender !== "Other" ? guestGender : "") || profileObj?.gender || activeUser?.gender || guestGender;

      const payload = {
        doctor_id: doctor.id,
        latitude: currentCoords.latitude,
        longitude: currentCoords.longitude,
        booking_type: "SELF",
        patient_name: resolvedName,
        phone_no: resolvedPhone,
        gender: resolvedGender,
        dob: resolvedDob,
        symptoms_description: symptoms.trim() || null,
        gdpr_consent: true,
      };

      const res = await apiClient.post("/api/appointments/instant-book", payload, { headers });

      if (tokenOverride && userData) {
        setSession(tokenOverride, userData);
      }

      setSuccessData(res.data);
      setStep(STEP.SUCCESS);
      if (onSuccess) onSuccess(res.data);
    } catch (err) {
      setIsLocating(false);
      const detailMsg = err.response?.data?.detail || "Instant booking failed. Please try again.";
      setError(detailMsg);
      // Fallback: If instant booking cannot find a slot today with travel time, return to SLOTS or DETAILS
      setStep(isAuthenticated ? STEP.SLOTS : STEP.DETAILS);
    } finally {
      setIsSubmitting(false);
    }
  }, [coords, doctor, isAuthenticated, user, authProfile, resolvePhoneNo, guestName, guestMobile, guestGender, guestDob, symptoms, setSession, onSuccess]);

  // ---- Authenticated Instant Book trigger on mount ----
  useEffect(() => {
    if (isInstantBook && isAuthenticated && !hasTriggeredInstantAuth.current) {
      hasTriggeredInstantAuth.current = true;
      finalizeInstantBooking(null, null);
    }
  }, [isInstantBook, isAuthenticated, finalizeInstantBooking]);

  // ================================================================
  // Render helpers
  // ================================================================

  const renderSlotGroup = (slots, label) => {
    if (!slots || slots.length === 0) return null;
    return (
      <div className="ibf__slot-group">
        <div className="ibf__slot-group-label">
          <i className={label === "Morning" ? "bi bi-brightness-high" : "bi bi-moon-stars"}></i>
          {label}
        </div>
        <div className="ibf__slot-grid">
          {slots.map((slot) => (
            <button
              key={slot.slot_id}
              type="button"
              disabled={!slot.is_available}
              onClick={() => handleSlotSelect(slot)}
              className={`ibf__slot-btn${selectedSlot?.slot_id === slot.slot_id ? " ibf__slot-btn--selected" : ""}${!slot.is_available ? " ibf__slot-btn--unavailable" : ""}`}
              title={slot.reason || slot.time_display}
            >
              {slot.time_display?.split(" - ")[0]}
              {!slot.is_available && <span className="ibf__slot-status">{slot.status === "BREAK" ? "Break" : "Booked"}</span>}
            </button>
          ))}
        </div>
      </div>
    );
  };

  // ================================================================
  // Main render
  // ================================================================

  return (
    <div className="ibf-overlay" role="dialog" aria-modal="true" aria-label="Book Appointment">
      <div className="ibf-drawer">
        {/* Header */}
        <div className="ibf__header">
          <div className="ibf__header-info">
            {isInstantBook ? (
              <span className="ibf__header-tag ibf__header-tag--instant">
                <i className="bi bi-lightning-fill"></i> Instant Booking
              </span>
            ) : (
              <span className="ibf__header-tag">Book Appointment</span>
            )}
            <h2 className="ibf__header-title">Dr. {doctor.firstname} {doctor.lastname}</h2>
            <p className="ibf__header-sub">{doctor.specialization} &bull; <span className="ibf__fee">&euro;{Number(doctor.fees_euro || 0).toFixed(0)}</span></p>
          </div>
          <button className="ibf__close" onClick={onClose} aria-label="Close">
            <i className="bi bi-x-lg"></i>
          </button>
        </div>

        {/* Progress dots */}
        {step < STEP.SUCCESS && (
          <div className="ibf__progress">
            {[STEP.SLOTS, STEP.DETAILS, STEP.OTP, STEP.FINALIZING].map((s) => (
              <span key={s} className={`ibf__dot${step >= s ? " ibf__dot--active" : ""}${step > s ? " ibf__dot--done" : ""}`}></span>
            ))}
          </div>
        )}

        {/* Error banner */}
        {error && (
          <div className="ibf__error">
            <i className="bi bi-exclamation-triangle-fill"></i>
            <span>{error}</span>
            <button className="ibf__error-dismiss" onClick={() => setError("")}>&times;</button>
          </div>
        )}

        {/* ===== STEP 1: Slot Selection ===== */}
        {step === STEP.SLOTS && (
          <div className="ibf__body">
            {/* Date tabs */}
            <div className="ibf__date-tabs">
              {dates.map((d) => (
                <button
                  key={d} type="button"
                  className={`ibf__date-tab${selectedDate === d ? " ibf__date-tab--active" : ""}`}
                  onClick={() => { setSelectedDate(d); setSelectedSlot(null); }}
                >
                  {formatDateLabel(d)}
                </button>
              ))}
            </div>

            {/* Slots */}
            <div className="ibf__slots-container">
              {isLoadingSlots ? (
                <div className="ibf__loading">
                  <span className="spinner-border spinner-border-sm"></span>
                  <span>Loading slots...</span>
                </div>
              ) : schedule ? (
                !schedule.is_working_day ? (
                  <div className="ibf__no-slots">
                    <i className="bi bi-calendar-x"></i>
                    <p>{schedule.is_holiday ? `Holiday: ${schedule.holiday_reason || "Doctor unavailable"}` : "Not a working day for this doctor."}</p>
                  </div>
                ) : (
                  <>
                    {renderSlotGroup(schedule.morning_slots, "Morning")}
                    {renderSlotGroup(schedule.evening_slots, "Evening")}
                    {(!schedule.morning_slots?.length && !schedule.evening_slots?.length) && (
                      <div className="ibf__no-slots"><i className="bi bi-calendar-x"></i><p>No slots available for this date.</p></div>
                    )}
                  </>
                )
              ) : null}
            </div>

            {selectedSlot && (
              <div className="ibf__selected-pill">
                <i className="bi bi-check-circle-fill"></i>
                Selected: <strong>{selectedSlot.time_display}</strong> on {formatDateLabel(selectedDate)}
              </div>
            )}

            <div className="ibf__actions">
              <button className="ibf__btn ibf__btn--secondary" onClick={onClose}>Cancel</button>
              <button className="ibf__btn ibf__btn--primary" onClick={handleProceedFromSlots} disabled={!selectedSlot}>
                {isAuthenticated ? "Confirm Booking" : "Continue"}
                <i className="bi bi-arrow-right"></i>
              </button>
            </div>
          </div>
        )}

        {/* ===== STEP 2: Guest Details + OTP Send ===== */}
        {step === STEP.DETAILS && (
          <div className="ibf__body">
            <div className="ibf__step-header">
              <div className="ibf__step-icon">
                <i className={isInstantBook ? "bi bi-lightning-fill" : "bi bi-person-fill"}></i>
              </div>
              <div>
                <h3>{isInstantBook ? "Instant Booking — Patient Details" : "Your Details"}</h3>
                <p>{isInstantBook ? "Quick sign-in — your nearest empty slot will be reserved immediately!" : "Quick sign-in — no password needed!"}</p>
              </div>
            </div>
            <form onSubmit={handleSendOTP} className="ibf__form">
              <div className="ibf__field">
                <label className="ibf__label" htmlFor="ibf-name">Full Name <span>*</span></label>
                <input id="ibf-name" type="text" className="ibf__input" placeholder="John Doe"
                  value={guestName} onChange={(e) => setGuestName(e.target.value)} required />
              </div>
              <div className="ibf__field">
                <label className="ibf__label" htmlFor="ibf-mobile">Mobile Number <span>*</span></label>
                <input id="ibf-mobile" type="tel" className="ibf__input" placeholder="+49 123 456 7890"
                  value={guestMobile} onChange={(e) => setGuestMobile(e.target.value)} required />
              </div>
              <div className="ibf__field-row">
                <div className="ibf__field">
                  <label className="ibf__label" htmlFor="ibf-dob">Date of Birth <span>*</span></label>
                  <input id="ibf-dob" type="date" className="ibf__input"
                    max={new Date().toISOString().split("T")[0]}
                    value={guestDob} onChange={(e) => setGuestDob(e.target.value)} required />
                </div>
                <div className="ibf__field">
                  <label className="ibf__label" htmlFor="ibf-gender">Gender</label>
                  <select id="ibf-gender" className="ibf__input ibf__select"
                    value={guestGender} onChange={(e) => setGuestGender(e.target.value)}>
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                    <option value="Other">Prefer not to say</option>
                  </select>
                </div>
              </div>
              <div className="ibf__field">
                <label className="ibf__label" htmlFor="ibf-symptoms">Symptoms (optional)</label>
                <textarea id="ibf-symptoms" className="ibf__input ibf__textarea" rows={3}
                  placeholder="Briefly describe your symptoms..." value={symptoms}
                  onChange={(e) => setSymptoms(e.target.value)} />
              </div>
              <label className="ibf__checkbox-label">
                <input type="checkbox" checked={gdprConsent} onChange={(e) => setGdprConsent(e.target.checked)} required />
                <span>I consent to Medora processing my health data for scheduling (GDPR Art. 9). <span className="ibf__req">*</span></span>
              </label>
              <div className="ibf__actions">
                <button type="button" className="ibf__btn ibf__btn--secondary" onClick={() => setStep(STEP.SLOTS)}>Back</button>
                <button type="submit" className="ibf__btn ibf__btn--primary" disabled={isSubmitting}>
                  {isSubmitting ? <span className="spinner-border spinner-border-sm"></span> : <><i className="bi bi-send-fill"></i> Send OTP</>}
                </button>
              </div>
            </form>
          </div>
        )}

        {/* ===== STEP 3: OTP Verification ===== */}
        {step === STEP.OTP && (
          <div className="ibf__body ibf__body--centered">
            <div className="ibf__otp-icon"><i className="bi bi-shield-lock-fill"></i></div>
            <h3 className="ibf__otp-title">Verify Your Number</h3>
            <p className="ibf__otp-sub">We sent a 6-digit code to <strong>{guestMobile}</strong></p>
            <form onSubmit={handleVerifyOTP} className="ibf__form">
              <div className="ibf__otp-input-wrapper">
                <input
                  id="ibf-otp" type="text" inputMode="numeric" pattern="[0-9]*"
                  className="ibf__otp-input" placeholder="------" maxLength={6}
                  value={otpValue} onChange={(e) => setOtpValue(e.target.value.replace(/\D/g, "").slice(0, 6))}
                  autoFocus autoComplete="one-time-code"
                />
              </div>
              {otpTimer > 0 && (
                <p className="ibf__otp-timer">Code expires in {Math.floor(otpTimer / 60)}:{String(otpTimer % 60).padStart(2, "0")}</p>
              )}
              {otpTimer === 0 && (
                <button type="button" className="ibf__resend-btn" onClick={async () => { await sendOTP(guestMobile); setOtpTimer(300); setOtpValue(""); }}>
                  <i className="bi bi-arrow-clockwise"></i> Resend OTP
                </button>
              )}
              <div className="ibf__actions">
                <button type="button" className="ibf__btn ibf__btn--secondary" onClick={() => setStep(STEP.DETAILS)}>Back</button>
                <button type="submit" className="ibf__btn ibf__btn--primary" disabled={isSubmitting || otpValue.length < 6}>
                  {isSubmitting ? <span className="spinner-border spinner-border-sm"></span> : <><i className="bi bi-check-lg"></i> Verify & Book</>}
                </button>
              </div>
            </form>
          </div>
        )}

        {/* ===== STEP 4: Finalizing (spinner) ===== */}
        {step === STEP.FINALIZING && (
          <div className="ibf__body ibf__body--centered">
            <div className="ibf__finalizing-icon">
              <span className="spinner-border text-primary"></span>
            </div>
            <h3>{isInstantBook ? "Finding nearest slot & validating travel time..." : "Confirming your booking..."}</h3>
            <p>{isLocating ? "Acquiring your location via GPS..." : "Calculating distance & securing your slot..."}</p>
          </div>
        )}

        {/* ===== STEP 5: Success ===== */}
        {step === STEP.SUCCESS && (
          <div className="ibf__body ibf__body--centered ibf__success">
            <div className="ibf__success-icon">
              <i className="bi bi-check-circle-fill"></i>
            </div>
            <h3>{isInstantBook ? "⚡ Instant Booking Confirmed!" : "✅ Appointment Confirmed!"}</h3>
            <p>Your appointment with <strong>Dr. {doctor.firstname} {doctor.lastname}</strong> is confirmed and added to the doctor&apos;s schedule.</p>
            {successData && (
              <div className="ibf__success-details">
                <span>
                  <i className="bi bi-calendar3"></i>{" "}
                  {successData.start_time
                    ? new Date(successData.start_time).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric" })
                    : formatDateLabel(selectedDate)}
                </span>
                <span>
                  <i className="bi bi-clock"></i>{" "}
                  {successData.start_time
                    ? `${new Date(successData.start_time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} - ${new Date(successData.end_time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`
                    : selectedSlot?.time_display}
                </span>
                <span><i className="bi bi-geo-alt"></i> {doctor.hospital_address}</span>
              </div>
            )}
            {isInstantBook && (
              <div className="ibf__instant-success-badge">
                <i className="bi bi-lightning-fill"></i> Nearest empty slot today automatically booked with sufficient travel time verified.
              </div>
            )}
            <p className="ibf__success-note">
              <i className="bi bi-envelope-fill"></i> A confirmation email (with calendar invite), SMS, and opted-in WhatsApp notification have been sent to you.
            </p>
            <button className="ibf__btn ibf__btn--primary ibf__btn--full" onClick={onClose}>Done</button>
          </div>
        )}
      </div>
    </div>
  );
}
