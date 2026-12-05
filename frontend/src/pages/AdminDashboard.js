import React, { useState, useEffect, useCallback, useMemo } from 'react';
import {
  getPendingDoctors,
  getApprovedDoctors,
  getRejectedDoctors,
  approveDoctor,
  rejectDoctor,
  getAllUsers,
  toggleUserStatus,
  adminCreateUser,
  adminUpdateUser,
  adminDeleteUser,
  getDoctorReports,
  getAdminAds,
  createAd,
  updateAd,
  deleteAd,
} from '../api/doctorApi';
import EmptyState from '../components/EmptyState';
import './AdminDashboard.css';

const TABS = [
  { key: 'pending', label: 'Inbox', icon: 'bi-inbox-fill' },
  { key: 'approved', label: 'Approved Docs', icon: 'bi-check-circle-fill' },
  { key: 'users', label: 'User Management', icon: 'bi-people-fill' },
  { key: 'reports', label: 'Reports & Analytics', icon: 'bi-bar-chart-line-fill' },
  { key: 'ads', label: 'Ads Management', icon: 'bi-megaphone-fill' },
];

export default function AdminDashboard() {
  const [activeTab, setActiveTab] = useState('pending');
  const [pending, setPending] = useState([]);
  const [approved, setApproved] = useState([]);
  const [rejected, setRejected] = useState([]);
  const [users, setUsers] = useState([]);
  const [reports, setReports] = useState([]);
  const [ads, setAds] = useState([]);
  const [loading, setLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(null);
  const [message, setMessage] = useState({ text: '', type: '' });

  // Search Filters for Inbox and Approved views
  const [pendingSearchTerm, setPendingSearchTerm] = useState('');
  const [approvedSearchTerm, setApprovedSearchTerm] = useState('');

  // Doctor Approval Modal with Verification File Upload
  const [approveConfirmDoc, setApproveConfirmDoc] = useState(null);
  const [approvalFile, setApprovalFile] = useState(null);

  // User Management Filter & Modals
  const [userSearchTerm, setUserSearchTerm] = useState('');
  const [userRoleSubTab, setUserRoleSubTab] = useState('PATIENT'); // 'PATIENT' or 'DOCTOR'
  const [showAddUserModal, setShowAddUserModal] = useState(false);
  const [editUser, setEditUser] = useState(null);
  const [deleteConfirmUser, setDeleteConfirmUser] = useState(null);

  // User Form State
  const [userForm, setUserForm] = useState({
    email: '',
    password: '',
    role: 'PATIENT',
    is_active: true,
    disable_reason_message: '',
    firstname: '',
    lastname: '',
    phone: '',
    gender: 'Male',
    dob: '',
    home_address: '',
    hospital_address: '',
    area_pincode: '',
    degree: 'MBBS, MD',
    specialization: 'General Medicine',
    license_no: '',
    experience_years: 5,
    fees_euro: 80,
    qualifications: '',
    experience_details: '',
    clinic_or_hospital_details: '',
  });

  // Ads Modals & State
  const [showAdModal, setShowAdModal] = useState(false);
  const [editAd, setEditAd] = useState(null);
  const [deleteConfirmAd, setDeleteConfirmAd] = useState(null);
  const [adForm, setAdForm] = useState({
    title: '',
    image_url: '',
    target_link: '',
    placement_location: 'HOME_LEFT',
    is_active: true,
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [p, a, r, u, rep, adList] = await Promise.all([
        getPendingDoctors().catch(() => []),
        getApprovedDoctors().catch(() => []),
        getRejectedDoctors().catch(() => []),
        getAllUsers().catch(() => []),
        getDoctorReports().catch(() => []),
        getAdminAds().catch(() => []),
      ]);
      setPending(p || []);
      setApproved(a || []);
      setRejected(r || []);
      setUsers(u || []);
      setReports(rep || []);
      setAds(adList || []);
    } catch (err) {
      console.error('Failed to load admin dashboard data:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const showMessage = (text, type = 'success') => {
    setMessage({ text, type });
    setTimeout(() => setMessage({ text: '', type: '' }), 4500);
  };

  // --- Doctor Approval Actions ---
  const handleOpenApproveModal = (doc) => {
    setApproveConfirmDoc(doc);
    setApprovalFile(null);
  };

  const handleConfirmApprovalSubmit = async (e) => {
    e.preventDefault();
    if (!approveConfirmDoc) return;

    setActionLoading(`approve-doc-${approveConfirmDoc.id}`);
    try {
      const res = await approveDoctor(approveConfirmDoc.id, approvalFile);
      showMessage(res.message);
      setApproveConfirmDoc(null);
      setApprovalFile(null);
      loadData();
    } catch (err) {
      showMessage(err.response?.data?.detail || 'Failed to approve doctor.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  const handleReject = async (doctorId) => {
    setActionLoading(doctorId);
    try {
      await rejectDoctor(doctorId);
      showMessage('Doctor registration rejected.', 'warning');
      loadData();
    } catch (err) {
      showMessage(err.response?.data?.detail || 'Failed to reject doctor.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  // --- User Management Actions ---
  const handleToggleStatus = async (userId) => {
    setActionLoading(userId);
    try {
      const res = await toggleUserStatus(userId);
      showMessage(res.message);
      loadData();
    } catch (err) {
      showMessage(err.response?.data?.detail || 'Failed to toggle user status.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  const handleOpenAddUser = (role = 'PATIENT') => {
    setUserForm({
      email: '',
      password: '',
      role: role,
      is_active: true,
      disable_reason_message: '',
      firstname: '',
      lastname: '',
      phone: '',
      gender: 'Male',
      dob: '1990-01-01',
      home_address: '',
      hospital_address: '',
      area_pincode: '10117',
      degree: 'MBBS, MD',
      specialization: 'General Medicine',
      license_no: '',
      experience_years: 5,
      fees_euro: 80,
      qualifications: 'Board Certified Specialist',
      experience_details: 'Extensive clinical experience.',
      clinic_or_hospital_details: 'Equipped with modern facilities.',
    });
    setShowAddUserModal(true);
  };

  const handleCreateUserSave = async (e) => {
    e.preventDefault();
    setActionLoading('save-user');
    try {
      await adminCreateUser(userForm);
      showMessage(`New ${userForm.role} account created successfully!`);
      setShowAddUserModal(false);
      loadData();
    } catch (err) {
      showMessage(err.response?.data?.detail || 'Failed to create user.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  const handleOpenEditUser = (u) => {
    setEditUser(u);
    setUserForm({
      email: u.email || '',
      password: '',
      role: u.role || 'PATIENT',
      is_active: u.is_active,
      disable_reason_message: u.disable_reason_message || '',
      firstname: u.firstname || (u.display_name ? u.display_name.split(' ')[0] : ''),
      lastname: u.lastname || (u.display_name ? u.display_name.split(' ').slice(1).join(' ') : ''),
      phone: u.phone || '',
      gender: u.gender || 'Male',
      dob: u.dob || '',
      home_address: u.home_address || '',
      hospital_address: u.hospital_address || '',
      area_pincode: u.area_pincode || '',
      degree: u.degree || '',
      specialization: u.specialization || '',
      license_no: u.license_no || '',
      experience_years: u.experience_years || 0,
      fees_euro: u.fees_euro || 0,
      qualifications: u.qualifications || '',
      experience_details: u.experience_details || '',
      clinic_or_hospital_details: u.clinic_or_hospital_details || '',
    });
  };

  const handleEditUserSave = async (e) => {
    e.preventDefault();
    if (!editUser) return;
    setActionLoading(`edit-user-${editUser.id}`);
    try {
      const payload = { ...userForm };
      if (!payload.password) delete payload.password;
      await adminUpdateUser(editUser.id, payload);
      showMessage('User details and account instructions updated successfully!');
      setEditUser(null);
      loadData();
    } catch (err) {
      showMessage(err.response?.data?.detail || 'Failed to update user.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  const handleDeleteUserConfirm = async () => {
    if (!deleteConfirmUser) return;
    setActionLoading(`del-user-${deleteConfirmUser.id}`);
    try {
      const res = await adminDeleteUser(deleteConfirmUser.id);
      showMessage(res.message, res.soft_delete ? 'warning' : 'success');
      setDeleteConfirmUser(null);
      loadData();
    } catch (err) {
      showMessage(err.response?.data?.detail || 'Failed to delete user.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  // --- Analytics & Reports Actions ---
  const handleExportCSV = () => {
    if (!reports || reports.length === 0) {
      showMessage('No report data available to export.', 'warning');
      return;
    }

    const headers = [
      'Doctor ID',
      'Doctor Name',
      'Email',
      'Phone',
      'Specialization',
      'Hospital Address',
      'Fee (€)',
      'Total Appointments',
      'Approved',
      'Rejected',
      'Pending',
      'Cancelled',
      'Estimated Revenue (€)',
    ];

    const csvRows = [
      headers.join(','),
      ...reports.map((r) =>
        [
          r.doctor_id,
          `"${r.doctor_name.replace(/"/g, '""')}"`,
          `"${r.email}"`,
          `"${r.phone}"`,
          `"${r.specialization}"`,
          `"${(r.hospital_address || '').replace(/"/g, '""')}"`,
          r.fees_euro,
          r.total_appointments,
          r.approved_count,
          r.rejected_count,
          r.pending_count,
          r.cancelled_count,
          r.estimated_revenue,
        ].join(',')
      ),
    ];

    const csvString = csvRows.join('\n');
    const blob = new Blob([csvString], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `Doctor_Analytics_Report_${new Date().toISOString().slice(0, 10)}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    showMessage('Doctor report CSV downloaded successfully!');
  };

  // --- Ads Management Actions ---
  const handleOpenAddAd = () => {
    setEditAd(null);
    setAdForm({
      title: '',
      image_url: '',
      target_link: 'https://',
      placement_location: 'HOME_LEFT',
      is_active: true,
    });
    setShowAdModal(true);
  };

  const handleOpenEditAd = (adItem) => {
    setEditAd(adItem);
    setAdForm({
      title: adItem.title,
      image_url: adItem.image_url,
      target_link: adItem.target_link,
      placement_location: adItem.placement_location,
      is_active: adItem.is_active,
    });
    setShowAdModal(true);
  };

  const handleSaveAd = async (e) => {
    e.preventDefault();
    setActionLoading('save-ad');
    try {
      if (editAd) {
        await updateAd(editAd.id, adForm);
        showMessage('Advertisement updated successfully!');
      } else {
        await createAd(adForm);
        showMessage('New advertisement created successfully!');
      }
      setShowAdModal(false);
      setEditAd(null);
      loadData();
    } catch (err) {
      showMessage(err.response?.data?.detail || 'Failed to save ad.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  const handleToggleAdStatus = async (adItem) => {
    setActionLoading(`toggle-ad-${adItem.id}`);
    try {
      await updateAd(adItem.id, { is_active: !adItem.is_active });
      showMessage(`Ad '${adItem.title}' ${!adItem.is_active ? 'activated' : 'deactivated'}.`);
      loadData();
    } catch (err) {
      showMessage(err.response?.data?.detail || 'Failed to update ad status.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  const handleDeleteAdConfirm = async () => {
    if (!deleteConfirmAd) return;
    setActionLoading(`del-ad-${deleteConfirmAd.id}`);
    try {
      await deleteAd(deleteConfirmAd.id);
      showMessage('Advertisement deleted successfully.');
      setDeleteConfirmAd(null);
      loadData();
    } catch (err) {
      showMessage(err.response?.data?.detail || 'Failed to delete ad.', 'error');
    } finally {
      setActionLoading(null);
    }
  };

  // --- Real-time Filtered Lists ---
  const filteredPending = useMemo(() => {
    const term = pendingSearchTerm.toLowerCase().trim();
    if (!term) return pending;
    return pending.filter(
      (d) =>
        `${d.firstname} ${d.lastname}`.toLowerCase().includes(term) ||
        d.email.toLowerCase().includes(term) ||
        d.specialization.toLowerCase().includes(term) ||
        (d.license_no && d.license_no.toLowerCase().includes(term))
    );
  }, [pending, pendingSearchTerm]);

  const filteredApproved = useMemo(() => {
    const term = approvedSearchTerm.toLowerCase().trim();
    if (!term) return approved;
    return approved.filter(
      (d) =>
        `${d.firstname} ${d.lastname}`.toLowerCase().includes(term) ||
        d.email.toLowerCase().includes(term) ||
        d.specialization.toLowerCase().includes(term) ||
        (d.hospital_address && d.hospital_address.toLowerCase().includes(term))
    );
  }, [approved, approvedSearchTerm]);

  const filteredUsers = useMemo(() => {
    return users.filter((u) => {
      const matchRole = userRoleSubTab === 'ALL' || u.role === userRoleSubTab;
      const term = userSearchTerm.toLowerCase().trim();
      const matchSearch =
        !term ||
        u.email.toLowerCase().includes(term) ||
        (u.display_name && u.display_name.toLowerCase().includes(term)) ||
        (u.phone && u.phone.includes(term)) ||
        (u.specialization && u.specialization.toLowerCase().includes(term));
      return matchRole && matchSearch;
    });
  }, [users, userRoleSubTab, userSearchTerm]);

  const totalRevenue = useMemo(() => {
    return reports.reduce((acc, curr) => acc + parseFloat(curr.estimated_revenue || 0), 0);
  }, [reports]);

  const totalAppts = useMemo(() => {
    return reports.reduce((acc, curr) => acc + (curr.total_appointments || 0), 0);
  }, [reports]);

  const maxAppointmentsCount = useMemo(() => {
    if (!reports.length) return 1;
    return Math.max(...reports.map((r) => r.total_appointments || 0), 1);
  }, [reports]);

  // --- RENDER METHODS ---

  const renderDoctorApprovalGrid = (doctorList, folder = 'pending') => {
    const searchTerm = folder === 'pending' ? pendingSearchTerm : approvedSearchTerm;
    const setSearchTerm = folder === 'pending' ? setPendingSearchTerm : setApprovedSearchTerm;

    return (
      <div className="admin-inbox-wrapper">
        {/* Real-time Search Input Bar above Inbox / Approved list */}
        <div className="admin-sub-header mb-4">
          <div className="admin-search-box w-100 max-w-md">
            <i className="bi bi-search"></i>
            <input
              type="text"
              placeholder={`Filter ${folder} doctors by name, email, specialization...`}
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              id={`search-${folder}-input`}
            />
          </div>
          <span className="text-muted small">Showing {doctorList.length} doctor profile(s)</span>
        </div>

        <div className="admin-doctor-grid">
          {doctorList.length === 0 ? (
            <div className="w-100">
              <EmptyState
                title="No Doctors Registered Yet"
                description="Your database is currently empty. Wait for doctors to register, or manually add a new doctor to get started."
                icon="bi-hospital"
                actionButton={{
                  label: 'Add Doctor',
                  icon: 'bi-person-plus-fill',
                  onClick: () => handleOpenAddUser('DOCTOR'),
                }}
              />
            </div>
          ) : (
            doctorList.map((doc) => (
              <div className="admin-doctor-card" key={doc.id} id={`doctor-card-${doc.id}`}>
                <div className="adc-header">
                  <div className="adc-avatar">
                    <span>{doc.firstname ? doc.firstname[0] : 'D'}{doc.lastname ? doc.lastname[0] : 'R'}</span>
                  </div>
                  <div className="adc-info">
                    <h3>Dr. {doc.firstname} {doc.lastname}</h3>
                    <span className="adc-spec">{doc.specialization}</span>
                  </div>
                  <span className={`adc-status adc-status--${folder}`}>
                    {folder.toUpperCase()}
                  </span>
                </div>

                <div className="adc-details">
                  <div className="adc-detail"><i className="bi bi-envelope"></i><span>{doc.email}</span></div>
                  <div className="adc-detail"><i className="bi bi-telephone"></i><span>{doc.phone}</span></div>
                  <div className="adc-detail"><i className="bi bi-geo-alt"></i><span>{doc.hospital_address}</span></div>
                  <div className="adc-detail"><i className="bi bi-mortarboard"></i><span>{doc.degree}</span></div>
                  <div className="adc-detail"><i className="bi bi-award"></i><span>{doc.qualifications}</span></div>
                  <div className="adc-detail"><i className="bi bi-clock-history"></i><span>{doc.experience_years} years exp</span></div>
                  <div className="adc-detail"><i className="bi bi-currency-euro"></i><span>€{doc.fees_euro}</span></div>
                  {doc.approval_document_url && (
                    <div className="adc-detail text-emerald fw-bold">
                      <i className="bi bi-file-earmark-check-fill"></i>
                      <a href={`http://localhost:8000${doc.approval_document_url}`} target="_blank" rel="noopener noreferrer" className="text-emerald text-decoration-none">
                        View Verified Doc
                      </a>
                    </div>
                  )}
                </div>

                {folder === 'pending' && (
                  <div className="adc-actions">
                    <button
                      className="adc-btn adc-btn--approve"
                      onClick={() => handleOpenApproveModal(doc)}
                      disabled={actionLoading === doc.id}
                      id={`approve-btn-${doc.id}`}
                    >
                      <i className="bi bi-file-earmark-arrow-up-fill me-1"></i>
                      Approve Doctor
                    </button>
                    <button
                      className="adc-btn adc-btn--reject"
                      onClick={() => handleReject(doc.id)}
                      disabled={actionLoading === doc.id}
                      id={`reject-btn-${doc.id}`}
                    >
                      <i className="bi bi-x-lg me-1"></i>
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    );
  };

  const renderUsersManagementSection = () => (
    <div className="admin-user-mgmt-container">
      <div className="admin-sub-header">
        <div className="admin-role-tabs">
          <button
            className={`admin-role-tab ${userRoleSubTab === 'PATIENT' ? 'admin-role-tab--active' : ''}`}
            onClick={() => setUserRoleSubTab('PATIENT')}
            id="tab-patients-list"
          >
            <i className="bi bi-person-heart me-2"></i>
            Patients Table ({users.filter((u) => u.role === 'PATIENT').length})
          </button>
          <button
            className={`admin-role-tab ${userRoleSubTab === 'DOCTOR' ? 'admin-role-tab--active' : ''}`}
            onClick={() => setUserRoleSubTab('DOCTOR')}
            id="tab-doctors-list"
          >
            <i className="bi bi-hospital me-2"></i>
            Doctors Table ({users.filter((u) => u.role === 'DOCTOR').length})
          </button>
          <button
            className={`admin-role-tab ${userRoleSubTab === 'ALL' ? 'admin-role-tab--active' : ''}`}
            onClick={() => setUserRoleSubTab('ALL')}
            id="tab-all-users-list"
          >
            <i className="bi bi-people me-2"></i>
            All Users ({users.length})
          </button>
        </div>

        <div className="admin-mgmt-actions">
          <div className="admin-search-box">
            <i className="bi bi-search"></i>
            <input
              type="text"
              placeholder="Search by name, email, phone..."
              value={userSearchTerm}
              onChange={(e) => setUserSearchTerm(e.target.value)}
              id="user-search-input"
            />
          </div>
          <button
            className="admin-btn-primary"
            onClick={() => handleOpenAddUser(userRoleSubTab === 'DOCTOR' ? 'DOCTOR' : 'PATIENT')}
            id="add-new-user-btn"
          >
            <i className="bi bi-person-plus-fill me-2"></i>
            Add New {userRoleSubTab === 'DOCTOR' ? 'Doctor' : 'User'}
          </button>
        </div>
      </div>

      <div className="admin-table-card">
        <div className="table-responsive">
          <table className="admin-data-table" id="users-crud-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>Email</th>
                <th>Phone</th>
                <th>Role</th>
                {userRoleSubTab === 'DOCTOR' && <th>Specialization</th>}
                {userRoleSubTab === 'DOCTOR' && <th>Fee (€)</th>}
                {userRoleSubTab === 'PATIENT' && <th>Pincode</th>}
                <th>Status</th>
                <th>Disable Instructions</th>
                <th>Created Date</th>
                <th className="text-end">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredUsers.length === 0 ? (
                <tr>
                  <td colSpan="11" className="text-center py-4 text-muted">
                    <i className="bi bi-emoji-neutral me-2"></i>
                    No user records found matching criteria.
                  </td>
                </tr>
              ) : (
                filteredUsers.map((u) => (
                  <tr key={u.id} id={`user-row-${u.id}`}>
                    <td><strong>#{u.id}</strong></td>
                    <td className="ut-name">
                      <div className="ut-avatar-cell">
                        <div className={`ut-avatar ut-avatar--${u.role.toLowerCase()}`}>
                          {u.display_name ? u.display_name[0] : 'U'}
                        </div>
                        <div>
                          <div className="ut-display-name">{u.display_name || '—'}</div>
                          {u.approval_status && (
                            <span className={`ut-approval ut-approval--${u.approval_status.toLowerCase()}`}>
                              {u.approval_status}
                            </span>
                          )}
                        </div>
                      </div>
                    </td>
                    <td>{u.email}</td>
                    <td>{u.phone || '—'}</td>
                    <td>
                      <span className={`ut-role ut-role--${u.role.toLowerCase()}`}>{u.role}</span>
                    </td>
                    {userRoleSubTab === 'DOCTOR' && <td>{u.specialization || '—'}</td>}
                    {userRoleSubTab === 'DOCTOR' && <td>€{u.fees_euro || '0.00'}</td>}
                    {userRoleSubTab === 'PATIENT' && <td>{u.area_pincode || '—'}</td>}
                    <td>
                      <button
                        className={`ut-status-badge ${u.is_active ? 'ut-status--active' : 'ut-status--inactive'}`}
                        onClick={() => handleToggleStatus(u.id)}
                        disabled={u.role === 'ADMIN'}
                        title="Click to toggle active state"
                        id={`toggle-status-${u.id}`}
                      >
                        {u.is_active ? 'Active' : 'Disabled'}
                      </button>
                    </td>
                    <td className="text-muted small max-w-xs text-truncate">
                      {!u.is_active && u.disable_reason_message ? (
                        <span title={u.disable_reason_message} className="text-danger">
                          <i className="bi bi-chat-quote-fill me-1"></i>
                          {u.disable_reason_message}
                        </span>
                      ) : '—'}
                    </td>
                    <td>{u.created_at ? new Date(u.created_at).toLocaleDateString() : '—'}</td>
                    <td className="text-end">
                      <div className="btn-group">
                        <button
                          className="btn btn-sm btn-outline-primary"
                          onClick={() => handleOpenEditUser(u)}
                          title="Edit User & Instructions"
                          id={`edit-user-btn-${u.id}`}
                        >
                          <i className="bi bi-pencil"></i>
                        </button>
                        <button
                          className="btn btn-sm btn-outline-danger"
                          onClick={() => setDeleteConfirmUser(u)}
                          disabled={u.role === 'ADMIN'}
                          title={u.role === 'ADMIN' ? 'Cannot delete admin' : 'Delete User'}
                          id={`delete-user-btn-${u.id}`}
                        >
                          <i className="bi bi-trash"></i>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  const renderReportsSection = () => (
    <div className="admin-reports-container">
      <div className="admin-kpi-grid">
        <div className="admin-kpi-card">
          <div className="kpi-icon kpi-icon--revenue"><i className="bi bi-currency-euro"></i></div>
          <div className="kpi-info">
            <span className="kpi-label">Platform Estimated Revenue</span>
            <h2 className="kpi-value">€{totalRevenue.toFixed(2)}</h2>
            <span className="kpi-sub font-monospace">Based on approved appointments</span>
          </div>
        </div>

        <div className="admin-kpi-card">
          <div className="kpi-icon kpi-icon--appts"><i className="bi bi-calendar2-check-fill"></i></div>
          <div className="kpi-info">
            <span className="kpi-label">Total Appointments</span>
            <h2 className="kpi-value">{totalAppts}</h2>
            <span className="kpi-sub">Across all registered doctors</span>
          </div>
        </div>

        <div className="admin-kpi-card">
          <div className="kpi-icon kpi-icon--top"><i className="bi bi-trophy-fill"></i></div>
          <div className="kpi-info">
            <span className="kpi-label">Top Performing Doctor</span>
            <h2 className="kpi-value kpi-value--small">
              {reports.length > 0 ? reports[0].doctor_name : 'N/A'}
            </h2>
            <span className="kpi-sub">
              {reports.length > 0 ? `${reports[0].total_appointments} appointments (€${reports[0].estimated_revenue})` : 'No data'}
            </span>
          </div>
        </div>
      </div>

      <div className="admin-chart-card">
        <div className="chart-header">
          <div>
            <h3><i className="bi bi-graph-up-arrow me-2 text-primary"></i> Doctor Appointment Volume Analysis</h3>
            <p className="text-muted small mb-0">Visual comparison of total and approved appointment volumes per doctor</p>
          </div>
          <button className="admin-btn-secondary" onClick={handleExportCSV} id="export-csv-btn">
            <i className="bi bi-download me-2"></i>
            Download Report (CSV)
          </button>
        </div>

        <div className="chart-body">
          {reports.length === 0 ? (
            <div className="text-center py-5 text-muted">No analytical data available.</div>
          ) : (
            <div className="svg-chart-wrapper">
              {reports.slice(0, 10).map((r) => {
                const totalPct = Math.round((r.total_appointments / maxAppointmentsCount) * 100);
                const approvedPct = Math.round((r.approved_count / maxAppointmentsCount) * 100);
                return (
                  <div className="svg-chart-row" key={r.doctor_id}>
                    <div className="chart-doc-label">
                      <strong>{r.doctor_name}</strong>
                      <span className="chart-doc-spec">{r.specialization}</span>
                    </div>

                    <div className="chart-bar-track">
                      <div
                        className="chart-bar chart-bar--total"
                        style={{ width: `${Math.max(totalPct, 4)}%` }}
                        title={`Total: ${r.total_appointments}`}
                      >
                        <span className="bar-val">{r.total_appointments}</span>
                      </div>
                      <div
                        className="chart-bar chart-bar--approved"
                        style={{ width: `${Math.max(approvedPct, 2)}%` }}
                        title={`Approved: ${r.approved_count}`}
                      >
                        {r.approved_count > 0 && <span className="bar-val">{r.approved_count}</span>}
                      </div>
                    </div>

                    <div className="chart-revenue-tag">
                      €{parseFloat(r.estimated_revenue).toFixed(0)}
                    </div>
                  </div>
                );
              })}

              <div className="chart-legend mt-4">
                <span className="legend-item"><span className="legend-box legend-box--total"></span> Total Appointments</span>
                <span className="legend-item"><span className="legend-box legend-box--approved"></span> Approved Appointments</span>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="admin-table-card mt-4">
        <div className="card-header bg-transparent border-0 d-flex justify-content-between align-items-center py-3">
          <h4 className="mb-0"><i className="bi bi-table me-2"></i> Doctor Performance Breakdown Table</h4>
          <span className="badge bg-secondary">{reports.length} Doctors Listed</span>
        </div>
        <div className="table-responsive">
          <table className="admin-data-table" id="doctor-reports-table">
            <thead>
              <tr>
                <th>Doctor Name</th>
                <th>Specialization</th>
                <th>Fee (€)</th>
                <th>Total Appts</th>
                <th>Approved</th>
                <th>Rejected</th>
                <th>Pending</th>
                <th>Cancelled</th>
                <th>Est. Revenue</th>
              </tr>
            </thead>
            <tbody>
              {reports.map((r) => (
                <tr key={r.doctor_id}>
                  <td><strong>{r.doctor_name}</strong></td>
                  <td>{r.specialization}</td>
                  <td>€{r.fees_euro}</td>
                  <td><span className="badge bg-primary rounded-pill">{r.total_appointments}</span></td>
                  <td><span className="text-success fw-bold">{r.approved_count}</span></td>
                  <td><span className="text-danger">{r.rejected_count}</span></td>
                  <td><span className="text-warning">{r.pending_count}</span></td>
                  <td><span className="text-muted">{r.cancelled_count}</span></td>
                  <td className="fw-bold text-emerald">€{parseFloat(r.estimated_revenue).toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  const renderAdsSection = () => (
    <div className="admin-ads-container">
      <div className="admin-sub-header">
        <div>
          <h3><i className="bi bi-megaphone-fill me-2 text-primary"></i> Promotional Ads Engine</h3>
          <p className="text-muted small mb-0">Manage website promotional banners and target redirect campaigns</p>
        </div>
        <button className="admin-btn-primary" onClick={handleOpenAddAd} id="create-ad-btn">
          <i className="bi bi-plus-circle-fill me-2"></i>
          Create New Ad Campaign
        </button>
      </div>

      <div className="admin-table-card">
        <div className="table-responsive">
          <table className="admin-data-table" id="ads-crud-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Ad Banner Preview</th>
                <th>Title</th>
                <th>Placement Location</th>
                <th>Target Link</th>
                <th>Status</th>
                <th>Created Date</th>
                <th className="text-end">Actions</th>
              </tr>
            </thead>
            <tbody>
              {ads.length === 0 ? (
                <tr>
                  <td colSpan="8" className="text-center py-4 text-muted">
                    No active advertisements created yet. Click "Create New Ad Campaign" to get started.
                  </td>
                </tr>
              ) : (
                ads.map((adItem) => (
                  <tr key={adItem.id} id={`ad-row-${adItem.id}`}>
                    <td><strong>#{adItem.id}</strong></td>
                    <td>
                      <div className="ad-table-img-box">
                        <img src={adItem.image_url} alt={adItem.title} onError={(e) => { e.target.src = 'https://via.placeholder.com/150x80?text=No+Image'; }} />
                      </div>
                    </td>
                    <td><strong>{adItem.title}</strong></td>
                    <td>
                      <span className={`ad-loc-badge ad-loc-badge--${adItem.placement_location.toLowerCase().replace('_', '-')}`}>
                        {adItem.placement_location}
                      </span>
                    </td>
                    <td>
                      <a href={adItem.target_link} target="_blank" rel="noopener noreferrer" className="ad-target-link">
                        {adItem.target_link} <i className="bi bi-box-arrow-up-right ms-1"></i>
                      </a>
                    </td>
                    <td>
                      <button
                        className={`ut-status-badge ${adItem.is_active ? 'ut-status--active' : 'ut-status--inactive'}`}
                        onClick={() => handleToggleAdStatus(adItem)}
                        id={`toggle-ad-status-${adItem.id}`}
                      >
                        {adItem.is_active ? 'Active' : 'Inactive'}
                      </button>
                    </td>
                    <td>{new Date(adItem.created_at).toLocaleDateString()}</td>
                    <td className="text-end">
                      <div className="btn-group">
                        <button className="btn btn-sm btn-outline-primary" onClick={() => handleOpenEditAd(adItem)} id={`edit-ad-${adItem.id}`}>
                          <i className="bi bi-pencil"></i>
                        </button>
                        <button className="btn btn-sm btn-outline-danger" onClick={() => setDeleteConfirmAd(adItem)} id={`delete-ad-${adItem.id}`}>
                          <i className="bi bi-trash"></i>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );

  return (
    <div className="admin-dashboard" id="admin-dashboard">
      <div className="admin-dashboard__header">
        <div>
          <h1><i className="bi bi-speedometer2"></i> Admin Executive Portal</h1>
          <p>Full control over platform users, doctor approvals, analytics reports & ad management</p>
        </div>
        <div className="admin-stats">
          <div className="admin-stat">
            <span className="admin-stat__value">{pending.length}</span>
            <span className="admin-stat__label">Pending Registrations</span>
          </div>
          <div className="admin-stat">
            <span className="admin-stat__value">{users.length}</span>
            <span className="admin-stat__label">Total Users</span>
          </div>
          <div className="admin-stat">
            <span className="admin-stat__value">€{totalRevenue.toFixed(0)}</span>
            <span className="admin-stat__label">Est. Revenue</span>
          </div>
        </div>
      </div>

      {message.text && (
        <div className={`admin-message admin-message--${message.type}`} role="alert">
          <i className={`bi ${message.type === 'error' ? 'bi-exclamation-triangle-fill' : message.type === 'warning' ? 'bi-exclamation-circle-fill' : 'bi-check-circle-fill'} me-2`}></i>
          {message.text}
        </div>
      )}

      <div className="admin-tabs">
        {TABS.map((tab) => (
          <button
            key={tab.key}
            className={`admin-tab ${activeTab === tab.key ? 'admin-tab--active' : ''}`}
            onClick={() => setActiveTab(tab.key)}
            id={`tab-${tab.key}`}
          >
            <i className={`bi ${tab.icon} me-2`}></i>
            {tab.label}
            {tab.key === 'pending' && pending.length > 0 && (
              <span className="admin-tab__badge">{pending.length}</span>
            )}
          </button>
        ))}
      </div>

      <div className="admin-content">
        {loading ? (
          <div className="admin-loading py-5 text-center">
            <div className="spinner-border text-primary" role="status"></div>
            <span className="ms-2">Loading administrative data...</span>
          </div>
        ) : (
          <>
            {activeTab === 'pending' && renderDoctorApprovalGrid(filteredPending, 'pending')}
            {activeTab === 'approved' && renderDoctorApprovalGrid(filteredApproved, 'approved')}
            {activeTab === 'users' && renderUsersManagementSection()}
            {activeTab === 'reports' && renderReportsSection()}
            {activeTab === 'ads' && renderAdsSection()}
          </>
        )}
      </div>

      {/* APPROVE DOCTOR MODAL WITH FILE ATTACHMENT */}
      {approveConfirmDoc && (
        <div className="admin-modal-overlay" onClick={() => setApproveConfirmDoc(null)}>
          <div className="admin-modal" onClick={(e) => e.stopPropagation()} id="approve-doctor-modal">
            <div className="admin-modal__header bg-success text-white">
              <h2><i className="bi bi-file-earmark-check-fill me-2"></i> Approve Dr. {approveConfirmDoc.firstname} {approveConfirmDoc.lastname}</h2>
              <button className="admin-modal__close text-white" onClick={() => setApproveConfirmDoc(null)}>
                <i className="bi bi-x-lg"></i>
              </button>
            </div>

            <form onSubmit={handleConfirmApprovalSubmit}>
              <div className="admin-modal__body">
                <div className="alert alert-info py-2 small">
                  <i className="bi bi-info-circle-fill me-1"></i>
                  Attach an official verification document (License, Certificate Photo, PDF, or DOC) to record approval evidence in database.
                </div>

                <div className="mb-3">
                  <label className="form-label font-weight-bold">Doctor Profile Summary</label>
                  <div className="p-3 rounded bg-dark border border-secondary text-light small">
                    <div><strong>Specialization:</strong> {approveConfirmDoc.specialization}</div>
                    <div><strong>Email:</strong> {approveConfirmDoc.email}</div>
                    <div><strong>Hospital:</strong> {approveConfirmDoc.hospital_address}</div>
                  </div>
                </div>

                <div className="admin-edit-field admin-edit-field--full">
                  <label htmlFor="approval-file-input">Verification Document Attachment *</label>
                  <input
                    type="file"
                    id="approval-file-input"
                    accept="image/*,.pdf,.doc,.docx"
                    onChange={(e) => setApprovalFile(e.target.files[0])}
                    className="form-control bg-dark text-white border-secondary"
                  />
                  <small className="text-muted mt-1">Accepted formats: Image (.png, .jpeg), PDF (.pdf), Word (.doc, .docx)</small>
                </div>
              </div>

              <div className="admin-modal__footer">
                <button type="button" className="admin-modal__cancel" onClick={() => setApproveConfirmDoc(null)}>
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-success font-weight-bold px-4"
                  disabled={actionLoading === `approve-doc-${approveConfirmDoc.id}`}
                  id="confirm-doctor-approval-btn"
                >
                  {actionLoading === `approve-doc-${approveConfirmDoc.id}` ? (
                    <span className="spinner-border spinner-border-sm me-2"></span>
                  ) : (
                    <i className="bi bi-check-circle-fill me-1"></i>
                  )}
                  Confirm Approval & Upload
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 1: ADD NEW USER MODAL */}
      {showAddUserModal && (
        <div className="admin-modal-overlay" onClick={() => setShowAddUserModal(false)}>
          <div className="admin-modal" onClick={(e) => e.stopPropagation()} id="add-user-modal">
            <div className="admin-modal__header">
              <h2><i className="bi bi-person-plus-fill me-2"></i> Add New Platform User</h2>
              <button className="admin-modal__close" onClick={() => setShowAddUserModal(false)}>
                <i className="bi bi-x-lg"></i>
              </button>
            </div>

            <form onSubmit={handleCreateUserSave}>
              <div className="admin-modal__body">
                <div className="admin-edit-grid">
                  <div className="admin-edit-field">
                    <label>User Role *</label>
                    <select
                      value={userForm.role}
                      onChange={(e) => setUserForm({ ...userForm, role: e.target.value })}
                      id="new-user-role"
                      required
                    >
                      <option value="PATIENT">PATIENT</option>
                      <option value="DOCTOR">DOCTOR</option>
                    </select>
                  </div>

                  <div className="admin-edit-field">
                    <label>Email Address *</label>
                    <input
                      type="email"
                      required
                      value={userForm.email}
                      onChange={(e) => setUserForm({ ...userForm, email: e.target.value })}
                      placeholder="user@example.de"
                      id="new-user-email"
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>Password *</label>
                    <input
                      type="password"
                      required
                      minLength={6}
                      value={userForm.password}
                      onChange={(e) => setUserForm({ ...userForm, password: e.target.value })}
                      placeholder="At least 6 characters"
                      id="new-user-password"
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>First Name *</label>
                    <input
                      type="text"
                      required
                      value={userForm.firstname}
                      onChange={(e) => setUserForm({ ...userForm, firstname: e.target.value })}
                      id="new-user-firstname"
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>Last Name *</label>
                    <input
                      type="text"
                      required
                      value={userForm.lastname}
                      onChange={(e) => setUserForm({ ...userForm, lastname: e.target.value })}
                      id="new-user-lastname"
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>Phone Number</label>
                    <input
                      type="text"
                      value={userForm.phone}
                      onChange={(e) => setUserForm({ ...userForm, phone: e.target.value })}
                      placeholder="+49-30-123456"
                    />
                  </div>

                  {userForm.role === 'DOCTOR' && (
                    <>
                      <div className="admin-edit-field">
                        <label>Specialization *</label>
                        <input
                          type="text"
                          required
                          value={userForm.specialization}
                          onChange={(e) => setUserForm({ ...userForm, specialization: e.target.value })}
                        />
                      </div>

                      <div className="admin-edit-field">
                        <label>Consultation Fee (€)</label>
                        <input
                          type="number"
                          step="5"
                          value={userForm.fees_euro}
                          onChange={(e) => setUserForm({ ...userForm, fees_euro: e.target.value })}
                        />
                      </div>
                    </>
                  )}
                </div>
              </div>

              <div className="admin-modal__footer">
                <button type="button" className="admin-modal__cancel" onClick={() => setShowAddUserModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="admin-modal__save" disabled={actionLoading === 'save-user'}>
                  {actionLoading === 'save-user' ? (
                    <span className="spinner-border spinner-border-sm me-2"></span>
                  ) : (
                    <i className="bi bi-check-lg me-1"></i>
                  )}
                  Create Account
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 2: EDIT USER & CUSTOM DISABLE INSTRUCTIONS MODAL */}
      {editUser && (
        <div className="admin-modal-overlay" onClick={() => setEditUser(null)}>
          <div className="admin-modal" onClick={(e) => e.stopPropagation()} id="edit-user-modal">
            <div className="admin-modal__header">
              <h2><i className="bi bi-pencil-square me-2"></i> Edit Account #{editUser.id} ({editUser.role})</h2>
              <button className="admin-modal__close" onClick={() => setEditUser(null)}>
                <i className="bi bi-x-lg"></i>
              </button>
            </div>

            <form onSubmit={handleEditUserSave}>
              <div className="admin-modal__body">
                {/* Account Enabled/Disabled Toggle Switch */}
                <div className="p-3 mb-3 border border-secondary rounded bg-dark">
                  <div className="form-check form-switch d-flex align-items-center justify-content-between">
                    <div>
                      <strong className="d-block">Account Status (Enabled/Disabled)</strong>
                      <span className="text-muted small">Toggle to active/enabled or disabled access</span>
                    </div>
                    <input
                      className="form-check-input ms-3"
                      type="checkbox"
                      role="switch"
                      style={{ width: '45px', height: '24px', cursor: 'pointer' }}
                      checked={userForm.is_active}
                      onChange={(e) => setUserForm({ ...userForm, is_active: e.target.checked })}
                      id="account-status-toggle"
                    />
                  </div>
                </div>

                {/* Conditionally Displayed Custom Disable Reason Textarea */}
                {!userForm.is_active && (
                  <div className="admin-edit-field admin-edit-field--full mb-3 p-3 rounded bg-danger-subtle border border-danger">
                    <label className="text-danger font-weight-bold">
                      <i className="bi bi-exclamation-octagon-fill me-1"></i> Disable Reason / Instructions for User *
                    </label>
                    <textarea
                      rows={3}
                      value={userForm.disable_reason_message}
                      onChange={(e) => setUserForm({ ...userForm, disable_reason_message: e.target.value })}
                      placeholder="e.g. Your account has been suspended pending document review. Please email support@medora.app for assistance."
                      className="form-control bg-dark text-white border-secondary"
                      id="disable-reason-textarea"
                      required
                    />
                    <small className="text-muted mt-1">This exact text instruction will be shown to the user if they attempt to log in.</small>
                  </div>
                )}

                <div className="admin-edit-grid">
                  <div className="admin-edit-field">
                    <label>Email Address</label>
                    <input
                      type="email"
                      value={userForm.email}
                      onChange={(e) => setUserForm({ ...userForm, email: e.target.value })}
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>New Password (leave blank to keep current)</label>
                    <input
                      type="password"
                      placeholder="••••••••"
                      value={userForm.password}
                      onChange={(e) => setUserForm({ ...userForm, password: e.target.value })}
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>First Name</label>
                    <input
                      type="text"
                      value={userForm.firstname}
                      onChange={(e) => setUserForm({ ...userForm, firstname: e.target.value })}
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>Last Name</label>
                    <input
                      type="text"
                      value={userForm.lastname}
                      onChange={(e) => setUserForm({ ...userForm, lastname: e.target.value })}
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>Phone Number</label>
                    <input
                      type="text"
                      value={userForm.phone}
                      onChange={(e) => setUserForm({ ...userForm, phone: e.target.value })}
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>Pincode</label>
                    <input
                      type="text"
                      value={userForm.area_pincode}
                      onChange={(e) => setUserForm({ ...userForm, area_pincode: e.target.value })}
                    />
                  </div>
                </div>
              </div>

              <div className="admin-modal__footer">
                <button type="button" className="admin-modal__cancel" onClick={() => setEditUser(null)}>
                  Cancel
                </button>
                <button type="submit" className="admin-modal__save" disabled={actionLoading === `edit-user-${editUser.id}`}>
                  {actionLoading === `edit-user-${editUser.id}` ? (
                    <span className="spinner-border spinner-border-sm me-2"></span>
                  ) : (
                    <i className="bi bi-check-lg me-1"></i>
                  )}
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 3: DELETE CONFIRMATION MODAL */}
      {deleteConfirmUser && (
        <div className="admin-modal-overlay" onClick={() => setDeleteConfirmUser(null)}>
          <div className="admin-modal admin-modal--small" onClick={(e) => e.stopPropagation()} id="delete-user-modal">
            <div className="admin-modal__header bg-danger text-white">
              <h2><i className="bi bi-exclamation-triangle-fill me-2"></i> Confirm Account Deletion</h2>
              <button className="admin-modal__close text-white" onClick={() => setDeleteConfirmUser(null)}>
                <i className="bi bi-x-lg"></i>
              </button>
            </div>
            <div className="admin-modal__body py-4 text-center">
              <p className="lead mb-2">
                Are you sure you want to delete <strong>{deleteConfirmUser.display_name || deleteConfirmUser.email}</strong>?
              </p>
              <p className="text-muted small mb-0">
                Note: If this user has existing appointment history, they will be <strong>soft-deleted (deactivated)</strong> to preserve historical booking records.
              </p>
            </div>
            <div className="admin-modal__footer">
              <button type="button" className="admin-modal__cancel" onClick={() => setDeleteConfirmUser(null)}>
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-danger font-weight-bold"
                onClick={handleDeleteUserConfirm}
                disabled={actionLoading === `del-user-${deleteConfirmUser.id}`}
                id="confirm-delete-user-btn"
              >
                {actionLoading === `del-user-${deleteConfirmUser.id}` ? (
                  <span className="spinner-border spinner-border-sm me-2"></span>
                ) : (
                  <i className="bi bi-trash me-1"></i>
                )}
                Confirm Delete
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 4: CREATE / EDIT AD MODAL */}
      {showAdModal && (
        <div className="admin-modal-overlay" onClick={() => setShowAdModal(false)}>
          <div className="admin-modal" onClick={(e) => e.stopPropagation()} id="ad-campaign-modal">
            <div className="admin-modal__header">
              <h2><i className="bi bi-megaphone-fill me-2"></i> {editAd ? 'Edit Ad Campaign' : 'Create New Ad Campaign'}</h2>
              <button className="admin-modal__close" onClick={() => setShowAdModal(false)}>
                <i className="bi bi-x-lg"></i>
              </button>
            </div>

            <form onSubmit={handleSaveAd}>
              <div className="admin-modal__body">
                <div className="admin-edit-grid">
                  <div className="admin-edit-field admin-edit-field--full">
                    <label>Ad Title / Campaign Headline *</label>
                    <input
                      type="text"
                      required
                      value={adForm.title}
                      onChange={(e) => setAdForm({ ...adForm, title: e.target.value })}
                      placeholder="e.g. 30% Off Annual Health Checkup Package"
                      id="ad-title-input"
                    />
                  </div>

                  <div className="admin-edit-field admin-edit-field--full">
                    <label>Banner Image URL *</label>
                    <input
                      type="url"
                      required
                      value={adForm.image_url}
                      onChange={(e) => setAdForm({ ...adForm, image_url: e.target.value })}
                      placeholder="https://images.unsplash.com/..."
                      id="ad-image-input"
                    />
                  </div>

                  <div className="admin-edit-field admin-edit-field--full">
                    <label>Target Redirect Link *</label>
                    <input
                      type="url"
                      required
                      value={adForm.target_link}
                      onChange={(e) => setAdForm({ ...adForm, target_link: e.target.value })}
                      placeholder="https://example.com/promo-landing-page"
                      id="ad-target-input"
                    />
                  </div>

                  <div className="admin-edit-field">
                    <label>Placement Location *</label>
                    <select
                      value={adForm.placement_location}
                      onChange={(e) => setAdForm({ ...adForm, placement_location: e.target.value })}
                      id="ad-location-select"
                    >
                      <option value="HOME_LEFT">HOME_LEFT (Home Left Sidebar)</option>
                      <option value="HOME_RIGHT">HOME_RIGHT (Home Right Sidebar)</option>
                      <option value="HOME_BANNER">HOME_BANNER (Below Search bar)</option>
                      <option value="SEARCH_SIDEBAR">SEARCH_SIDEBAR (Doctor Search results)</option>
                    </select>
                  </div>

                  <div className="admin-edit-field d-flex align-items-center mt-3">
                    <div className="form-check form-switch">
                      <input
                        className="form-check-input"
                        type="checkbox"
                        id="adActiveSwitch"
                        checked={adForm.is_active}
                        onChange={(e) => setAdForm({ ...adForm, is_active: e.target.checked })}
                      />
                      <label className="form-check-label fw-bold ms-2" htmlFor="adActiveSwitch">
                        Active & Serving Immediately
                      </label>
                    </div>
                  </div>
                </div>
              </div>

              <div className="admin-modal__footer">
                <button type="button" className="admin-modal__cancel" onClick={() => setShowAdModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="admin-modal__save" disabled={actionLoading === 'save-ad'}>
                  {actionLoading === 'save-ad' ? (
                    <span className="spinner-border spinner-border-sm me-2"></span>
                  ) : (
                    <i className="bi bi-check-lg me-1"></i>
                  )}
                  Save Campaign
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 5: DELETE AD CONFIRMATION */}
      {deleteConfirmAd && (
        <div className="admin-modal-overlay" onClick={() => setDeleteConfirmAd(null)}>
          <div className="admin-modal admin-modal--small" onClick={(e) => e.stopPropagation()} id="delete-ad-modal">
            <div className="admin-modal__header bg-danger text-white">
              <h2><i className="bi bi-exclamation-triangle-fill me-2"></i> Delete Ad Campaign</h2>
              <button className="admin-modal__close text-white" onClick={() => setDeleteConfirmAd(null)}>
                <i className="bi bi-x-lg"></i>
              </button>
            </div>
            <div className="admin-modal__body py-4 text-center">
              <p className="lead mb-0">Are you sure you want to delete ad <strong>"{deleteConfirmAd.title}"</strong>?</p>
            </div>
            <div className="admin-modal__footer">
              <button type="button" className="admin-modal__cancel" onClick={() => setDeleteConfirmAd(null)}>
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-danger font-weight-bold"
                onClick={handleDeleteAdConfirm}
                disabled={actionLoading === `del-ad-${deleteConfirmAd.id}`}
                id="confirm-delete-ad-btn"
              >
                {actionLoading === `del-ad-${deleteConfirmAd.id}` ? (
                  <span className="spinner-border spinner-border-sm me-2"></span>
                ) : (
                  <i className="bi bi-trash me-1"></i>
                )}
                Delete Ad
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
