import sys
import math
from datetime import datetime, timedelta, date, time

sys.path.insert(0, 'backend')

from app.routers.appointments import (
    haversine_distance_km,
    estimate_travel_time_minutes,
    get_doctor_coordinates,
)

def test_haversine_and_travel_time():
    # Berlin Charité (52.5253, 13.3789) to Alexanderplatz (52.5219, 13.4132) ~2.3 km
    lat1, lon1 = 52.5253, 13.3789
    lat2, lon2 = 52.5219, 13.4132
    dist = haversine_distance_km(lat1, lon1, lat2, lon2)
    print(f"Distance Charité -> Alexanderplatz: {dist:.2f} km")
    assert 2.0 < dist < 3.0, f"Expected ~2.3 km, got {dist}"

    # Travel time for 2.3 km at 35 km/h + 10 min buffer
    travel_time, distance = estimate_travel_time_minutes(lat1, lon1, lat2, lon2, average_speed_kmh=35.0, buffer_minutes=10.0)
    print(f"Estimated Travel Time: {travel_time:.1f} mins ({distance:.2f} km)")
    assert 13.0 < travel_time < 16.0, f"Expected ~14 mins, got {travel_time}"

    # Berlin to Munich ~500 km
    munich_lat, munich_lon = 48.1351, 11.5820
    dist_muc = haversine_distance_km(lat1, lon1, munich_lat, munich_lon)
    travel_time_muc, _ = estimate_travel_time_minutes(lat1, lon1, munich_lat, munich_lon)
    print(f"Distance Berlin -> Munich: {dist_muc:.1f} km, Travel time: {travel_time_muc:.1f} mins ({travel_time_muc/60:.1f} hours)")
    assert dist_muc > 450, f"Expected >450 km, got {dist_muc}"
    assert travel_time_muc > 600, f"Expected >10 hours, got {travel_time_muc}"

    # Doctor coordinates fallback
    doc_sample = {"id": 1, "area_pincode": "10117", "hospital_address": "Charitéplatz 1, Berlin"}
    coords = get_doctor_coordinates(doc_sample)
    print(f"Resolved doctor coordinates for 10117: {coords}")
    assert coords == (52.5253, 13.3789), f"Expected Charité coords, got {coords}"

    print("ALL TRAVEL TIME LOGIC TESTS PASSED!")

if __name__ == "__main__":
    test_haversine_and_travel_time()
