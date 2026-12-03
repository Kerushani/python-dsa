"""Prompt 2: "Can you tell me which bookings are affected if a flight gets cancelled?"

Steps:
  1. SPEC: written below (model spec, so study it, then cover it and try to rewrite it from memory).
  2. BUILD (10 min): implement it, following the Plan.
  3. CHECK:  ../../.venv/bin/python check.py 2
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wayfare_client import WayfareClient, WayfareError  # noqa: E402,F401  (given, already works)


def affected_bookings(client, flight_id):
    """
    What it does:
        Given a flight id, return the confirmed bookings on that flight, with their passengers'
        names, so someone can contact those travellers. It only reads data: it never cancels
        or rebooks anything.

        Restate: "So if flight X is cancelled, you want the list of bookings (and the people
        on them) that we'd need to deal with. You want me to FIND them, not handle them. Right?"

    Inputs:
        client     a WayfareClient (auth, retries and pagination are handled there)
        flight_id  str, e.g. "FL-YYZ-LIS-20261201-1"

    Returns:
        list of {"booking_id": str, "passengers": [name, ...]}, in the order the API returns them.
        e.g. [{"booking_id": "bk_1a2b3c4d5e", "passengers": ["Ana", "Ben"]}]
        [] if no confirmed booking is on that flight.

    Raises:
        WayfareError if the API call fails after the client's retries (I don't catch it:
        the caller should know the answer is unavailable, not get a misleading []).

    Edge cases (and what I do for each):
      - Booking already cancelled (status "cancelled") -> excluded. Those travellers aren't affected.
      - Unknown / nonexistent flight_id -> return []. No booking can reference it, so nothing is
        affected. (Alternative: raise. I'd mention it and go with [].)
      - Flight has no bookings -> [].
      - Same passenger on two bookings -> they appear in both. I report bookings, not deduplicated people.
      - Bookings on OTHER flights -> excluded (match flight_id exactly).

    Questions I asked / assumptions I'm making (each with my proposed answer):
      - Find or handle? -> Just find. Cancelling or rebooking is a much bigger task, so it's a follow-up.
      - Include cancelled bookings? -> No, only status == "confirmed".
      - Output shape? -> Booking id plus passenger names, so ops can look up the booking and contact
        the people. (Flat list of names loses which booking they're on.)
      - Unknown flight -> [] (see above).

    Out of scope (v1):
      - Cancelling the flight's bookings, rebooking, refunds, notifying passengers.
      - Validating that flight_id exists (would need a search by route + date; not worth it here).
      - Contact details: the API only stores names.

    API calls this makes:
      GET /v1/bookings, ONE call. It's not paginated (checked API_DOCS.md), so I filter client-side.
      Scale note: fine for a mock. In production I'd want a server-side filter
      (GET /v1/bookings?flight_id=...) instead of downloading every booking.

    Plan:
      1. bookings = client.request("GET", "/v1/bookings")["data"]
      2. keep the ones where booking["flight_id"] == flight_id and booking["status"] == "confirmed"
      3. map each to {"booking_id": b["id"], "passengers": [p["name"] for p in b["passengers"]]}
      4. return the list
    """
    raise NotImplementedError


if __name__ == "__main__":
    client = WayfareClient()   # needs the server: ../../.venv/bin/python ../02-backend-practical/server.py
    # e.g. book something first so there's data:
    #   flight = client.search_flights("YYZ", "LIS", "2026-12-01")[0]
    #   client.book(flight["id"], ["Ana", "Ben"])
    #   print(affected_bookings(client, flight["id"]))
