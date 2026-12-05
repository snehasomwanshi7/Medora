"""
WhatsApp Notification Dispatch Service for Medora.

Supports Meta WhatsApp Business Cloud API, Twilio WhatsApp, and safe local/dev logging fallback.
Only dispatches when `whatsapp_notifications_enabled=True` and a valid phone number exists.
"""

import logging
import re
from typing import Any, Dict, Optional

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def _clean_phone_e164(phone: Optional[str]) -> str:
    raw = (phone or "").strip()
    if not raw:
        return ""
    cleaned = re.sub(r"[^\d+]", "", raw)
    digits_only = re.sub(r"\D", "", cleaned)
    if len(digits_only) < 6:
        return ""
    return cleaned if cleaned.startswith("+") else f"+{digits_only}"


def send_whatsapp_notification(
    *,
    to_phone: Optional[str],
    whatsapp_notifications_enabled: bool,
    event_type: str,
    appointment_id: int,
    doctor_name: str,
    formatted_date: str,
    formatted_time: str,
    clinic_address: str = "",
    summary_text: str = "",
    language: str = "en",
    frontend_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Dispatch a concise WhatsApp confirmation or reschedule alert with direct reschedule link.

    Respects explicit opt-in (`whatsapp_notifications_enabled`). Never leaks patient symptoms.
    """
    if not whatsapp_notifications_enabled:
        return {"sent": False, "skipped": True, "reason": "whatsapp_opt_out"}

    clean_phone = _clean_phone_e164(to_phone)
    if not clean_phone:
        return {"sent": False, "skipped": True, "reason": "missing_phone"}

    base_url = (frontend_url or getattr(settings, "FRONTEND_URL", "http://localhost:3000")).rstrip("/")
    reschedule_url = f"{base_url}/patient/appointments/{appointment_id}/reschedule"
    clean_doc = re.sub(r"^Dr\.?\s+", "", (doctor_name or "Doctor").strip(), flags=re.IGNORECASE).strip() or "Doctor"

    if summary_text:
        message_body = f"{summary_text.strip()} {reschedule_url}".strip()
    else:
        verb = "rescheduled to" if event_type.upper() == "APPOINTMENT_RESCHEDULED" else "confirmed for"
        message_body = (
            f"Medora: Your appointment with Dr. {clean_doc} is {verb} {formatted_date} at "
            f"{formatted_time}. Reschedule here: {reschedule_url}"
        )

    api_token = getattr(settings, "WHATSAPP_API_TOKEN", "")
    phone_number_id = getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", "")
    api_url = (getattr(settings, "WHATSAPP_API_URL", "https://graph.facebook.com/v19.0") or "").rstrip("/")

    if api_token and phone_number_id:
        template_name = (
            getattr(settings, "WHATSAPP_TEMPLATE_RESCHEDULE", "medora_appointment_rescheduled")
            if event_type.upper() == "APPOINTMENT_RESCHEDULED"
            else getattr(settings, "WHATSAPP_TEMPLATE_BOOKING", "medora_appointment_confirmed")
        )
        lang_code = language if language in ("en", "de", "es") else "en"
        endpoint = f"{api_url}/{phone_number_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "to": clean_phone.lstrip("+"),
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": lang_code},
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": f"Dr. {clean_doc}"},
                            {"type": "text", "text": f"{formatted_date} {formatted_time}"},
                            {"type": "text", "text": clinic_address or "Medora Clinic"},
                            {"type": "text", "text": reschedule_url},
                        ],
                    },
                    {
                        "type": "button",
                        "sub_type": "url",
                        "index": "0",
                        "parameters": [{"type": "text", "text": str(appointment_id)}],
                    },
                ],
            },
        }
        try:
            resp = requests.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {api_token}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=5,
            )
            resp.raise_for_status()
            logger.info(f"[WHATSAPP Cloud] Sent {event_type} to {clean_phone} for appointment #{appointment_id}")
            return {
                "sent": True,
                "provider": "meta_cloud",
                "to": clean_phone,
                "reschedule_url": reschedule_url,
            }
        except Exception as exc:
            logger.error(f"[WHATSAPP Cloud] Failed for {clean_phone}: {exc}", exc_info=True)
            return {"sent": False, "provider": "meta_cloud", "error": str(exc)}

    # Optional Twilio WhatsApp fallback
    twilio_sid = getattr(settings, "TWILIO_ACCOUNT_SID", "")
    twilio_token = getattr(settings, "TWILIO_AUTH_TOKEN", "")
    twilio_wa_from = getattr(settings, "TWILIO_WHATSAPP_FROM", "")
    if twilio_sid and twilio_token and twilio_wa_from:
        try:
            from twilio.rest import Client
            client = Client(twilio_sid, twilio_token)
            from_val = twilio_wa_from if twilio_wa_from.startswith("whatsapp:") else f"whatsapp:{twilio_wa_from}"
            msg = client.messages.create(
                body=message_body,
                from_=from_val,
                to=f"whatsapp:{clean_phone}",
            )
            logger.info(f"[WHATSAPP Twilio] Sent {event_type} SID={msg.sid} to {clean_phone}")
            return {
                "sent": True,
                "provider": "twilio_whatsapp",
                "sid": msg.sid,
                "to": clean_phone,
                "reschedule_url": reschedule_url,
            }
        except Exception as exc:
            logger.error(f"[WHATSAPP Twilio] Failed for {clean_phone}: {exc}", exc_info=True)
            return {"sent": False, "provider": "twilio_whatsapp", "error": str(exc)}

    # Dev / local fallback logger
    logger.info(
        "[WHATSAPP mock] Dispatched %s to %s: %s",
        event_type,
        clean_phone,
        message_body,
    )
    return {
        "sent": True,
        "provider": "mock",
        "to": clean_phone,
        "reschedule_url": reschedule_url,
        "message": message_body,
    }
