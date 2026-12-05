"""
Notification Utilities — Non-blocking Email, Calendar Invite (.ics), WhatsApp & SMS Dispatch.

Uses concurrent.futures.ThreadPoolExecutor so HTTP responses return immediately
without requiring Celery or external broker infrastructure.
"""

import html as html_lib
import logging
import smtplib
import ssl
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from typing import Optional

from django.conf import settings

from services.calendar_ics import build_google_calendar_url, generate_appointment_ics
from services.notification_ai import generate_notification_copy, normalize_doctor_name
from services.whatsapp_service import send_whatsapp_notification

logger = logging.getLogger(__name__)

# Shared background thread pool for non-blocking email/SMS/WhatsApp notifications
_NOTIFICATION_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="medora-notif")


def submit_background_task(fn, *args, **kwargs) -> None:
    """Dispatch a callable onto the shared background ThreadPoolExecutor cleanly."""
    def _runner():
        try:
            fn(*args, **kwargs)
        except Exception as exc:
            logger.error(f"[BackgroundTask] Unhandled error in {fn.__name__}: {exc}", exc_info=True)

    _NOTIFICATION_EXECUTOR.submit(_runner)


def create_in_app_notification(user_id: int, user_type: str, message: str) -> None:
    """
    Create an in-app notification safely.
    Guards against DB check constraints (e.g. legacy constraints omitting ADMIN user_type).
    """
    from notifications.models import Notification

    try:
        Notification.objects.create(
            user_id=user_id,
            user_type=user_type,
            message=message,
        )
    except Exception as exc:
        logger.warning(f"Failed to insert notification (user_id={user_id}, type={user_type}): {exc}")


def _send_email_sync(
    to_address: str,
    subject: str,
    html_body: str,
    *,
    ics_bytes: Optional[bytes] = None,
    ics_method: str = "REQUEST",
    ics_filename: str = "appointment.ics",
) -> None:
    """Send an email synchronously via SMTP with optional RFC 5545 .ics calendar invite."""
    from_email = getattr(settings, "SMTP_FROM_EMAIL", "noreply@medora.app") or "noreply@medora.app"
    from_name = getattr(settings, "SMTP_FROM_NAME", "Medora") or "Medora"

    if not settings.SMTP_HOST or not settings.SMTP_USERNAME:
        logger.warning(
            "[EMAIL no-op] SMTP not configured. Would have sent: "
            f"from='{from_name} <{from_email}>' to={to_address} subject='{subject}' ics={bool(ics_bytes)}"
        )
        return

    alt_part = MIMEMultipart("alternative")
    alt_part.attach(MIMEText(html_body, "html", "utf-8"))

    if ics_bytes:
        ics_str = ics_bytes.decode("utf-8") if isinstance(ics_bytes, (bytes, bytearray)) else str(ics_bytes)
        cal_inline = MIMEText(ics_str, "calendar", "utf-8")
        cal_inline.replace_header("Content-Type", f'text/calendar; method={ics_method.upper()}; charset="UTF-8"')
        alt_part.attach(cal_inline)

        msg = MIMEMultipart("mixed")
        msg.attach(alt_part)

        cal_attach = MIMEBase("text", "calendar", method=ics_method.upper(), name=ics_filename)
        cal_attach.set_payload(ics_bytes)
        encoders.encode_base64(cal_attach)
        cal_attach.add_header("Content-Disposition", "attachment", filename=ics_filename)
        cal_attach.add_header(
            "Content-Type",
            f'text/calendar; method={ics_method.upper()}; charset="UTF-8"; name="{ics_filename}"',
        )
        msg.attach(cal_attach)
    else:
        msg = alt_part

    msg["Subject"] = subject
    msg["From"] = formataddr((from_name, from_email))
    msg["To"] = to_address

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, context=context) as server:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.sendmail(from_email, to_address, msg.as_string())
        logger.info(f"[EMAIL] Sent to {to_address}: {subject}")
    except Exception as exc:
        logger.error(f"[EMAIL] Failed to send to {to_address}: {exc}", exc_info=True)


def _send_sms_sync(to_number: str, body: str) -> None:
    """Send an SMS synchronously via Twilio (falls back to logged no-op if unconfigured)."""
    if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN:
        logger.warning(
            f"[SMS no-op] Twilio not configured. Would have sent to {to_number}: {body}"
        )
        return

    try:
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        message = client.messages.create(
            body=body,
            from_=settings.TWILIO_PHONE_NUMBER,
            to=to_number,
        )
        logger.info(f"[SMS] Sent to {to_number}: SID={message.sid}")
    except ImportError:
        logger.warning("[SMS] twilio package not installed.")
    except Exception as exc:
        logger.error(f"[SMS] Failed to send to {to_number}: {exc}", exc_info=True)


def _maps_link(address: str) -> str:
    encoded = urllib.parse.quote_plus(address or "")
    return f"https://www.google.com/maps/search/?api=1&query={encoded}"


def _parse_fallback_times(date_str: str, time_str: str) -> tuple[Optional[datetime], Optional[datetime]]:
    try:
        start_part = (time_str or "09:00").split("-")[0].strip()[:5]
        start_dt = datetime.strptime(f"{date_str} {start_part}", "%Y-%m-%d %H:%M")
        return start_dt, start_dt + timedelta(minutes=30)
    except Exception:
        return None, None


def send_booking_confirmation(
    *,
    patient_email: Optional[str],
    patient_phone: Optional[str],
    patient_name: str,
    doctor_name: str,
    appointment_date: str,
    appointment_time: str,
    hospital_address: str,
    appointment_id: int,
    frontend_base_url: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    calendar_sequence: int = 0,
    clinic_name: str = "",
    language: str = "en",
    whatsapp_notifications_enabled: bool = False,
) -> None:
    """Send Medora booking confirmation Email (AI intro + .ics calendar invite) + SMS + optional WhatsApp."""
    base_url = (frontend_base_url or getattr(settings, "FRONTEND_URL", "http://localhost:3000")).rstrip("/")
    maps_url = _maps_link(hospital_address)
    reschedule_url = f"{base_url}/patient/appointments/{appointment_id}/reschedule"
    cancel_url = f"{base_url}/patient/appointments/{appointment_id}/cancel"
    clean_doc = normalize_doctor_name(doctor_name)
    doc_display = f"Dr. {clean_doc}"

    if start_time is None or end_time is None:
        parsed_start, parsed_end = _parse_fallback_times(appointment_date, appointment_time)
        start_time = start_time or parsed_start
        end_time = end_time or parsed_end

    ai_copy = generate_notification_copy(
        {
            "event_type": "BOOKING_CONFIRMED",
            "doctor_name": clean_doc,
            "formatted_date": appointment_date,
            "formatted_time": appointment_time,
            "clinic_name": clinic_name or hospital_address,
            "clinic_address": hospital_address,
            "language": language,
        }
    )

    ics_bytes = None
    gcal_url = ""
    if start_time and end_time:
        ics_bytes = generate_appointment_ics(
            appointment_id=appointment_id,
            doctor_name=clean_doc,
            start_time=start_time,
            end_time=end_time,
            clinic_address=hospital_address,
            calendar_sequence=calendar_sequence,
            patient_email=patient_email,
            frontend_url=base_url,
            method="REQUEST",
        )
        gcal_url = build_google_calendar_url(
            appointment_id=appointment_id,
            doctor_name=clean_doc,
            start_time=start_time,
            end_time=end_time,
            clinic_address=hospital_address,
            frontend_url=base_url,
        )

    if patient_email:
        subject = ai_copy["email_subject"]
        safe_patient = html_lib.escape(patient_name or "Patient")
        safe_doc = html_lib.escape(doc_display)
        safe_intro = html_lib.escape(ai_copy["email_intro"])
        safe_addr = html_lib.escape(hospital_address or "Medora Clinic")
        gcal_btn = (
            f'<a href="{html_lib.escape(gcal_url)}" class="btn btn-calendar">Add to Google Calendar</a>'
            if gcal_url
            else ""
        )
        html_body = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <style>
    body {{ margin:0; padding:0; background:#f8fafc; font-family:'Segoe UI',Arial,sans-serif; color:#1e293b; }}
    .wrapper {{ max-width:580px; margin:32px auto; background:#ffffff; border-radius:16px; box-shadow:0 4px 24px rgba(0,0,0,.08); overflow:hidden; }}
    .header {{ background:linear-gradient(135deg,#0f766e,#0d9488); padding:32px 36px; text-align:center; }}
    .header h1 {{ color:#fff; margin:0; font-size:22px; font-weight:800; }}
    .header p {{ color:rgba(255,255,255,.9); margin:8px 0 0; font-size:14px; }}
    .body {{ padding:32px 36px; }}
    .badge {{ display:inline-block; background:#dcfce7; color:#15803d; padding:4px 14px; border-radius:999px; font-size:12px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; margin-bottom:20px; }}
    .intro-box {{ background:#f0fdfa; border-left:4px solid #0d9488; padding:14px 16px; border-radius:8px; margin-bottom:22px; font-size:14px; color:#134e4a; }}
    .detail-row {{ display:flex; align-items:flex-start; gap:12px; margin-bottom:16px; }}
    .detail-text strong {{ display:block; font-size:13px; color:#64748b; font-weight:600; text-transform:uppercase; letter-spacing:.04em; margin-bottom:2px; }}
    .detail-text span {{ font-size:15px; color:#1e293b; font-weight:600; }}
    .address-link {{ color:#0d9488; text-decoration:none; font-size:14px; }}
    .divider {{ border:none; border-top:1px solid #e2e8f0; margin:28px 0; }}
    .btn-row {{ display:flex; gap:12px; justify-content:center; flex-wrap:wrap; }}
    .btn {{ display:inline-block; padding:12px 22px; border-radius:8px; font-size:14px; font-weight:700; text-decoration:none; }}
    .btn-primary {{ background:#0d9488; color:#fff; }}
    .btn-calendar {{ background:#e0f2fe; color:#0369a1; }}
    .btn-secondary {{ background:#fee2e2; color:#991b1b; }}
    .footer {{ background:#f8fafc; padding:20px 36px; text-align:center; color:#94a3b8; font-size:12px; border-top:1px solid #e2e8f0; }}
  </style>
</head>
<body>
<div class="wrapper">
  <div class="header">
    <h1>Medora Appointment Confirmed</h1>
    <p>Auto-approved booking confirmation &amp; calendar invite</p>
  </div>
  <div class="body">
    <span class="badge">Confirmed</span>
    <p style="margin:0 0 16px;font-size:15px;color:#334155;">Hello <strong>{safe_patient}</strong>,</p>
    <div class="intro-box">{safe_intro}</div>
    <div class="detail-row">
      <div class="detail-text"><strong>Doctor</strong><span>{safe_doc}</span></div>
    </div>
    <div class="detail-row">
      <div class="detail-text"><strong>Date</strong><span>{html_lib.escape(appointment_date)}</span></div>
    </div>
    <div class="detail-row">
      <div class="detail-text"><strong>Time</strong><span>{html_lib.escape(appointment_time)}</span></div>
    </div>
    <div class="detail-row">
      <div class="detail-text">
        <strong>Location</strong>
        <span>{safe_addr}</span><br/>
        <a href="{maps_url}" class="address-link">View on Google Maps</a>
      </div>
    </div>
    <hr class="divider"/>
    <p style="text-align:center;font-size:14px;color:#64748b;margin-bottom:20px;">Save to your calendar or manage your booking:</p>
    <div class="btn-row">
      {gcal_btn}
      <a href="{reschedule_url}" class="btn btn-primary">Reschedule Appointment</a>
      <a href="{cancel_url}" class="btn btn-secondary">Cancel Appointment</a>
    </div>
  </div>
  <div class="footer">
    <p>Medora — Connecting Patients with the Right Doctors</p>
    <p>An RFC 5545 calendar invite (.ics) is attached to this email.</p>
  </div>
</div>
</body>
</html>"""
        _send_email_sync(
            patient_email,
            subject,
            html_body,
            ics_bytes=ics_bytes,
            ics_method="REQUEST",
            ics_filename=f"medora-appointment-{appointment_id}.ics",
        )

    if patient_phone:
        sms_body = (
            f"Medora: Your appointment with {doc_display} is confirmed for "
            f"{appointment_date} at {appointment_time}. "
            f"Address: {hospital_address}. Reschedule: {reschedule_url}"
        )
        _send_sms_sync(patient_phone, sms_body)

    send_whatsapp_notification(
        to_phone=patient_phone,
        whatsapp_notifications_enabled=whatsapp_notifications_enabled,
        event_type="BOOKING_CONFIRMED",
        appointment_id=appointment_id,
        doctor_name=clean_doc,
        formatted_date=appointment_date,
        formatted_time=appointment_time,
        clinic_address=hospital_address,
        summary_text=ai_copy["whatsapp_summary"],
        language=language,
        frontend_url=base_url,
    )


def send_status_update_notifications(
    *,
    action: str,
    doctor_name: str,
    patient_name: str,
    patient_email: Optional[str],
    patient_phone: Optional[str],
    doctor_email: Optional[str],
    doctor_phone: Optional[str],
    original_date: str,
    original_time: str,
    new_date: Optional[str] = None,
    new_time: Optional[str] = None,
    hospital_address: Optional[str] = None,
    appointment_id: Optional[int] = None,
    new_start_time: Optional[datetime] = None,
    new_end_time: Optional[datetime] = None,
    calendar_sequence: int = 1,
    clinic_name: str = "",
    language: str = "en",
    whatsapp_notifications_enabled: bool = False,
    frontend_base_url: Optional[str] = None,
) -> None:
    """Notify both patient and doctor on cancellation or reschedule (including updated .ics & WhatsApp)."""
    action_upper = action.upper()
    clean_doc = normalize_doctor_name(doctor_name)
    doc_display = f"Dr. {clean_doc}"
    base_url = (frontend_base_url or getattr(settings, "FRONTEND_URL", "http://localhost:3000")).rstrip("/")

    if action_upper == "CANCELLED":
        _patient_cancel_email(patient_email, patient_name, doc_display, original_date, original_time)
        if patient_phone:
            _send_sms_sync(
                patient_phone,
                (
                    f"Medora: Your appointment with {doc_display} on {original_date} has been cancelled. "
                    "If this was a mistake, please rebook via the platform."
                ),
            )
        _doctor_cancel_email(doctor_email, doc_display, patient_name, original_date, original_time)
        if doctor_phone:
            _send_sms_sync(
                doctor_phone,
                (
                    f"Medora Alert: Your appointment with {patient_name} on {original_date} at {original_time} "
                    "has been cancelled. The slot is now open."
                ),
            )
    elif action_upper == "RESCHEDULED":
        addr = hospital_address or ""
        maps_url = _maps_link(addr)
        appt_id = appointment_id or 0
        reschedule_url = f"{base_url}/patient/appointments/{appt_id}/reschedule" if appt_id else f"{base_url}/patient"

        if new_start_time is None or new_end_time is None:
            parsed_start, parsed_end = _parse_fallback_times(new_date or "", new_time or "")
            new_start_time = new_start_time or parsed_start
            new_end_time = new_end_time or parsed_end

        ai_copy = generate_notification_copy(
            {
                "event_type": "APPOINTMENT_RESCHEDULED",
                "doctor_name": clean_doc,
                "formatted_date": new_date or "",
                "formatted_time": new_time or "",
                "clinic_name": clinic_name or addr,
                "clinic_address": addr,
                "language": language,
            }
        )

        ics_bytes = None
        gcal_url = ""
        if appt_id and new_start_time and new_end_time:
            ics_bytes = generate_appointment_ics(
                appointment_id=appt_id,
                doctor_name=clean_doc,
                start_time=new_start_time,
                end_time=new_end_time,
                clinic_address=addr,
                calendar_sequence=calendar_sequence,
                patient_email=patient_email,
                frontend_url=base_url,
                method="REQUEST",
            )
            gcal_url = build_google_calendar_url(
                appointment_id=appt_id,
                doctor_name=clean_doc,
                start_time=new_start_time,
                end_time=new_end_time,
                clinic_address=addr,
                frontend_url=base_url,
            )

        _patient_reschedule_email(
            patient_email,
            patient_name,
            doc_display,
            new_date or "",
            new_time or "",
            addr,
            maps_url,
            subject_override=ai_copy["email_subject"],
            intro_override=ai_copy["email_intro"],
            gcal_url=gcal_url,
            reschedule_url=reschedule_url,
            ics_bytes=ics_bytes,
            ics_filename=f"medora-appointment-{appt_id}.ics" if appt_id else "appointment.ics",
        )
        if patient_phone:
            _send_sms_sync(
                patient_phone,
                (
                    f"Medora: Your appointment with {doc_display} has been successfully rescheduled "
                    f"to {new_date} at {new_time}. Address: {addr}. Manage: {reschedule_url}"
                ),
            )
        if appt_id:
            send_whatsapp_notification(
                to_phone=patient_phone,
                whatsapp_notifications_enabled=whatsapp_notifications_enabled,
                event_type="APPOINTMENT_RESCHEDULED",
                appointment_id=appt_id,
                doctor_name=clean_doc,
                formatted_date=new_date or "",
                formatted_time=new_time or "",
                clinic_address=addr,
                summary_text=ai_copy["whatsapp_summary"],
                language=language,
                frontend_url=base_url,
            )
        _doctor_reschedule_email(doctor_email, doc_display, patient_name, new_date or "", new_time or "")
        if doctor_phone:
            _send_sms_sync(
                doctor_phone,
                (
                    f"Medora Alert: {patient_name} has rescheduled their appointment. "
                    f"New time: {new_date} at {new_time}."
                ),
            )
    else:
        logger.warning(f"[Notifications] Unknown action: {action_upper}")


def _patient_cancel_email(to, patient_name, doctor_name, appt_date, appt_time):
    if not to:
        return
    subject = f"Medora: Appointment with {doctor_name} Cancelled"
    html = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"/></head><body>
<p>Hi <strong>{html_lib.escape(patient_name)}</strong>,</p>
<p>Your appointment with <strong>{html_lib.escape(doctor_name)}</strong> on <strong>{html_lib.escape(appt_date)}</strong> at <strong>{html_lib.escape(appt_time)}</strong> has been cancelled.</p>
<p>If this was a mistake or you need to rebook, please visit the Medora platform.</p>
</body></html>"""
    _send_email_sync(to, subject, html)


def _doctor_cancel_email(to, doctor_name, patient_name, appt_date, appt_time):
    if not to:
        return
    subject = f"Medora Alert: Appointment with {patient_name} Cancelled"
    html = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"/></head><body>
<p>Hi <strong>{html_lib.escape(doctor_name)}</strong>,</p>
<p>Your appointment with <strong>{html_lib.escape(patient_name)}</strong> on <strong>{html_lib.escape(appt_date)}</strong> at <strong>{html_lib.escape(appt_time)}</strong> has been cancelled.</p>
<p>The time slot is now available for new bookings.</p>
</body></html>"""
    _send_email_sync(to, subject, html)


def _patient_reschedule_email(
    to,
    patient_name,
    doctor_name,
    new_date,
    new_time,
    address,
    maps_url,
    *,
    subject_override: str = "",
    intro_override: str = "",
    gcal_url: str = "",
    reschedule_url: str = "",
    ics_bytes: Optional[bytes] = None,
    ics_filename: str = "appointment.ics",
):
    if not to:
        return
    subject = subject_override or f"Medora: Appointment Rescheduled — {doctor_name}"
    intro_html = (
        f'<p style="background:#f0fdfa;padding:12px;border-left:4px solid #0d9488;">{html_lib.escape(intro_override)}</p>'
        if intro_override
        else f"<p>Your appointment with <strong>{html_lib.escape(doctor_name)}</strong> has been successfully rescheduled.</p>"
    )
    gcal_link = f'<p><a href="{html_lib.escape(gcal_url)}">Add Updated Slot to Google Calendar</a></p>' if gcal_url else ""
    resched_link = f'<p><a href="{html_lib.escape(reschedule_url)}">Reschedule Again</a></p>' if reschedule_url else ""
    html = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"/></head><body style="font-family:Segoe UI,Arial,sans-serif;">
<p>Hi <strong>{html_lib.escape(patient_name)}</strong>,</p>
{intro_html}
<p><strong>Doctor:</strong> {html_lib.escape(doctor_name)}<br/>
<strong>New Date:</strong> {html_lib.escape(new_date)}<br/>
<strong>New Time:</strong> {html_lib.escape(new_time)}</p>
<p><strong>Location:</strong> {html_lib.escape(address)}<br/><a href="{maps_url}">View on Google Maps</a></p>
{gcal_link}
{resched_link}
<p style="color:#64748b;font-size:12px;">An updated calendar invite (.ics) is attached so your calendar automatically updates.</p>
</body></html>"""
    _send_email_sync(
        to,
        subject,
        html,
        ics_bytes=ics_bytes,
        ics_method="REQUEST",
        ics_filename=ics_filename,
    )


def _doctor_reschedule_email(to, doctor_name, patient_name, new_date, new_time):
    if not to:
        return
    subject = f"Medora Alert: {patient_name} Rescheduled Their Appointment"
    html = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"/></head><body>
<p>Hi <strong>{html_lib.escape(doctor_name)}</strong>,</p>
<p><strong>{html_lib.escape(patient_name)}</strong> has rescheduled their appointment.</p>
<p><strong>New Date:</strong> {html_lib.escape(new_date)}<br/><strong>New Time:</strong> {html_lib.escape(new_time)}</p>
</body></html>"""
    _send_email_sync(to, subject, html)


def send_otp_sms(mobile_number: str, otp_code: str) -> None:
    """Send a 6-digit OTP to the given mobile number via SMS."""
    body = f"Medora: Your verification code is {otp_code}. Valid for 5 minutes. Do not share this code."
    _send_sms_sync(mobile_number, body)
