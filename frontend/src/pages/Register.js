import React, { useState } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import { useTranslation } from '../i18n';
import { registerUser } from '../api/doctorApi';
import './Register.css';

/**
 * Registration page for Patient and Doctor roles.
 */
export default function Register() {
  const navigate = useNavigate();
  const location = useLocation();
  const { t } = useTranslation();

  const params = new URLSearchParams(location.search);
  const redirectTo = params.get('redirectTo');

  const [role, setRole] = useState('PATIENT');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Common fields
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [firstname, setFirstname] = useState('');
  const [lastname, setLastname] = useState('');
  const [phone, setPhone] = useState('');
  const [dob, setDob] = useState('');
  const [gender, setGender] = useState('Male');

  // Patient fields
  const [homeAddress, setHomeAddress] = useState('');
  const [areaPincode, setAreaPincode] = useState('');

  // Doctor fields
  const [hospitalAddress, setHospitalAddress] = useState('');
  const [docPincode, setDocPincode] = useState('');
  const [degree, setDegree] = useState('');
  const [specialization, setSpecialization] = useState('');
  const [licenseNo, setLicenseNo] = useState('');
  const [experienceYears, setExperienceYears] = useState('');
  const [feesEuro, setFeesEuro] = useState('');
  const [qualifications, setQualifications] = useState('');
  const [experienceDetails, setExperienceDetails] = useState('');
  const [clinicDetails, setClinicDetails] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    setLoading(true);

    const payload = {
      email,
      password,
      role,
      firstname,
      lastname,
      phone,
      dob: dob || undefined,
      gender,
    };

    if (role === 'PATIENT') {
      payload.home_address = homeAddress;
      payload.area_pincode = areaPincode;
    } else {
      payload.hospital_address = hospitalAddress;
      payload.area_pincode = docPincode;
      payload.degree = degree;
      payload.specialization = specialization;
      payload.license_no = licenseNo;
      payload.experience_years = parseInt(experienceYears) || 0;
      payload.fees_euro = parseFloat(feesEuro) || 0;
      payload.qualifications = qualifications;
      payload.experience_details = experienceDetails;
      payload.clinic_or_hospital_details = clinicDetails;
    }

    try {
      const data = await registerUser(payload);
      setSuccess(data.message);
      if (role === 'PATIENT') {
        const loginTarget = redirectTo ? `/login?redirectTo=${encodeURIComponent(redirectTo)}` : '/login';
        setTimeout(() => navigate(loginTarget), 2000);
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Registration failed.');
    } finally {
      setLoading(false);
    }
  };

  const loginLink = redirectTo ? `/login?redirectTo=${encodeURIComponent(redirectTo)}` : '/login';

  return (
    <div className="register-page" id="register-page">
      <div className="register-container">
        <div className="register-header">
          <Link to="/" className="register-logo">
            <i className="bi bi-heart-pulse-fill"></i>
            <span>Medora</span>
          </Link>
          <h1>{t('register.create_account')}</h1>
          <p>{t('register.join_subtitle')}</p>
        </div>

        {/* Role Selector — Enhanced Card Style */}
        <div className="register-role-selector" id="role-selector">
          <button
            type="button"
            className={`role-card ${role === 'PATIENT' ? 'role-card--active' : ''}`}
            onClick={() => setRole('PATIENT')}
          >
            <div className="role-card__icon-wrap">
              <i className="bi bi-person-fill"></i>
            </div>
            <div className="role-card__text">
              <span className="role-card__title">{t('register.patient')}</span>
              <span className="role-card__subtitle">{t('register.patient_subtitle')}</span>
            </div>
            {role === 'PATIENT' && (
              <div className="role-card__check">
                <i className="bi bi-check-circle-fill"></i>
              </div>
            )}
          </button>
          <button
            type="button"
            className={`role-card ${role === 'DOCTOR' ? 'role-card--active' : ''}`}
            onClick={() => setRole('DOCTOR')}
          >
            <div className="role-card__icon-wrap">
              <i className="bi bi-hospital-fill"></i>
            </div>
            <div className="role-card__text">
              <span className="role-card__title">{t('register.doctor')}</span>
              <span className="role-card__subtitle">{t('register.doctor_subtitle')}</span>
            </div>
            {role === 'DOCTOR' && (
              <div className="role-card__check">
                <i className="bi bi-check-circle-fill"></i>
              </div>
            )}
          </button>
        </div>

        {error && (
          <div className="register-alert register-alert--error">
            <i className="bi bi-exclamation-triangle-fill"></i>
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="register-alert register-alert--success">
            <i className="bi bi-check-circle-fill"></i>
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="register-form" id="register-form">
          {/* Common Fields */}
          <div className="register-section">
            <h3><i className="bi bi-person-badge"></i> {t('register.personal_info')}</h3>
            <div className="register-grid">
              <div className="register-field">
                <label htmlFor="reg-firstname">{t('register.first_name')}</label>
                <input id="reg-firstname" value={firstname} onChange={(e) => setFirstname(e.target.value)} required placeholder="Anna" />
              </div>
              <div className="register-field">
                <label htmlFor="reg-lastname">{t('register.last_name')}</label>
                <input id="reg-lastname" value={lastname} onChange={(e) => setLastname(e.target.value)} required placeholder="Müller" />
              </div>
              <div className="register-field">
                <label htmlFor="reg-email">{t('register.email')}</label>
                <input id="reg-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="anna@example.de" />
              </div>
              <div className="register-field">
                <label htmlFor="reg-password">{t('register.password')}</label>
                <input id="reg-password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={6} placeholder={t('new_password_placeholder')} />
              </div>
              <div className="register-field">
                <label htmlFor="reg-phone">{t('register.phone')}</label>
                <input id="reg-phone" value={phone} onChange={(e) => setPhone(e.target.value)} required placeholder="+49-30-1234567" />
              </div>
              <div className="register-field">
                <label htmlFor="reg-dob">{t('register.dob')}</label>
                <input id="reg-dob" type="date" value={dob} onChange={(e) => setDob(e.target.value)} required />
              </div>
              <div className="register-field">
                <label htmlFor="reg-gender">{t('register.gender')}</label>
                <select id="reg-gender" value={gender} onChange={(e) => setGender(e.target.value)}>
                  <option value="Male">{t('register.male')}</option>
                  <option value="Female">{t('register.female')}</option>
                  <option value="Other">{t('register.other')}</option>
                </select>
              </div>
            </div>
          </div>

          {/* Patient-specific Fields */}
          {role === 'PATIENT' && (
            <div className="register-section">
              <h3><i className="bi bi-house-door"></i> {t('register.address_section')}</h3>
              <div className="register-grid">
                <div className="register-field register-field--full">
                  <label htmlFor="reg-address">{t('register.home_address')}</label>
                  <input id="reg-address" value={homeAddress} onChange={(e) => setHomeAddress(e.target.value)} required placeholder="Unter den Linden 1, Berlin" />
                </div>
                <div className="register-field">
                  <label htmlFor="reg-pincode">{t('register.area_pincode')}</label>
                  <input id="reg-pincode" value={areaPincode} onChange={(e) => setAreaPincode(e.target.value)} required placeholder="10117" />
                </div>
              </div>
            </div>
          )}

          {/* Doctor-specific Fields */}
          {role === 'DOCTOR' && (
            <>
              <div className="register-section">
                <h3><i className="bi bi-award"></i> {t('register.professional_details')}</h3>
                <div className="register-grid">
                  <div className="register-field">
                    <label htmlFor="reg-degree">{t('register.degree')}</label>
                    <input id="reg-degree" value={degree} onChange={(e) => setDegree(e.target.value)} required placeholder="MD, MBBS" />
                  </div>
                  <div className="register-field">
                    <label htmlFor="reg-spec">{t('register.specialization')}</label>
                    <input id="reg-spec" value={specialization} onChange={(e) => setSpecialization(e.target.value)} required placeholder="Cardiology" />
                  </div>
                  <div className="register-field">
                    <label htmlFor="reg-license">{t('register.license_no')}</label>
                    <input id="reg-license" value={licenseNo} onChange={(e) => setLicenseNo(e.target.value)} required placeholder="DE-CAR-10001" />
                  </div>
                  <div className="register-field">
                    <label htmlFor="reg-exp">{t('register.experience_years')}</label>
                    <input id="reg-exp" type="number" min="0" value={experienceYears} onChange={(e) => setExperienceYears(e.target.value)} required placeholder="10" />
                  </div>
                  <div className="register-field">
                    <label htmlFor="reg-fees">{t('register.consultation_fee')}</label>
                    <input id="reg-fees" type="number" min="0" step="0.01" value={feesEuro} onChange={(e) => setFeesEuro(e.target.value)} required placeholder="85.00" />
                  </div>
                </div>
              </div>

              <div className="register-section">
                <h3><i className="bi bi-building"></i> {t('register.clinic_hospital')}</h3>
                <div className="register-grid">
                  <div className="register-field register-field--full">
                    <label htmlFor="reg-hospital">{t('register.hospital_address')}</label>
                    <input id="reg-hospital" value={hospitalAddress} onChange={(e) => setHospitalAddress(e.target.value)} required placeholder="Charité Universitätsmedizin, Berlin" />
                  </div>
                  <div className="register-field">
                    <label htmlFor="reg-doc-pincode">{t('register.area_pincode')}</label>
                    <input id="reg-doc-pincode" value={docPincode} onChange={(e) => setDocPincode(e.target.value)} required placeholder="10117" />
                  </div>
                  <div className="register-field register-field--full">
                    <label htmlFor="reg-quals">{t('register.qualifications')}</label>
                    <textarea id="reg-quals" value={qualifications} onChange={(e) => setQualifications(e.target.value)} placeholder="MD, Board Certified..." rows={2} />
                  </div>
                  <div className="register-field register-field--full">
                    <label htmlFor="reg-exp-det">{t('register.experience_details')}</label>
                    <textarea id="reg-exp-det" value={experienceDetails} onChange={(e) => setExperienceDetails(e.target.value)} placeholder="Clinical experience..." rows={2} />
                  </div>
                  <div className="register-field register-field--full">
                    <label htmlFor="reg-clinic-det">{t('register.clinic_details')}</label>
                    <textarea id="reg-clinic-det" value={clinicDetails} onChange={(e) => setClinicDetails(e.target.value)} placeholder="Facility description..." rows={2} />
                  </div>
                </div>
              </div>

              <div className="register-notice">
                <i className="bi bi-info-circle-fill"></i>
                <span>{t('register.doctor_notice')}</span>
              </div>
            </>
          )}

          <button type="submit" className="register-submit-btn" disabled={loading} id="register-submit">
            {loading ? (
              <><span className="spinner-border spinner-border-sm me-2"></span>{t('register.creating_account')}</>
            ) : (
              <><i className="bi bi-person-plus-fill"></i> {role === 'DOCTOR' ? t('register.create_doctor_account') : t('register.create_patient_account')}</>
            )}
          </button>
        </form>

        <div className="register-footer">
          <p>{t('register.already_have_account')} <Link to={loginLink}>{t('register.sign_in')}</Link></p>
        </div>
      </div>
    </div>
  );
}
