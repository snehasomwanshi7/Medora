"""
Business Logic Helpers for Appointments:
- Haversine great-circle distance & travel-time estimation
- Clinic coordinate resolution with postal code & city fallbacks
- Dynamic time-slot computation utilities
"""

import math
from datetime import date, datetime, time

CANCELLATION_WINDOW_HOURS = 5

CLINIC_COORDINATES = {
    # Berlin
    "10117": (52.5253, 13.3789),
    "13353": (52.5422, 13.3468),
    "12351": (52.4418, 13.4475),
    # Munich
    "81377": (48.1118, 11.4705),
    "81547": (48.0945, 11.5645),
    # Hamburg
    "20099": (53.5574, 10.0195),
    "20246": (53.5916, 9.9754),
    # Cologne
    "50937": (50.9254, 6.9179),
    "50968": (50.8995, 6.9818),
    # Stuttgart
    "70199": (48.7607, 9.1624),
    "70376": (48.8143, 9.1916),
    # Frankfurt
    "60590": (50.0935, 8.6657),
    "60318": (50.1287, 8.6872),
    # Dresden
    "01307": (51.0543, 13.7779),
    # Hannover
    "30625": (52.3831, 9.8037),
}

DOCTOR_DEFAULT_COORDINATES = {
    1: (52.5253, 13.3789),
    2: (52.5422, 13.3468),
    3: (48.1118, 11.4705),
    4: (48.0945, 11.5645),
    5: (53.5574, 10.0195),
    6: (53.5916, 9.9754),
    7: (50.9254, 6.9179),
    8: (50.8995, 6.9818),
    9: (48.7607, 9.1624),
    10: (48.8143, 9.1916),
    11: (50.0935, 8.6657),
    12: (50.1287, 8.6872),
    13: (52.4418, 13.4475),
    14: (51.0543, 13.7779),
    15: (51.0538, 13.7785),
    16: (52.3831, 9.8037),
}


def normalize_naive_dt(dt: datetime) -> datetime:
    """Strip tzinfo if present to align with naive PostgreSQL TIMESTAMP columns."""
    if dt is not None and dt.tzinfo is not None:
        return dt.replace(tzinfo=None)
    return dt


def calculate_age(dob: date) -> int:
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def parse_time_str(t) -> time:
    if isinstance(t, time):
        return t
    if isinstance(t, str):
        parts = t.strip().split(":")
        return time(int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) > 2 else 0)
    return time(9, 0, 0)


def time_to_minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def minutes_to_time(m: int) -> time:
    hours = (m // 60) % 24
    minutes = m % 60
    return time(hours, minutes, 0)


def is_time_in_range(t: time, start: time, end: time) -> bool:
    t_min = time_to_minutes(t)
    return time_to_minutes(start) <= t_min < time_to_minutes(end)


def get_doctor_coordinates(doc) -> tuple[float, float]:
    """
    Resolve (latitude, longitude) for a Doctor model instance or dict.
    Hierarchy: explicit coordinates -> postal code -> default seed ID -> city substring -> Berlin default.
    """
    if isinstance(doc, dict):
        lat = doc.get("latitude")
        lon = doc.get("longitude")
        pincode = (doc.get("area_pincode") or "").strip()
        doc_id = doc.get("id")
        addr = (doc.get("hospital_address") or "").lower()
    else:
        lat = getattr(doc, "latitude", None)
        lon = getattr(doc, "longitude", None)
        pincode = (getattr(doc, "area_pincode", "") or "").strip()
        doc_id = getattr(doc, "id", None)
        addr = (getattr(doc, "hospital_address", "") or "").lower()

    if lat is not None and lon is not None:
        return float(lat), float(lon)

    if pincode in CLINIC_COORDINATES:
        return CLINIC_COORDINATES[pincode]

    if doc_id in DOCTOR_DEFAULT_COORDINATES:
        return DOCTOR_DEFAULT_COORDINATES[doc_id]

    if "berlin" in addr:
        return (52.5200, 13.4050)
    elif "münchen" in addr or "munich" in addr:
        return (48.1351, 11.5820)
    elif "hamburg" in addr:
        return (53.5511, 9.9937)
    elif "köln" in addr or "cologne" in addr:
        return (50.9375, 6.9603)
    elif "frankfurt" in addr:
        return (50.1109, 8.6821)
    elif "stuttgart" in addr:
        return (48.7758, 9.1829)
    elif "dresden" in addr:
        return (51.0504, 13.7373)
    elif "hannover" in addr:
        return (52.3759, 9.7320)

    return (52.5200, 13.4050)


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points on Earth in kilometers."""
    radius_km = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return radius_km * c


def estimate_travel_time_minutes(
    patient_lat: float,
    patient_lon: float,
    doctor_lat: float,
    doctor_lon: float,
    average_speed_kmh: float = 35.0,
    buffer_minutes: float = 10.0,
) -> tuple[float, float]:
    """
    Returns (estimated_travel_time_minutes, distance_km) using urban speed + 10-min buffer.
    """
    distance_km = haversine_distance_km(patient_lat, patient_lon, doctor_lat, doctor_lon)
    travel_time_minutes = (distance_km / average_speed_kmh) * 60.0 + buffer_minutes
    return travel_time_minutes, distance_km
