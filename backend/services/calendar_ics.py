"""
RFC 5545 Calendar (.ics) & Google Calendar Link Builder for Medora.

Privacy & Safety:
- Deterministic `UID`: `appointment-{appointment_id}@medora.app`
- Supports `SEQUENCE` versioning on reschedules so email clients update existing events in place.
- `SUMMARY` and `DESCRIPTION` intentionally exclude medical symptoms, specialization, and patient PII.
"""

import re
import urllib.parse
from datetime import datetime, timezone
from typing import Optional

from django.conf import settings
from icalendar import Calendar, Event, vCalAddress, vText


def _to_utc(dt: datetime) -> datetime:
    """Convert naive or aware datetime to UTC aware datetime."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _clean_doctor_name(doctor_name: str) -> str:
    cleaned = (doctor_name or "Doctor").strip()
    return re.sub(r"^Dr\.?\s+", "", cleaned, flags=re.IGNORECASE).strip() or "Doctor"


def generate_appointment_ics(
    *,
    appointment_id: int,
    doctor_name: str,
    start_time: datetime,
    end_time: datetime,
    clinic_address: str = "",
    calendar_sequence: int = 0,
    patient_email: Optional[str] = None,
    frontend_url: Optional[str] = None,
    method: str = "REQUEST",
) -> bytes:
    """Build an RFC 5545 .ics calendar payload as UTF-8 bytes."""
    base_url = (frontend_url or getattr(settings, "FRONTEND_URL", "http://localhost:3000")).rstrip("/")
    reschedule_url = f"{base_url}/patient/appointments/{appointment_id}/reschedule"
    from_email = getattr(settings, "SMTP_FROM_EMAIL", "noreply@medora.app") or "noreply@medora.app"

    clean_doc = _clean_doctor_name(doctor_name)
    start_utc = _to_utc(start_time)
    end_utc = _to_utc(end_time)

    cal = Calendar()
    cal.add("prodid", "-//Medora//Appointment Scheduler//EN")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", method.upper())

    event = Event()
    event.add("uid", f"appointment-{appointment_id}@medora.app")
    event.add("sequence", int(calendar_sequence or 0))
    event.add("dtstamp", datetime.now(timezone.utc))
    event.add("dtstart", start_utc)
    event.add("dtend", end_utc)
    event.add("summary", f"Medora Appointment - Dr. {clean_doc}")
    event.add(
        "description",
        (
            f"Appointment scheduled with Dr. {clean_doc} via Medora.\n"
            f"Clinic Location: {clinic_address or 'See clinic details in Medora'}\n"
            "Please arrive 10 minutes early and bring a valid ID.\n"
            f"Reschedule or manage your booking: {reschedule_url}"
        ),
    )
    if clinic_address:
        event.add("location", clinic_address)
    event.add("status", "CANCELLED" if method.upper() == "CANCEL" else "CONFIRMED")

    organizer = vCalAddress(f"mailto:{from_email}")
    organizer.params["cn"] = vText("Medora")
    event["organizer"] = organizer

    if patient_email:
        attendee = vCalAddress(f"mailto:{patient_email}")
        attendee.params["ROLE"] = vText("REQ-PARTICIPANT")
        attendee.params["PARTSTAT"] = vText("ACCEPTED")
        event.add("attendee", attendee, encode=0)

    cal.add_component(event)
    return cal.to_ical()


def build_google_calendar_url(
    *,
    appointment_id: int,
    doctor_name: str,
    start_time: datetime,
    end_time: datetime,
    clinic_address: str = "",
    frontend_url: Optional[str] = None,
) -> str:
    """Build a one-click 'Add to Google Calendar' URL without sensitive PII."""
    base_url = (frontend_url or getattr(settings, "FRONTEND_URL", "http://localhost:3000")).rstrip("/")
    reschedule_url = f"{base_url}/patient/appointments/{appointment_id}/reschedule"
    clean_doc = _clean_doctor_name(doctor_name)
    start_utc = _to_utc(start_time).strftime("%Y%m%dT%H%M%SZ")
    end_utc = _to_utc(end_time).strftime("%Y%m%dT%H%M%SZ")

    params = {
        "action": "TEMPLATE",
        "text": f"Medora Appointment - Dr. {clean_doc}",
        "dates": f"{start_utc}/{end_utc}",
        "location": clinic_address or "",
        "details": (
            f"Medora appointment with Dr. {clean_doc}.\n"
            f"Need to change? Reschedule here: {reschedule_url}"
        ),
    }
    return f"https://calendar.google.com/calendar/render?{urllib.parse.urlencode(params)}"
