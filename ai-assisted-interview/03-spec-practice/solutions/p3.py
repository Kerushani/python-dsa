"""Prompt 3: "Find me the cheapest flight to Lisbon next week." (reference)"""
from datetime import date, timedelta


def cheapest_in_window(client, origin, destination_id, start_date, days=7, passengers=1, max_stops=None):
    """Search start_date .. start_date+days-1 and return the cheapest flight with enough seats
    (and stops <= max_stops if given). Ties: earlier departure. Raises LookupError if none.
    Makes `days` flight searches (rate-limited, so it relies on the client's retries)."""
    airports = {d["id"]: d["airport_code"] for d in client.list_destinations()}
    if destination_id not in airports:
        raise ValueError(f"Unknown destination {destination_id!r}")
    target = airports[destination_id]
    first_day = date.fromisoformat(start_date)

    candidates = []
    for offset in range(days):
        day = (first_day + timedelta(days=offset)).isoformat()
        candidates += [
            f for f in client.search_flights(origin, target, day)
            if f["seats_left"] >= passengers and (max_stops is None or f["stops"] <= max_stops)
        ]
    if not candidates:
        raise LookupError(f"No flight {origin}->{target} between {start_date} and "
                          f"{(first_day + timedelta(days=days - 1)).isoformat()} for {passengers} passengers")
    return min(candidates, key=lambda f: (f["price_usd"], f["departure"]))
