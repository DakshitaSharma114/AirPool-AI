"""Test your OpenRouteService setup with one real request.

Run from the backend folder:  python scripts/check_routing.py
It prints exactly what the provider answered, so problems (wrong key, wrong address, no
internet) are easy to see. It uses 1 of your free daily requests.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from app.config import settings  # noqa: E402
from app.core.geo import Point, haversine_km  # noqa: E402
from app.modules.routing.provider import OrsClient, RoutingUnavailable  # noqa: E402

A, B = Point(18.5822, 73.9197), Point(18.5362, 73.8939)  # two real places in one city

print(f"Address : {settings.ors_base_url}")
if not settings.ors_api_key:
    print("No ORS_API_KEY set. Add it to backend/.env (free key: https://account.heigit.org).")
    print("Until then, distances are estimated as straight line x", settings.road_factor)
    sys.exit(1)
print("Key     : set (" + str(len(settings.ors_api_key)) + " characters)")

url = settings.ors_base_url.rstrip("/") + "/v2/directions/driving-car"
body = {"coordinates": [[A.lng, A.lat], [B.lng, B.lat]], "radiuses": [1000, 1000]}
headers = {"Authorization": settings.ors_api_key, "Accept": "application/json"}
raw = httpx.post(url, json=body, headers=headers, timeout=15)
print(f"Raw call: HTTP {raw.status_code}")
print("Reply   :", raw.text[:300].replace("\n", " "))

try:
    km = OrsClient(settings.ors_base_url, settings.ors_api_key).route_km(A, B)
    print(f"\nOK. Road distance {km:.2f} km, straight line {haversine_km(A, B):.2f} km.")
except RoutingUnavailable as error:
    print("\nThe app could not use that reply:", error)
    print("Check the key, the ORS_BASE_URL setting, and your internet connection.")
    sys.exit(1)
