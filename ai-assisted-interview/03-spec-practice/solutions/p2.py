"""Prompt 2: "Which bookings are affected if a flight gets cancelled?" (reference)"""


def affected_bookings(client, flight_id):
    """Confirmed bookings on flight_id: [{"booking_id", "passengers": [names]}], in API order.
    Cancelled bookings are excluded. An unknown flight_id returns []. Read-only."""
    bookings = client.request("GET", "/v1/bookings")["data"]
    return [
        {"booking_id": b["id"], "passengers": [p["name"] for p in b["passengers"]]}
        for b in bookings
        if b["flight_id"] == flight_id and b["status"] == "confirmed"
    ]
