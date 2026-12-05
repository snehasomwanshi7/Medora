"""
AI-Enhanced Patient Notification Copy Generator (GDPR Art. 9 Compliant).

CRITICAL PRIVACY RULE:
Only non-sensitive operational fields (`event_type`, `doctor_name`, `formatted_date`,
`formatted_time`, `clinic_name`, `clinic_address`, `language`) are EVER permitted to
leave the backend toward an external AI provider. Patient names, contact details,
diagnoses, symptoms, and medical specialties are strictly stripped before any API call.
"""

import json
import logging
import re
from typing import Any, Dict

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

# Strict whitelist of keys allowed to be forwarded to external AI APIs
ALLOWED_AI_KEYS = frozenset(
    {
        "event_type",
        "doctor_name",
        "formatted_date",
        "formatted_time",
        "clinic_name",
        "clinic_address",
        "language",
    }
)

_AI_TIMEOUT_SECONDS = 2.5

_STATIC_TEMPLATES = {
    "en": {
        "BOOKING_CONFIRMED": {
            "email_subject": "Medora Appointment Confirmed with Dr. {doctor_name}",
            "email_intro": (
                "Great news — your appointment with Dr. {doctor_name} at {clinic_display} "
                "is confirmed for {formatted_date} at {formatted_time}. Please arrive 10 minutes early "
                "and bring a valid photo ID."
            ),
            "whatsapp_summary": (
                "Medora: Your appointment with Dr. {doctor_name} on {formatted_date} at {formatted_time} "
                "({clinic_display}) is confirmed. Need to change it? Reschedule here:"
            ),
        },
        "APPOINTMENT_RESCHEDULED": {
            "email_subject": "Medora Appointment Updated: Dr. {doctor_name}",
            "email_intro": (
                "Your appointment with Dr. {doctor_name} at {clinic_display} has been updated to "
                "{formatted_date} at {formatted_time}. Your calendar invite has also been refreshed."
            ),
            "whatsapp_summary": (
                "Medora: Your appointment with Dr. {doctor_name} has moved to {formatted_date} at "
                "{formatted_time} ({clinic_display}). Need another slot? Reschedule here:"
            ),
        },
    },
    "de": {
        "BOOKING_CONFIRMED": {
            "email_subject": "Medora Terminbestätigung mit Dr. {doctor_name}",
            "email_intro": (
                "Ihr Termin bei Dr. {doctor_name} ({clinic_display}) am {formatted_date} um {formatted_time} "
                "ist bestätigt. Bitte erscheinen Sie 10 Minuten vorab und bringen Sie einen Ausweis mit."
            ),
            "whatsapp_summary": (
                "Medora: Ihr Termin bei Dr. {doctor_name} am {formatted_date} um {formatted_time} "
                "({clinic_display}) ist bestätigt. Termin verschieben:"
            ),
        },
        "APPOINTMENT_RESCHEDULED": {
            "email_subject": "Medora Terminänderung: Dr. {doctor_name}",
            "email_intro": (
                "Ihr Termin bei Dr. {doctor_name} ({clinic_display}) wurde auf den {formatted_date} um "
                "{formatted_time} verschoben. Die Kalendereinladung wurde aktualisiert."
            ),
            "whatsapp_summary": (
                "Medora: Ihr Termin bei Dr. {doctor_name} wurde auf {formatted_date} um {formatted_time} "
                "verschoben ({clinic_display}). Erneut verschieben:"
            ),
        },
    },
    "es": {
        "BOOKING_CONFIRMED": {
            "email_subject": "Medora Cita Confirmada con Dr. {doctor_name}",
            "email_intro": (
                "Tu cita con Dr. {doctor_name} en {clinic_display} está confirmada para el "
                "{formatted_date} a las {formatted_time}. Por favor llega 10 minutos antes."
            ),
            "whatsapp_summary": (
                "Medora: Tu cita con Dr. {doctor_name} el {formatted_date} a las {formatted_time} "
                "({clinic_display}) está confirmada. Reprogramar aquí:"
            ),
        },
        "APPOINTMENT_RESCHEDULED": {
            "email_subject": "Medora Cita Actualizada: Dr. {doctor_name}",
            "email_intro": (
                "Tu cita con Dr. {doctor_name} en {clinic_display} se actualizó al {formatted_date} "
                "a las {formatted_time}. Hemos actualizado tu invitación de calendario."
            ),
            "whatsapp_summary": (
                "Medora: Tu cita con Dr. {doctor_name} se movió al {formatted_date} a las {formatted_time} "
                "({clinic_display}). Reprogramar aquí:"
            ),
        },
    },
}


def normalize_doctor_name(doctor_name: str) -> str:
    """Return doctor name without duplicate leading 'Dr.' prefix."""
    cleaned = (doctor_name or "Doctor").strip()
    return re.sub(r"^Dr\.?\s+", "", cleaned, flags=re.IGNORECASE).strip() or "Doctor"


def sanitize_ai_context(raw_context: Dict[str, Any]) -> Dict[str, str]:
    """Strip all PII and medical attributes so only whitelisted operational fields remain."""
    lang = str(raw_context.get("language") or "en").lower()[:2]
    if lang not in _STATIC_TEMPLATES:
        lang = "en"

    sanitized: Dict[str, str] = {}
    for key in ALLOWED_AI_KEYS:
        val = raw_context.get(key)
        sanitized[key] = str(val).strip() if val is not None else ""

    sanitized["language"] = lang
    sanitized["doctor_name"] = normalize_doctor_name(sanitized.get("doctor_name", ""))
    event_upper = sanitized.get("event_type", "BOOKING_CONFIRMED").upper()
    if event_upper not in ("BOOKING_CONFIRMED", "APPOINTMENT_RESCHEDULED"):
        event_upper = "BOOKING_CONFIRMED"
    sanitized["event_type"] = event_upper
    return sanitized


def _build_static_copy(ctx: Dict[str, str]) -> Dict[str, str]:
    lang_pack = _STATIC_TEMPLATES.get(ctx["language"], _STATIC_TEMPLATES["en"])
    template = lang_pack.get(ctx["event_type"], lang_pack["BOOKING_CONFIRMED"])
    clinic_display = ctx["clinic_name"] or ctx["clinic_address"] or "Medora Clinic"
    fmt_args = {
        "doctor_name": ctx["doctor_name"],
        "formatted_date": ctx["formatted_date"],
        "formatted_time": ctx["formatted_time"],
        "clinic_display": clinic_display,
    }
    return {
        "email_subject": template["email_subject"].format(**fmt_args),
        "email_intro": template["email_intro"].format(**fmt_args),
        "whatsapp_summary": template["whatsapp_summary"].format(**fmt_args),
    }


def _extract_json_dict(raw_text: str) -> Dict[str, str]:
    """Parse JSON response from AI output safely, stripping markdown fences if present."""
    cleaned = (raw_text or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("AI response is not a JSON object")
    required = ("email_subject", "email_intro", "whatsapp_summary")
    result: Dict[str, str] = {}
    for key in required:
        val = str(parsed.get(key) or "").strip()
        if not val:
            raise ValueError(f"AI response missing non-empty '{key}'")
        result[key] = val[:600]
    return result


def generate_notification_copy(raw_context: Dict[str, Any]) -> Dict[str, str]:
    """
    Generate warm, localized Medora notification copy (Email subject/intro + short WhatsApp summary).

    Strictly enforces <3s network timeout and automatic fallback to static templates.
    Only sanitized operational metadata (`ALLOWED_AI_KEYS`) is sent if AI is enabled.
    """
    ctx = sanitize_ai_context(raw_context)
    fallback = _build_static_copy(ctx)

    ai_enabled = bool(getattr(settings, "AI_NOTIFICATIONS_ENABLED", False))
    api_key = getattr(settings, "AI_API_KEY", "") or getattr(settings, "AI_PROVIDER_API_KEY", "")
    if not ai_enabled or not api_key:
        return fallback

    provider = str(getattr(settings, "AI_PROVIDER", "gemini") or "gemini").lower()
    model = str(getattr(settings, "AI_MODEL", "gemini-2.0-flash") or "gemini-2.0-flash")

    prompt = (
        "You are a healthcare concierge assistant for Medora. Write warm, clear, reassuring "
        "appointment notification copy in language='" + ctx["language"] + "'. "
        "Do NOT include any medical advice, diagnosis, specialty, or speculative details. "
        "Mention carrying ID and arriving 10 minutes early when helpful. "
        "Return STRICT minified JSON with keys: email_subject, email_intro, whatsapp_summary.\n"
        f"Sanitized context: {json.dumps(ctx, ensure_ascii=False)}"
    )

    try:
        if provider == "openai":
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model if "gpt" in model else "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.4,
                    "response_format": {"type": "json_object"},
                },
                timeout=_AI_TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
            return _extract_json_dict(text)

        # Default: Google Gemini REST API
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        resp = requests.post(
            url,
            params={"key": api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
            },
            timeout=_AI_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return _extract_json_dict(text)
    except Exception as exc:
        logger.warning(f"[NotificationAI] Falling back to static template ({provider}): {exc}")
        return fallback
