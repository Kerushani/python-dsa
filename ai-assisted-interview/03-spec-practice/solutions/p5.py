"""Prompt 5: "Show a traveller their upcoming trips." (reference)"""
import re
from datetime import datetime, timezone

FLIGHT_ID = re.compile(r"FL-([A-Z]{3})-([A-Z]{3})-(\d{4})(\d{2})(\d{2})-\d+")


def upcoming_trips(client, passenger_name, today=None):
    """Confirmed bookings including passenger_name (case-insensitive, trimmed) dated on/after `today`,
    soonest first: [{"booking_id", "origin", "destination", "date"}].
    Route and date are parsed from the flight id (documented, fragile assumption)."""
    today = today or datetime.now(timezone.utc).date().isoformat()
    wanted = passenger_name.strip().lower()

    trips = []
    for booking in client.request("GET", "/v1/bookings")["data"]:
        if booking["status"] != "confirmed":
            continue
        if wanted not in {p["name"].strip().lower() for p in booking["passengers"]}:
            continue
        m = FLIGHT_ID.fullmatch(booking["flight_id"])
        if not m:
            continue  # unknown id format: skip rather than guess
        trip_date = f"{m[3]}-{m[4]}-{m[5]}"
        if trip_date >= today:  # ISO dates compare correctly as strings
            trips.append({"booking_id": booking["id"], "origin": m[1], "destination": m[2], "date": trip_date})
    return sorted(trips, key=lambda t: t["date"])
