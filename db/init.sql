-- ============================================================
-- Medora — Doctor Appointment & Discovery Platform — Database Init
-- ============================================================

-- ===================  USERS TABLE (Central Auth & RBAC)  =====
CREATE TABLE IF NOT EXISTS users (
    id                      SERIAL PRIMARY KEY,
    email                   VARCHAR(255) UNIQUE NOT NULL,
    password_hash           VARCHAR(255) NOT NULL,
    role                    VARCHAR(10) NOT NULL CHECK (role IN ('ADMIN', 'DOCTOR', 'PATIENT')),
    is_active               BOOLEAN DEFAULT TRUE,
    disable_reason_message  TEXT,
    failed_login_attempts   INTEGER DEFAULT 0,
    created_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_role  ON users(role);


-- ===================  DOCTOR TABLE  =========================
CREATE TABLE IF NOT EXISTS doctors (
    id                          SERIAL PRIMARY KEY,
    user_id                     INTEGER REFERENCES
     users(id) ON DELETE SET NULL,
    firstname                   VARCHAR(100)   NOT NULL,
    lastname                    VARCHAR(100)   NOT NULL,
    email                       VARCHAR(255)   UNIQUE NOT NULL,
    phone                       VARCHAR(20)    NOT NULL,
    hospital_address            TEXT           NOT NULL,
    area_pincode                VARCHAR(10)    NOT NULL,
    dob                         DATE           NOT NULL,
    gender                      VARCHAR(10)    NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    degree                      VARCHAR(255)   NOT NULL,
    specialization              VARCHAR(100)   NOT NULL,
    license_no                  VARCHAR(50)    UNIQUE NOT NULL,
    experience_years            INTEGER        NOT NULL CHECK (experience_years >= 0),
    available_slots             JSONB          DEFAULT '[]'::jsonb,
    fees_euro                   DECIMAL(10,2)  NOT NULL CHECK (fees_euro >= 0),
    qualifications              TEXT           DEFAULT 'MD, Board Certified Specialist',
    experience_details          TEXT           DEFAULT 'Extensive clinical and diagnostic experience across top European healthcare centers.',
    clinic_or_hospital_details  TEXT           DEFAULT 'Equipped with modern outpatient facilities, lab diagnostics, and comprehensive patient care.',
    approval_status             VARCHAR(10)    NOT NULL DEFAULT 'PENDING' CHECK (approval_status IN ('PENDING', 'APPROVED', 'REJECTED')),
    approval_document_url       TEXT,
    latitude                    DOUBLE PRECISION,
    longitude                   DOUBLE PRECISION,
    search_vector               tsvector,
    created_at                  TIMESTAMP      DEFAULT CURRENT_TIMESTAMP
);

-- Trigger: auto-update search_vector on INSERT / UPDATE
CREATE OR REPLACE FUNCTION doctors_search_vector_update() RETURNS trigger AS $$
BEGIN
    NEW.search_vector :=
        setweight(to_tsvector('english', COALESCE(NEW.specialization, '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(NEW.firstname || ' ' || NEW.lastname, '')), 'B') ||
        setweight(to_tsvector('english', COALESCE(NEW.degree, '')), 'C') ||
        setweight(to_tsvector('english', COALESCE(NEW.hospital_address, '')), 'D');
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER doctors_search_vector_trigger
    BEFORE INSERT OR UPDATE ON doctors
    FOR EACH ROW EXECUTE FUNCTION doctors_search_vector_update();

-- Indexes
CREATE INDEX IF NOT EXISTS idx_doctors_search_vector  ON doctors USING GIN(search_vector);
CREATE INDEX IF NOT EXISTS idx_doctors_specialization ON doctors(specialization);
CREATE INDEX IF NOT EXISTS idx_doctors_area_pincode   ON doctors(area_pincode);
CREATE INDEX IF NOT EXISTS idx_doctors_fees           ON doctors(fees_euro);
CREATE INDEX IF NOT EXISTS idx_doctors_approval       ON doctors(approval_status);


-- ===================  DOCTOR SCHEDULE CONFIGURATION  =========
CREATE TABLE IF NOT EXISTS doctor_schedules (
    doctor_id               INTEGER PRIMARY KEY REFERENCES doctors(id) ON DELETE CASCADE,
    working_days            TEXT[] DEFAULT ARRAY['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
    morning_shift_start     TIME DEFAULT '09:00:00',
    morning_shift_end       TIME DEFAULT '13:00:00',
    evening_shift_start     TIME DEFAULT '14:00:00',
    evening_shift_end       TIME DEFAULT '18:00:00',
    appointment_duration    INTEGER DEFAULT 30 CHECK (appointment_duration > 0),
    break_time_start        TIME DEFAULT '13:00:00',
    break_time_end          TIME DEFAULT '14:00:00',
    max_daily_appointments  INTEGER DEFAULT 16 CHECK (max_daily_appointments > 0),
    updated_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- ===================  DOCTOR HOLIDAYS / UNAVAILABLE DATES  ====
CREATE TABLE IF NOT EXISTS doctor_holidays (
    id                      SERIAL PRIMARY KEY,
    doctor_id               INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    holiday_date            DATE NOT NULL,
    reason                  VARCHAR(255) DEFAULT 'Personal Leave / Clinic Closed',
    created_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_doctor_holiday UNIQUE (doctor_id, holiday_date)
);
CREATE INDEX IF NOT EXISTS idx_doctor_holidays_date ON doctor_holidays(doctor_id, holiday_date);


-- ===================  PATIENT TABLE  ==========================
CREATE TABLE IF NOT EXISTS patients (
    id                  SERIAL PRIMARY KEY,
    user_id             INTEGER REFERENCES users(id) ON DELETE SET NULL,
    firstname           VARCHAR(100)   NOT NULL,
    lastname            VARCHAR(100)   NOT NULL,
    email               VARCHAR(255)   UNIQUE NOT NULL,
    phone               VARCHAR(20)    NOT NULL,
    home_address        TEXT           NOT NULL,
    area_pincode        VARCHAR(10)    NOT NULL,
    dob                     DATE           NOT NULL,
    gender                  VARCHAR(10)    NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    appointment_book_date   TIMESTAMP,
    created_at              TIMESTAMP      DEFAULT CURRENT_TIMESTAMP
);


-- ===================  APPOINTMENTS TABLE  =====================
CREATE TABLE IF NOT EXISTS appointments (
    id                      SERIAL PRIMARY KEY,
    doctor_id               INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    patient_id              INTEGER REFERENCES patients(id) ON DELETE SET NULL,
    booking_type            VARCHAR(10) NOT NULL CHECK (booking_type IN ('SELF', 'FAMILY')),
    patient_name            VARCHAR(200) NOT NULL,
    relationship            VARCHAR(50),
    phone_no                VARCHAR(20) NOT NULL,
    gender                  VARCHAR(10) NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    dob                     DATE NOT NULL,
    symptoms_description    TEXT,
    start_time              TIMESTAMP NOT NULL,
    end_time                TIMESTAMP NOT NULL,
    status                  VARCHAR(10) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'HOLD', 'CANCELLED')),
    doctor_comment          TEXT,
    rejection_reason        TEXT,
    created_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_appointments_doctor_date ON appointments(doctor_id, start_time);
CREATE INDEX IF NOT EXISTS idx_appointments_status ON appointments(status);
CREATE INDEX IF NOT EXISTS idx_appointments_patient ON appointments(patient_id);


-- ===================  NOTIFICATIONS TABLE  ===================
CREATE TABLE IF NOT EXISTS notifications (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL,
    user_type   VARCHAR(10) NOT NULL DEFAULT 'PATIENT' CHECK (user_type IN ('PATIENT', 'DOCTOR', 'ADMIN')),
    message     TEXT NOT NULL,
    is_read     BOOLEAN DEFAULT FALSE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, user_type);


-- ===================  DOCTOR REVIEWS & RATINGS  ==============
CREATE TABLE IF NOT EXISTS doctor_reviews (
    id          SERIAL PRIMARY KEY,
    doctor_id   INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    patient_id  INTEGER REFERENCES patients(id) ON DELETE SET NULL,
    patient_name VARCHAR(200) NOT NULL,
    rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_text TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_reviews_doctor ON doctor_reviews(doctor_id);


-- ===================  ADVERTISEMENTS TABLE  ====================
CREATE TABLE IF NOT EXISTS advertisements (
    id                 SERIAL PRIMARY KEY,
    title              VARCHAR(255) NOT NULL,
    image_url          TEXT NOT NULL,
    target_link        TEXT NOT NULL,
    placement_location VARCHAR(50) NOT NULL DEFAULT 'HOME_BANNER',
    is_active          BOOLEAN NOT NULL DEFAULT FALSE,
    created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_ads_location_active ON advertisements(placement_location, is_active);


-- ===================  GDPR CONSENTS & AUDIT LOGS  ==============
CREATE TABLE IF NOT EXISTS user_consents (
    id           SERIAL PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    consent_type VARCHAR(50) NOT NULL CHECK (consent_type IN ('HEALTH_DATA_PROCESSING_ART9', 'TERMS_OF_SERVICE', 'MARKETING')),
    is_granted   BOOLEAN NOT NULL,
    ip_address   VARCHAR(50),
    user_agent   TEXT,
    consented_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_user_consents_user ON user_consents(user_id, consent_type);

CREATE TABLE IF NOT EXISTS audit_logs (
    id                 UUID PRIMARY KEY,
    timestamp          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    actor_user_id      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    actor_role         VARCHAR(20),
    action             VARCHAR(50) NOT NULL,
    target_resource_id VARCHAR(100),
    result             VARCHAR(20) NOT NULL,
    ip_address         VARCHAR(50),
    details            JSONB
);
CREATE INDEX IF NOT EXISTS idx_audit_logs_actor ON audit_logs(actor_user_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_action ON audit_logs(action);


-- ===================  SEED DATA  ============================

-- 1. Seed Admin User (password: Admin@123)
--    bcrypt hash of "Admin@123"
INSERT INTO users (email, password_hash, role, is_active, failed_login_attempts)
VALUES ('admin@docfinder.de', '$2b$12$cPXXFfwJAJNQRN2GjtwiHubvpMMytW9DQw6l3axrhhBdZVsQQ2qoW', 'ADMIN', TRUE, 0)
ON CONFLICT (email) DO NOTHING;

-- 2. Seed Patient User (password: Patient@123)
INSERT INTO users (email, password_hash, role, is_active, failed_login_attempts)
VALUES ('max.mustermann@example.de', '$2b$12$3Y7ZC8ShWQfFI5LRtgBPNus40aAcAo/GzZG3ELMZsUTvaW9oyAeYC', 'PATIENT', TRUE, 0)
ON CONFLICT (email) DO NOTHING;

-- 3. Seed Doctor Users (password: Doctor@123) — one per doctor
INSERT INTO users (email, password_hash, role, is_active, failed_login_attempts) VALUES
('anna.muller@hospital.de',      '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('markus.schmidt@hospital.de',   '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('sophie.weber@hospital.de',     '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('thomas.fischer@hospital.de',   '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('laura.schneider@praxis.de',    '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('felix.wagner@hospital.de',     '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('elena.becker@augenklinik.de',  '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('lukas.hoffmann@hospital.de',   '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('maria.koch@frauenklinik.de',   '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('jan.richter@herzklinik.de',    '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('katrin.braun@kinderklinik.de', '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('stefan.zimmermann@praxis.de',  '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('monika.schafer@hautklinik.de', '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('andreas.wolf@hospital.de',     '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('julia.krause@orthoklinik.de',  '$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0),
('peter.hartmann@augenklinik.de','$2b$12$HvoLYi5RPk1S9u962VK2yOcPX8HA.8mo1n62eBxhOLfPb4YCqU8uG', 'DOCTOR', TRUE, 0)
ON CONFLICT (email) DO NOTHING;


-- 4. Seed 16 Doctors (all APPROVED since they are pre-existing)
INSERT INTO doctors (firstname, lastname, email, phone, hospital_address, area_pincode, dob, gender, degree, specialization, license_no, experience_years, available_slots, fees_euro, qualifications, experience_details, clinic_or_hospital_details, approval_status)
VALUES
-- 1  Pediatrics
('Anna',    'Müller',   'anna.muller@hospital.de',      '+49-30-1234001', 'Charité Universitätsmedizin, Charitéplatz 1, Berlin',       '10117', '1978-03-15', 'Female', 'MD, DCH',          'Pediatrics',       'DE-PED-10001', 18,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T09:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T11:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T14:00:00'),
 85.00, 'MD, Diploma in Child Health, Pediatric Advanced Life Support', '18 years pediatric inpatient & outpatient care at Charité Berlin.', 'Specialized pediatric ward with child-friendly consultation rooms.', 'APPROVED'),

-- 2  Cardiology
('Markus',  'Schmidt',  'markus.schmidt@hospital.de',   '+49-30-1234002', 'Deutsches Herzzentrum, Augustenburger Platz 1, Berlin',     '13353', '1970-07-22', 'Male',   'MD, DM Cardiology','Cardiology',       'DE-CAR-10002', 25,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T10:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T15:00:00'),
 120.00, 'MD, Fellow of the European Society of Cardiology (FESC)', '25 years interventional cardiology and cardiovascular diagnostic care.', 'Equipped with 3D echocardiography, ECG stress labs, and cardiac monitoring.', 'APPROVED'),

-- 3  Dermatology
('Sophie',  'Weber',    'sophie.weber@hospital.de',     '+49-89-5678001', 'Klinikum der Universität München, Marchioninistraße 15',    '81377', '1985-11-30', 'Female', 'MD, DD',           'Dermatology',      'DE-DER-10003', 12,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T08:30:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T13:00:00'),
 75.00, 'MD Dermatology, Member of European Academy of Dermatology and Venereology', '12 years medical & aesthetic dermatology and dermato-oncology.', 'Laser therapy suites, digital dermoscopy, and skin allergy diagnostics.', 'APPROVED'),

-- 4  Orthopedics
('Thomas',  'Fischer',  'thomas.fischer@hospital.de',   '+49-89-5678002', 'Schön Klinik München Harlaching, Harlachinger Str 51',      '81547', '1975-01-10', 'Male',   'MS Orthopedics',   'Orthopedics',      'DE-ORT-10004', 22,
 jsonb_build_array(to_char(CURRENT_DATE + INTERVAL '1 day', 'YYYY-MM-DD') || 'T09:00:00', to_char(CURRENT_DATE + INTERVAL '2 days', 'YYYY-MM-DD') || 'T10:00:00'),
 110.00, 'MS Orthopedics, Joint Reconstruction & Sports Medicine Specialist', '22 years joint replacement, sports injury rehab, and spine care.', 'Comprehensive motion analysis lab and digital X-ray imaging.', 'APPROVED'),

-- 5  General Practice
('Laura',   'Schneider','laura.schneider@praxis.de',    '+49-40-9876001', 'Asklepios Klinik St. Georg, Lohmühlenstraße 5, Hamburg',    '20099', '1982-06-18', 'Female', 'MBBS, MRCGP',      'General Practice', 'DE-GP-10005',  15,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T09:30:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T11:30:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T16:00:00'),
 55.00, 'MBBS, MRCGP (UK), Certificate in Preventive Medicine', '15 years holistic primary care, preventive screenings, and family medicine.', 'Family-focused clinic with in-house point-of-care blood lab.', 'APPROVED'),

-- 6  Neurology
('Felix',   'Wagner',   'felix.wagner@hospital.de',     '+49-40-9876002', 'Universitätsklinikum Hamburg-Eppendorf, Martinistraße 52',  '20246', '1973-09-05', 'Male',   'MD, DM Neurology', 'Neurology',        'DE-NEU-10006', 24,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T10:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T14:30:00'),
 130.00, 'MD Neurology, European Board of Neurology Certified', '24 years stroke care, migraine clinics, and neuromuscular disorder treatment.', 'Advanced neurophysiology, EEG, and EMG diagnostic equipment.', 'APPROVED'),

-- 7  Ophthalmology
('Elena',   'Becker',   'elena.becker@augenklinik.de',  '+49-221-3456001','Uniklinik Köln, Kerpener Str. 62, Cologne',                '50937', '1980-12-25', 'Female', 'MD, MS Ophthalmology','Ophthalmology', 'DE-OPH-10007', 17,
 jsonb_build_array(to_char(CURRENT_DATE + INTERVAL '3 days', 'YYYY-MM-DD') || 'T09:00:00'),
 95.00, 'MD, Fellowship in Cornea & Refractive Surgery', '17 years vision correction, cataract surgeries, and glaucoma care.', 'OCT retinal imaging, non-contact tonometry, and laser suite.', 'APPROVED'),

-- 8  ENT
('Lukas',   'Hoffmann', 'lukas.hoffmann@hospital.de',   '+49-221-3456002','St. Antonius Krankenhaus, Schillerstraße 23, Cologne',      '50968', '1988-04-14', 'Male',   'MS ENT',           'ENT',              'DE-ENT-10008', 9,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T08:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T12:00:00'),
 70.00, 'MS Otolaryngology, Fellowship in Rhinology', '9 years sinus surgeries, audiology evaluations, and sleep apnea care.', 'Soundproof audiometry cabin and flexible video endoscopy.', 'APPROVED'),

-- 9  Gynecology
('Maria',   'Koch',     'maria.koch@frauenklinik.de',   '+49-711-2345001','Marienhospital Stuttgart, Böheimstraße 37',                 '70199', '1976-08-08', 'Female', 'MD, DGO',          'Gynecology',       'DE-GYN-10009', 21,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T09:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T13:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T15:30:00'),
 90.00, 'MD Obstetrics & Gynecology, FOGSI Specialist', '21 years maternal care, prenatal ultrasound, and reproductive medicine.', '4D high-resolution fetal ultrasound and private monitoring suites.', 'APPROVED'),

-- 10 Cardiology
('Jan',     'Richter',  'jan.richter@herzklinik.de',    '+49-711-2345002','Robert-Bosch-Krankenhaus, Auerbachstraße 110, Stuttgart',   '70376', '1968-02-28', 'Male',   'MD, FACC',         'Cardiology',       'DE-CAR-10010', 30,
 jsonb_build_array(to_char(CURRENT_DATE + INTERVAL '1 day', 'YYYY-MM-DD') || 'T10:00:00'),
 150.00, 'MD, Fellow of American College of Cardiology', '30 years coronary angiography, heart failure management, and lipidology.', 'Cardiac catheterization integration and remote arrhythmia telemonitoring.', 'APPROVED'),

-- 11 Pediatrics
('Katrin',  'Braun',    'katrin.braun@kinderklinik.de', '+49-69-7654001', 'Universitätsklinikum Frankfurt, Theodor-Stern-Kai 7',      '60590', '1983-05-20', 'Female', 'MD, Pediatrics',   'Pediatrics',       'DE-PED-10011', 14,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T10:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T14:00:00'),
 80.00, 'MD Pediatrics, Pediatric Allergy & Immunology Diploma', '14 years childhood immunization, asthma protocols, and newborn care.', 'Child growth tracking clinic with dedicated allergy testing unit.', 'APPROVED'),

-- 12 General Practice
('Stefan',  'Zimmermann','stefan.zimmermann@praxis.de', '+49-69-7654002', 'Bürgerhospital Frankfurt, Nibelungenallee 37-41',          '60318', '1979-10-03', 'Male',   'MBBS',             'General Practice', 'DE-GP-10012',  18,
 jsonb_build_array(to_char(CURRENT_DATE + INTERVAL '2 days', 'YYYY-MM-DD') || 'T09:00:00', to_char(CURRENT_DATE + INTERVAL '2 days', 'YYYY-MM-DD') || 'T14:00:00'),
 50.00, 'MBBS, Certified in Geriatric Medicine', '18 years chronic disease management (diabetes, hypertension) and wellness.', 'Comprehensive routine checkup lab and vaccination clinic.', 'APPROVED'),

-- 13 Dermatology
('Monika',  'Schäfer',  'monika.schafer@hautklinik.de', '+49-30-1234003', 'Vivantes Klinikum Neukölln, Rudower Str 48, Berlin',       '12351', '1990-07-12', 'Female', 'MD, Dermatology',  'Dermatology',      'DE-DER-10013', 7,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T11:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T15:00:00'),
 65.00, 'MD Dermatology, Photobiology Specialist', '7 years acne therapy, eczema care, and pediatric dermatology.', 'UV phototherapy cabin and micro-needling treatment rooms.', 'APPROVED'),

-- 14 Neurology
('Andreas', 'Wolf',     'andreas.wolf@hospital.de',     '+49-351-8765001','Universitätsklinikum Dresden, Fetscherstraße 74',           '01307', '1971-11-17', 'Male',   'MD, PhD Neuroscience','Neurology',    'DE-NEU-10014', 27,
 jsonb_build_array(to_char(CURRENT_DATE + INTERVAL '1 day', 'YYYY-MM-DD') || 'T08:00:00'),
 140.00, 'MD, PhD Neuroscience, Cognitive Disorders Specialist', '27 years memory clinic, dementia diagnostics, and epilepsy management.', 'Digital cognitive assessment suites and computerized sleep diagnostic monitoring.', 'APPROVED'),

-- 15 Orthopedics
('Julia',   'Krause',   'julia.krause@orthoklinik.de',  '+49-351-8765002','HELIOS Klinik, Fetscherstraße 72, Dresden',                '01307', '1986-09-01', 'Female', 'MS, MCh Orthopedics','Orthopedics',  'DE-ORT-10015', 11,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T09:00:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T13:00:00'),
 100.00, 'MS, MCh Orthopedics, Arthroscopic Surgery Specialist', '11 years minimally invasive shoulder & knee arthroscopy.', 'Physiotherapy rehabilitation gym with certified sports therapists.', 'APPROVED'),

-- 16 Ophthalmology
('Peter',   'Hartmann', 'peter.hartmann@augenklinik.de','+49-511-4321001','Medizinische Hochschule Hannover, Carl-Neuberg-Str 1',      '30625', '1974-04-25', 'Male',   'MD, FRCS Ophthalmology','Ophthalmology','DE-OPH-10016', 23,
 jsonb_build_array(to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T10:30:00', to_char(CURRENT_DATE, 'YYYY-MM-DD') || 'T14:00:00'),
 105.00, 'MD, FRCS Ophthalmology (UK), Vitreo-Retinal Surgeon', '23 years diabetic retinopathy, macular degeneration, and retinal surgery.', 'Micro-incision vitrectomy system and argon retinal photocoagulation laser.', 'APPROVED');


-- 5. Link doctors to their user accounts
UPDATE doctors SET user_id = u.id FROM users u WHERE doctors.email = u.email AND u.role = 'DOCTOR';


-- ===================  SEED DEFAULT SCHEDULES FOR ALL DOCTORS
INSERT INTO doctor_schedules (doctor_id, working_days, morning_shift_start, morning_shift_end, evening_shift_start, evening_shift_end, appointment_duration, break_time_start, break_time_end, max_daily_appointments)
SELECT id, ARRAY['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'], '09:00:00', '13:00:00', '14:00:00', '18:00:00', 30, '13:00:00', '14:00:00', 16
FROM doctors
ON CONFLICT (doctor_id) DO NOTHING;


-- ===================  SEED SAMPLE PATIENT  ===================
INSERT INTO patients (id, firstname, lastname, email, phone, home_address, area_pincode, dob, gender)
VALUES (1, 'Max', 'Mustermann', 'max.mustermann@example.de', '+49-30-5555001', 'Unter den Linden 1, Berlin', '10117', '1990-05-15', 'Male')
ON CONFLICT (id) DO NOTHING;
ALTER SEQUENCE patients_id_seq RESTART WITH 2;

-- Link patient to user account
UPDATE patients SET user_id = u.id FROM users u WHERE patients.email = u.email AND u.role = 'PATIENT';


-- ===================  SEED SAMPLE REVIEWS  ===================
INSERT INTO doctor_reviews (doctor_id, patient_id, patient_name, rating, review_text)
VALUES
(1, 1, 'Max Mustermann', 5, 'Dr. Müller was exceptionally caring and gentle with my daughter. Highly recommended pediatrician!'),
(1, 1, 'Sarah K.', 5, 'Quick diagnosis and very friendly clinic atmosphere in Berlin Charité.'),
(2, 1, 'Hans G.', 5, 'Dr. Schmidt is a master cardiologist. Thorough checkup and very clear advice.'),
(3, 1, 'Clara B.', 4, 'Very effective skin treatment. Waiting time was minimal and staff was polite.')
ON CONFLICT DO NOTHING;
