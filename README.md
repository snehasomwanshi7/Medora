# Medora — Doctor Appointment & Discovery Platform

Medora is a full-stack healthcare discovery and appointment scheduling platform built with **React**, **Django + Django REST Framework (DRF)**, and **PostgreSQL**.

---

## Key Features

- **Doctor Discovery & Rich Filtering**
  - Full-text search (`tsvector` + medical synonym expansion) across doctor names, specializations, degrees, and clinics
  - Interactive filters in `#filters-section`: **Specialization**, **Consultation Fee Range (`min_fee` / `max_fee`)**, **Minimum Rating (`min_rating`)**, **Years of Experience (`min_experience`)**, **Availability Date**, and **Available Today**
  - Browser geolocation (`navigator.geolocation` + Nominatim reverse geocoding) inside the search bar
- **Auto-Approved Instant & Standard Booking**
  - Instant Book & manual slot booking automatically transition appointments to **`CONFIRMED`** inside atomic PostgreSQL transactions (`select_for_update` + overlap validation)
  - Haversine travel-time validation on same-day slots & 5-hour advance cancellation guard
  - Inline guest OTP authentication (`POST /api/auth/send-otp` & `POST /api/auth/verify-otp`) via Redis + Twilio SMS
- **Interactive Doctor Calendar & Patient Portal**
  - Logged-in doctors land directly on their **Calendar View**, strictly scoped to their own `doctor_id`, showing `CONFIRMED`, `APPROVED`, and `Rescheduled` appointments
  - Patients can manage bookings, **Reschedule** directly to new live slots (`PATCH /api/appointments/{id}/reschedule`), leave reviews, or cancel (5+ hour rule)
- **WhatsApp Notification Opt-In (GDPR Auditable)**
  - Patient profile settings (`/profile/edit`, `/api/users/me`, `/api/auth/profile`) include an explicit opt-in checkbox linked to the user's mobile number
  - Records immutable audit records in `UserConsent` (`consent_type="WHATSAPP_NOTIFICATIONS"`) on every opt-in/opt-out toggle
- **AI-Enhanced Multi-Channel Notifications & RFC 5545 Calendar Invites**
  - HTML confirmation & reschedule emails include an **`.ics` calendar attachment** (`METHOD:REQUEST`, deterministic `UID: appointment-{id}@medora.app`, `SEQUENCE` versioning) and a one-click **"Add to Google Calendar"** button
  - Optional AI-personalized copy (`services/notification_ai.py`, `en`/`de`/`es`) strictly enforces **GDPR Article 9**: only sanitized metadata (`event_type`, `doctor_name`, `formatted_date`, `formatted_time`, `clinic_name`, `clinic_address`, `language`) is sent externally — zero patient PII or medical symptoms
  - Dispatched asynchronously via `transaction.on_commit()` with **Meta WhatsApp Business Cloud API** / **Twilio WhatsApp** + local mock logger fallback
- **Security, Compliance & Observability**
  - Stateless JWT auth (`PyJWT` + `bcrypt`), RBAC, IDOR prevention, GDPR Art. 9 consent tracking, `AuditLog` redaction, OpenAPI 3.0 Swagger UI (`/docs`), ReDoc (`/redoc`), and Kubernetes health checks (`/api/health`)

---

## Project Structure

```
Medora/
├── backend/
│   ├── core/            # Django settings, root URLs, middleware, OpenAPI hooks
│   ├── accounts/        # Auth, JWT, OTP, user/patient profiles, WhatsApp opt-in, admin users
│   ├── doctors/         # Search, filters (fee/rating/experience), schedules, holidays, reviews, AI symptoms
│   ├── appointments/    # Auto-confirmed booking, instant book, reschedule loop, doctor calendar
│   ├── compliance/      # UserConsent (GDPR Art. 9 + WhatsApp), AuditLog, data export & anonymization
│   ├── notifications/   # Async ThreadPoolExecutor email, SMS & WhatsApp dispatchers
│   ├── services/        # notification_ai.py, calendar_ics.py, whatsapp_service.py
│   └── tests/           # Parity, instant-booking, AI/ICS/WhatsApp & filter test suites
├── frontend/            # React 18 SPA (Medora branding, i18n en/de/es, filters, calendars)
├── db/init.sql          # PostgreSQL schema, triggers, indexes & seed data
├── .env.example         # Complete environment configuration template
└── docker-compose.yml   # Local PostgreSQL, Django/Gunicorn backend & React dev server
```

---

## Quick Start (Docker Compose)

1. **Copy environment template:**
   ```bash
   cp .env.example .env
   ```
2. **Start all services:**
   ```bash
   docker-compose up --build
   ```
   - **Medora Web App:** http://localhost:3000
   - **Swagger UI:** http://localhost:8000/docs
   - **ReDoc UI:** http://localhost:8000/redoc
   - **OpenAPI 3.0 Schema (JSON):** http://localhost:8000/openapi.json
   - **API Health Check:** http://localhost:8000/api/health

---

## API Documentation & Swagger Usage

The backend exposes interactive OpenAPI 3.0 documentation and raw schema endpoints configured in `backend/core/urls.py`:

| Interface / Endpoint | URL | Description |
|---|---|---|
| **Swagger UI** | `http://localhost:8000/docs` | Interactive API explorer (`Try it out`) |
| **ReDoc** | `http://localhost:8000/redoc` | Clean three-panel API reference documentation |
| **OpenAPI Schema (JSON)** | `http://localhost:8000/openapi.json` | Machine-readable OpenAPI 3.0 specification |
| **Health Probe** | `http://localhost:8000/api/health` | Service liveness status (`{"status": "healthy"}`) |

### Testing Protected Endpoints in Swagger UI (`/docs`)

1. Open `http://localhost:8000/docs` in your browser.
2. Expand **`POST /api/auth/login`**, click **Try it out**, and submit valid credentials (for example, `max.mustermann@example.de` / `Patient@123`, `anna.muller@hospital.de` / `Doctor@123`, or `admin@docfinder.de` / `Admin@123`).
3. Copy the returned `token` value from the response body.
4. Click the **Authorize** button at the top right of Swagger UI, paste the raw `token` into the **BearerAuth** input, and click **Authorize** to unlock authenticated endpoints across Patients, Doctors, Appointments, and Admin routes.

---

## Local Backend Development & Migrations

```bash
cd backend
python -m venv .venv
# Activate venv, then:
pip install -r requirements.txt

# Apply database migrations (use --fake-initial once on pre-seeded DBs)
python manage.py migrate --fake-initial
python manage.py migrate

# Run Django dev server or Gunicorn
python manage.py runserver 0.0.0.0:8000
```

### Frontend Development

```bash
cd frontend
npm install
npm start
```

---

## New Environment Variables (`.env.example`)

| Variable | Purpose | Default |
|---|---|---|
| `FRONTEND_URL` | Base URL used in Email & WhatsApp reschedule CTAs | `http://localhost:3000` |
| `SMTP_FROM_NAME` | Email sender display name | `Medora` |
| `SMTP_FROM_EMAIL` | Sender email address | `noreply@medora.app` |
| `WHATSAPP_API_URL` | Meta WhatsApp Business Cloud API base URL | `https://graph.facebook.com/v19.0` |
| `WHATSAPP_API_TOKEN` | Meta Cloud API bearer token (optional in dev) | `""` |
| `WHATSAPP_PHONE_NUMBER_ID` | Meta Cloud API phone number ID | `""` |
| `TWILIO_WHATSAPP_FROM` | Optional Twilio WhatsApp sender (`whatsapp:+1415...`) | `""` |
| `AI_NOTIFICATIONS_ENABLED` | Enable AI-personalized localized notification copy | `False` |
| `AI_PROVIDER` | AI provider (`gemini` or `openai`) | `gemini` |
| `AI_MODEL` | Model identifier | `gemini-2.0-flash` |
| `AI_API_KEY` / `AI_PROVIDER_API_KEY` | Provider API key (optional; graceful fallback when empty) | `""` |

---

## Running Tests

```bash
# Backend Django test suite
cd backend
python manage.py test

# Production build verification for React frontend
cd ../frontend
npm run build
```
