import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { getUserProfile, updateUserProfile } from '../api/doctorApi';
import './ProfileEdit.css';

/**
 * Edit Profile Page (/profile/edit)
 * Allows Patients and Doctors to update personal and clinic details.
 */
export default function ProfileEdit() {
  const navigate = useNavigate();
  const { user, setSession, token } = useAuth();

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Form State
  const [formData, setFormData] = useState({
    firstname: '',
    lastname: '',
    phone: '',
    dob: '',
    gender: 'Male',
    home_address: '',
    hospital_address: '',
    area_pincode: '',
    specialization: '',
    qualifications: '',
    clinic_or_hospital_details: '',
    whatsapp_notifications_enabled: false,
  });

  useEffect(() => {
    async function loadData() {
      try {
        const data = await getUserProfile();
        setFormData({
          firstname: data.firstname || '',
          lastname: data.lastname || '',
          phone: data.phone || '',
          dob: data.dob || '',
          gender: data.gender || 'Male',
          home_address: data.home_address || '',
          hospital_address: data.hospital_address || '',
          area_pincode: data.area_pincode || '',
          specialization: data.specialization || '',
          qualifications: data.qualifications || '',
          clinic_or_hospital_details: data.clinic_or_hospital_details || '',
          whatsapp_notifications_enabled: Boolean(data.whatsapp_notifications_enabled),
        });
      } catch (err) {
        console.error('Error fetching profile:', err);
        setError('Failed to load profile details.');
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const handleChange = (e) => {
    const { name, type, checked, value } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value,
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    setSaving(true);

    try {
      await updateUserProfile(formData);
      setSuccess(
        formData.whatsapp_notifications_enabled
          ? 'Profile updated! WhatsApp appointment confirmations and reschedule updates are enabled.'
          : 'Profile details updated successfully!'
      );
      if (user && token) {
        const updatedDisplayName = `${formData.firstname} ${formData.lastname}`.trim();
        setSession(token, {
          ...user,
          display_name: user.role === 'DOCTOR' ? `Dr. ${updatedDisplayName}` : updatedDisplayName,
        });
      }
    } catch (err) {
      console.error('Error updating profile:', err);
      setError(err.response?.data?.detail || 'Failed to update profile.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="profile-edit-loading">
        <div className="spinner-border text-primary" role="status"></div>
        <p className="mt-3 text-muted">Loading profile details...</p>
      </div>
    );
  }

  return (
    <div className="profile-edit-page" id="profile-edit-page">
      <div className="profile-edit-container">
        <div className="profile-edit-header">
          <div className="profile-edit-avatar">
            <i className="bi bi-person-fill"></i>
          </div>
          <h2>Edit Personal Details</h2>
          <p className="text-muted">Update your contact, location, and account details.</p>
        </div>

        {error && (
          <div className="alert alert-danger d-flex align-items-center gap-2" role="alert">
            <i className="bi bi-exclamation-triangle-fill"></i>
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="alert alert-success d-flex align-items-center gap-2" role="alert">
            <i className="bi bi-check-circle-fill"></i>
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="profile-edit-form">
          <div className="row g-3">
            <div className="col-md-6">
              <label className="form-label font-semibold">First Name</label>
              <input
                type="text"
                name="firstname"
                required
                className="form-control"
                value={formData.firstname}
                onChange={handleChange}
              />
            </div>
            <div className="col-md-6">
              <label className="form-label font-semibold">Last Name</label>
              <input
                type="text"
                name="lastname"
                required
                className="form-control"
                value={formData.lastname}
                onChange={handleChange}
              />
            </div>

            <div className="col-md-6">
              <label className="form-label font-semibold">Phone Number</label>
              <input
                type="tel"
                name="phone"
                required
                className="form-control"
                value={formData.phone}
                onChange={handleChange}
              />
            </div>

            <div className="col-md-3">
              <label className="form-label font-semibold">Date of Birth</label>
              <input
                type="date"
                name="dob"
                className="form-control"
                value={formData.dob}
                onChange={handleChange}
              />
            </div>

            <div className="col-md-3">
              <label className="form-label font-semibold">Gender</label>
              <select
                name="gender"
                className="form-select"
                value={formData.gender}
                onChange={handleChange}
              >
                <option value="Male">Male</option>
                <option value="Female">Female</option>
                <option value="Other">Other</option>
              </select>
            </div>

            {user?.role === 'PATIENT' && (
              <>
                <div className="col-md-8">
                  <label className="form-label font-semibold">Home Address</label>
                  <input
                    type="text"
                    name="home_address"
                    className="form-control"
                    value={formData.home_address}
                    onChange={handleChange}
                  />
                </div>
                <div className="col-md-4">
                  <label className="form-label font-semibold">Postal Code (Pincode)</label>
                  <input
                    type="text"
                    name="area_pincode"
                    className="form-control"
                    value={formData.area_pincode}
                    onChange={handleChange}
                  />
                </div>
                <div className="col-12 mt-3">
                  <div className="p-3 rounded border bg-light">
                    <div className="form-check">
                      <input
                        className="form-check-input"
                        type="checkbox"
                        id="profile-whatsapp-optin"
                        name="whatsapp_notifications_enabled"
                        checked={Boolean(formData.whatsapp_notifications_enabled)}
                        onChange={handleChange}
                      />
                      <label className="form-check-label fw-semibold" htmlFor="profile-whatsapp-optin">
                        <i className="bi bi-whatsapp text-success me-2"></i>
                        Receive appointment confirmations and reschedule updates on WhatsApp
                      </label>
                    </div>
                    <small className="text-muted d-block mt-1 ms-4">
                      Messages will be sent to your saved mobile number ({formData.phone || 'add phone above'}). You can opt out at any time.
                    </small>
                  </div>
                </div>
              </>
            )}

            {user?.role === 'DOCTOR' && (
              <>
                <div className="col-md-6">
                  <label className="form-label font-semibold">Specialization</label>
                  <input
                    type="text"
                    name="specialization"
                    className="form-control"
                    value={formData.specialization}
                    onChange={handleChange}
                  />
                </div>
                <div className="col-md-6">
                  <label className="form-label font-semibold">Postal Code (Pincode)</label>
                  <input
                    type="text"
                    name="area_pincode"
                    className="form-control"
                    value={formData.area_pincode}
                    onChange={handleChange}
                  />
                </div>
                <div className="col-12">
                  <label className="form-label font-semibold">Clinic / Hospital Address</label>
                  <input
                    type="text"
                    name="hospital_address"
                    className="form-control"
                    value={formData.hospital_address}
                    onChange={handleChange}
                  />
                </div>
                <div className="col-12">
                  <label className="form-label font-semibold">Qualifications</label>
                  <input
                    type="text"
                    name="qualifications"
                    className="form-control"
                    value={formData.qualifications}
                    onChange={handleChange}
                  />
                </div>
                <div className="col-12">
                  <label className="form-label font-semibold">Clinic & Facilities Overview</label>
                  <textarea
                    name="clinic_or_hospital_details"
                    rows="3"
                    className="form-control"
                    value={formData.clinic_or_hospital_details}
                    onChange={handleChange}
                  ></textarea>
                </div>
              </>
            )}
          </div>

          <div className="profile-edit-actions mt-4 d-flex justify-content-between align-items-center">
            <Link
              to={user?.role === 'DOCTOR' ? '/doctor/dashboard' : '/patient/dashboard'}
              className="btn btn-outline-secondary"
            >
              <i className="bi bi-arrow-left me-1"></i> Back to Dashboard
            </Link>

            <button type="submit" className="btn btn-primary px-4" disabled={saving}>
              {saving ? (
                <>
                  <span className="spinner-border spinner-border-sm me-2"></span>
                  Saving Changes...
                </>
              ) : (
                <>
                  <i className="bi bi-check-lg me-1"></i> Save Changes
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
