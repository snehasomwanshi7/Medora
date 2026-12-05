import React, { useState } from 'react';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { completeRegistration } from '../api/doctorApi';
import './Onboarding.css';

/**
 * New User Onboarding & Role Selection Component
 * Handles role selection (Patient vs. Doctor) and missing profile data collection
 * following a new social login.
 */
export default function Onboarding() {
  const location = useLocation();
  const navigate = useNavigate();
  const { setSession } = useAuth();

  // Extract social data passed from Login redirect
  const socialData = location.state || {};
  const initialEmail = socialData.email || '';
  const initialFirstname = socialData.firstname || '';
  const initialLastname = socialData.lastname || '';
  const provider = socialData.provider || 'Social';
  const tempToken = socialData.temp_token || '';

  // Step 1: Role Selection ('PATIENT' or 'DOCTOR')
  const [selectedRole, setSelectedRole] = useState(null);

  // Common Form Fields
  const [firstname, setFirstname] = useState(initialFirstname);
  const [lastname, setLastname] = useState(initialLastname);
  const [email] = useState(initialEmail);
  const [phone, setPhone] = useState('');
  const [dob, setDob] = useState('');
  const [gender, setGender] = useState('Male');

  // Patient Fields
  const [homeAddress, setHomeAddress] = useState('');
  const [patientPincode, setPatientPincode] = useState('');

  // Doctor Fields
  const [specialization, setSpecialization] = useState('General Practice');
  const [degree, setDegree] = useState('MD / MBBS');
  const [licenseNo, setLicenseNo] = useState('');
  const [experienceYears, setExperienceYears] = useState(3);
  const [feesEuro, setFeesEuro] = useState(80);
  const [hospitalAddress, setHospitalAddress] = useState('');
  const [doctorPincode, setDoctorPincode] = useState('');
  const [qualifications, setQualifications] = useState('Board Certified Specialist');
  const [clinicDetails, setClinicDetails] = useState('Comprehensive outpatient care & modern diagnostics');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [successNotice, setSuccessNotice] = useState(null);

  const specializationsList = [
    'General Practice',
    'Cardiology',
    'Dermatology',
    'Pediatrics',
    'Orthopedics',
    'Neurology',
    'Ophthalmology',
    'Gynecology',
    'Psychiatry',
    'Dentistry',
    'ENT / Otolaryngology',
  ];

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    if (!selectedRole) {
      setError('Please select whether you are registering as a Patient or Doctor.');
      setLoading(false);
      return;
    }

    try {
      const payload = {
        email,
        role: selectedRole,
        provider,
        temp_token: tempToken,
        firstname: firstname.trim(),
        lastname: lastname.trim(),
        phone: phone.trim(),
        gender,
        dob: dob || null,
      };

      if (selectedRole === 'PATIENT') {
        payload.home_address = homeAddress.trim();
        payload.area_pincode = patientPincode.trim();
      } else if (selectedRole === 'DOCTOR') {
        payload.specialization = specialization;
        payload.degree = degree.trim();
        payload.license_no = licenseNo.trim();
        payload.experience_years = parseInt(experienceYears, 10) || 0;
        payload.fees_euro = parseFloat(feesEuro) || 0;
        payload.hospital_address = hospitalAddress.trim();
        payload.area_pincode = doctorPincode.trim();
        payload.qualifications = qualifications.trim();
        payload.clinic_or_hospital_details = clinicDetails.trim();
      }

      const res = await completeRegistration(payload);

      if (selectedRole === 'PATIENT') {
        // Log patient in immediately and redirect to Home page for doctor discovery
        if (res.token) {
          const userData = {
            user_id: res.user_id,
            email: res.email,
            role: 'PATIENT',
            is_active: true,
            profile_id: res.profile_id,
            display_name: res.display_name,
          };
          setSession(res.token, userData);
        }
        setSuccessNotice('Welcome to Medora! Your patient account is ready.');
        setTimeout(() => {
          navigate('/', { replace: true });
        }, 1200);
      } else if (selectedRole === 'DOCTOR') {
        // Doctor account created with approval_status = 'PENDING'
        setSuccessNotice('Your doctor registration has been submitted and is pending administrator review.');
        setTimeout(() => {
          navigate('/doctor/dashboard', { replace: true });
        }, 1800);
      }
    } catch (err) {
      console.error('Onboarding submission error:', err);
      const detail = err.response?.data?.detail || 'Failed to complete registration. Please try again.';
      setError(detail);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="onboarding-page" id="onboarding-page">
      <div className="onboarding-container">
        {/* Header / Intro */}
        <div className="onboarding-header">
          <div className="onboarding-logo">
            <i className="bi bi-heart-pulse-fill"></i>
            <span>Medora</span>
          </div>
          <h1>Complete Your Profile</h1>
          <p className="onboarding-subtitle">
            Connected via <strong>{provider}</strong> ({email || 'social account'}). Let's set up your account details.
          </p>
        </div>

        {error && (
          <div className="onboarding-alert onboarding-alert--error" role="alert">
            <i className="bi bi-exclamation-triangle-fill"></i>
            <span>{error}</span>
          </div>
        )}

        {successNotice && (
          <div className="onboarding-alert onboarding-alert--success" role="alert">
            <i className="bi bi-check-circle-fill"></i>
            <span>{successNotice}</span>
          </div>
        )}

        {/* Step 1: Role Selection Cards */}
        <div className="onboarding-role-section">
          <label className="onboarding-section-title">
            Are you registering as a Patient or a Doctor?
          </label>
          <div className="role-cards-grid">
            <div
              className={`role-card ${selectedRole === 'PATIENT' ? 'role-card--active' : ''}`}
              onClick={() => setSelectedRole('PATIENT')}
              id="role-card-patient"
            >
              <div className="role-card__icon role-card__icon--patient">
                <i className="bi bi-person-heart"></i>
              </div>
              <div className="role-card__info">
                <h3>I am a Patient</h3>
                <p>Find doctors, discover nearby clinics, and book instant medical appointments.</p>
              </div>
              <div className="role-card__check">
                <i className="bi bi-check-circle-fill"></i>
              </div>
            </div>

            <div
              className={`role-card ${selectedRole === 'DOCTOR' ? 'role-card--active' : ''}`}
              onClick={() => setSelectedRole('DOCTOR')}
              id="role-card-doctor"
            >
              <div className="role-card__icon role-card__icon--doctor">
                <i className="bi bi-hospital"></i>
              </div>
              <div className="role-card__info">
                <h3>I am a Doctor / Specialist</h3>
                <p>Manage your practice, schedule consultation slots, and receive appointment bookings.</p>
              </div>
              <div className="role-card__check">
                <i className="bi bi-check-circle-fill"></i>
              </div>
            </div>
          </div>
        </div>

        {/* Step 2: Role Details Form */}
        {selectedRole && (
          <form onSubmit={handleSubmit} className="onboarding-form" id="onboarding-form">
            <div className="form-card">
              <h4 className="form-card__title">
                <i className="bi bi-person-vcard"></i>
                <span>Personal Information</span>
              </h4>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="ob-firstname">First Name *</label>
                  <input
                    id="ob-firstname"
                    type="text"
                    required
                    value={firstname}
                    onChange={(e) => setFirstname(e.target.value)}
                    placeholder="e.g. John"
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="ob-lastname">Last Name *</label>
                  <input
                    id="ob-lastname"
                    type="text"
                    required
                    value={lastname}
                    onChange={(e) => setLastname(e.target.value)}
                    placeholder="e.g. Doe"
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="ob-phone">Phone Number *</label>
                  <input
                    id="ob-phone"
                    type="tel"
                    required
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+49 151 2345678"
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="ob-dob">Date of Birth *</label>
                  <input
                    id="ob-dob"
                    type="date"
                    required
                    value={dob}
                    onChange={(e) => setDob(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="ob-gender">Gender *</label>
                  <select
                    id="ob-gender"
                    value={gender}
                    onChange={(e) => setGender(e.target.value)}
                  >
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
              </div>
            </div>

            {/* Patient Specific Fields */}
            {selectedRole === 'PATIENT' && (
              <div className="form-card">
                <h4 className="form-card__title">
                  <i className="bi bi-geo-alt"></i>
                  <span>Address Details</span>
                </h4>

                <div className="form-group">
                  <label htmlFor="ob-patient-address">Home Address *</label>
                  <input
                    id="ob-patient-address"
                    type="text"
                    required
                    value={homeAddress}
                    onChange={(e) => setHomeAddress(e.target.value)}
                    placeholder="e.g. Friedrichstraße 45, 10117 Berlin"
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="ob-patient-pincode">Area / Postal Code (Pincode) *</label>
                  <input
                    id="ob-patient-pincode"
                    type="text"
                    required
                    value={patientPincode}
                    onChange={(e) => setPatientPincode(e.target.value)}
                    placeholder="e.g. 10117"
                  />
                </div>
              </div>
            )}

            {/* Doctor Specific Fields */}
            {selectedRole === 'DOCTOR' && (
              <div className="form-card">
                <h4 className="form-card__title">
                  <i className="bi bi-award"></i>
                  <span>Professional Credentials & Clinic Details</span>
                </h4>

                <div className="form-row">
                  <div className="form-group">
                    <label htmlFor="ob-specialization">Specialization *</label>
                    <select
                      id="ob-specialization"
                      value={specialization}
                      onChange={(e) => setSpecialization(e.target.value)}
                    >
                      {specializationsList.map((spec) => (
                        <option key={spec} value={spec}>{spec}</option>
                      ))}
                    </select>
                  </div>

                  <div className="form-group">
                    <label htmlFor="ob-degree">Medical Degree *</label>
                    <input
                      id="ob-degree"
                      type="text"
                      required
                      value={degree}
                      onChange={(e) => setDegree(e.target.value)}
                      placeholder="e.g. MD, Facharzt für Kardiologie"
                    />
                  </div>
                </div>

                <div className="form-row">
                  <div className="form-group">
                    <label htmlFor="ob-license">Medical License Number *</label>
                    <input
                      id="ob-license"
                      type="text"
                      required
                      value={licenseNo}
                      onChange={(e) => setLicenseNo(e.target.value)}
                      placeholder="e.g. MED-DE-883920"
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="ob-experience">Years of Experience *</label>
                    <input
                      id="ob-experience"
                      type="number"
                      min="0"
                      max="60"
                      required
                      value={experienceYears}
                      onChange={(e) => setExperienceYears(e.target.value)}
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="ob-fees">Consultation Fee (€) *</label>
                    <input
                      id="ob-fees"
                      type="number"
                      min="0"
                      step="5"
                      required
                      value={feesEuro}
                      onChange={(e) => setFeesEuro(e.target.value)}
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label htmlFor="ob-hospital-address">Clinic / Hospital Address *</label>
                  <input
                    id="ob-hospital-address"
                    type="text"
                    required
                    value={hospitalAddress}
                    onChange={(e) => setHospitalAddress(e.target.value)}
                    placeholder="e.g. Charitéplatz 1, 10117 Berlin"
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="ob-doctor-pincode">Clinic Postal Code (Pincode) *</label>
                  <input
                    id="ob-doctor-pincode"
                    type="text"
                    required
                    value={doctorPincode}
                    onChange={(e) => setDoctorPincode(e.target.value)}
                    placeholder="e.g. 10117"
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="ob-qualifications">Qualifications & Certifications</label>
                  <input
                    id="ob-qualifications"
                    type="text"
                    value={qualifications}
                    onChange={(e) => setQualifications(e.target.value)}
                    placeholder="e.g. European Board Certified, DGK Specialist"
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="ob-clinic-details">Clinic & Facilities Overview</label>
                  <textarea
                    id="ob-clinic-details"
                    rows="2"
                    value={clinicDetails}
                    onChange={(e) => setClinicDetails(e.target.value)}
                    placeholder="Describe your clinic, diagnostic equipment, and patient amenities..."
                  ></textarea>
                </div>
              </div>
            )}

            <button
              type="submit"
              className="onboarding-submit-btn"
              disabled={loading}
              id="onboarding-submit-btn"
            >
              {loading ? (
                <>
                  <span className="spinner-border spinner-border-sm me-2"></span>
                  Saving Profile...
                </>
              ) : (
                <>
                  <span>Complete Registration</span>
                  <i className="bi bi-arrow-right"></i>
                </>
              )}
            </button>
          </form>
        )}

        <div className="onboarding-footer">
          <p>Already have an account? <Link to="/login">Sign In</Link></p>
        </div>
      </div>
    </div>
  );
}
