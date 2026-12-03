import logging
import time
import uuid
import uuid
import requests

BASE_URL = "http://localhost:8080"
CLIENT_ID = "candidate"
CLIENT_SECRET = "wayfare-s3cret"

log = logging.getLogger("wayfare")


class WayfareError(Exception):
    """A non-2xx response from the Wayfare API, carrying its status and error code."""

    def __init__(self, status, code, message):
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code


class WayfareClient:
    """Thin wrapper around requests.Session: auth, token refresh, retries, pagination."""

    RETRYABLE = {429, 503, 504}

    def __init__(self, base_url: str = BASE_URL, max_retries: int = 5, base_delay: float = 0.25):
        self.base_url = base_url
        self.session = requests.Session()
        self._token = None
        self.max_retries = max_retries
        self.base_delay = base_delay

    # ---- Part 1: auth + transport -------------------------------------------------

    def _refresh_token(self):
        response = self.session.post(
            f"{self.base_url}/v1/auth/token",
            json={"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET},
            timeout=10,
        )
        response.raise_for_status()
        self._token = response.json()["access_token"]

    def _send(self, method, path, **kwargs):
        headers = {**kwargs.pop("headers", {}), "Authorization": f"Bearer {self._token}"}
        return self.session.request(method, f"{self.base_url}{path}", headers=headers, timeout=10, **kwargs)

    def _request(self, method, path, **kwargs):
        """Send a request: refresh the token once on 401, retry 429/503 with a capped backoff."""
        if self._token is None:
            self._refresh_token()
        refreshed = False

        for attempt in range(self.max_retries + 1):
            response = self._send(method, path, **kwargs)
            if response.ok:
                return response.json()

            if response.status_code == 401 and not refreshed:
                self._refresh_token()
                refreshed = True
                continue

            if response.status_code not in self.RETRYABLE or attempt == self.max_retries:
                error = response.json().get("error", {}) if response.content else {}
                raise WayfareError(response.status_code, error.get("code"), error.get("message"))

            if response.status_code == 429:
                delay = float(response.headers.get("Retry-After", 1))
            else:
                delay = self.base_delay * 2 ** attempt
            log.info("%s %s -> %s, retrying in %.2fs", method, path, response.status_code, delay)
            time.sleep(delay)

    def _paginate(self, path, params=None):
        params = dict(params or {})
        items = []
        while True:
            page = self._request("GET", path, params=params)
            items.extend(page["data"])
            if not page["next_cursor"]:
                return items
            params["cursor"] = page["next_cursor"]

    # ---- Endpoints ----------------------------------------------------------------

    def list_destinations(self, region=None):
        return self._paginate("/v1/destinations", {"region": region} if region else None)

    def list_activities(self, destination_id):
        return self._paginate(f"/v1/destinations/{destination_id}/activities")

    def search_flights(self, origin, destination, date):
        params = {"origin": origin, "destination": destination, "date": date}
        return self._request("GET", "/v1/flights/search", params=params)["data"]


# ---- Part 2 -----------------------------------------------------------------------

def cheapest_route(client, origin_airport, stops, passengers, max_stops=1):
    """
    Fly origin -> stops[0] -> stops[1] -> ... in the given order.
    Each stop is (destination_id, "YYYY-MM-DD"); airport codes come from the API.

    For each leg, pick the cheapest flight with stops <= max_stops and
    seats_left >= passengers (tie-break: shorter duration).

    Returns {"legs": [flight, ...], "passengers": n, "total_usd": sum(price) * n}.
    Raises ValueError for bad input, LookupError if a leg has no valid flight.
    """
    if passengers < 1:
        raise ValueError("passengers must be at least 1")

    airports = {d["id"]: d["airport_code"] for d in client.list_destinations()}

    legs = []
    current_airport = origin_airport
    for destination_id, date in stops:
        if destination_id not in airports:
            raise ValueError(f"Unknown destination {destination_id!r}")
        target_airport = airports[destination_id]

        candidates = [
            f for f in client.search_flights(current_airport, target_airport, date)
            if f["stops"] <= max_stops and f["seats_left"] >= passengers
        ]
        if not candidates:
            raise LookupError(
                f"No flight {current_airport}->{target_airport} on {date} "
                f"for {passengers} passengers with <= {max_stops} stops"
            )

        legs.append(min(candidates, key=lambda f: (f["price_usd"], f["duration_minutes"])))
        current_airport = target_airport

    total_usd = sum(f["price_usd"] for f in legs) * passengers
    return {"legs": legs, "passengers": passengers, "total_usd": total_usd}


# ---- Part 3 -----------------------------------------------------------------------

def book_route(client, route, passenger_names):
    """
    flight_id              price  stops     seats
    FL-YYZ-LIS-20261201-1  $199  1 stops  5 seats
    FL-LIS-FCO-20261205-4  $223  1 stops  2 seats
    FL-FCO-PRG-20261209-4  $673  1 stops  3 seats
    
    return [{id:..., flight_id:..., "passengers":[], "total"}, {}]
    """
    # (self, method, path, **kwargs)
    passengers = [{"name": name} for name in passenger_names]
    flight_ids = []
    booked = []
    for leg in route["legs"]:
        flight_ids.append(leg["id"])
    try:
        for flight in flight_ids:
            # One key per leg, made before the request. _request's retries resend the same
            # headers, so a retry after a 504 gets the original booking back, not a second one.
            key = str(uuid.uuid4())
            response = client._request("POST", "/v1/bookings",
                                       headers={"Idempotency-Key": key},
                                       json={"flight_id": flight, "passengers": passengers})
            booked.append({"id": response["id"], "flight_id": response["flight_id"], "passengers": passengers})
    except WayfareError:
        # A later leg failed (e.g. 409 sold_out): cancel the legs already booked, then re-raise.
        for booking in booked:
            try:
                client._request("DELETE", f"/v1/bookings/{booking['id']}")
            except WayfareError:
                log.exception("failed to cancel %s, needs manual cleanup", booking["id"])
        raise
    print(booked)
    return booked
    # raise NotImplementedError  # Part 3


# ---- Part 4 -----------------------------------------------------------------------

def plan_days(client, destination_id, days):
    raise NotImplementedError  # Part 4


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    client = WayfareClient()

    # Part 1
    europe = sorted(client.list_destinations("europe"), key=lambda d: (-d["rating"], d["name"]))
    for d in europe:
        print(f"{d['rating']} {d['name']}")
    print(f"({len(europe)} destinations)\n")

    # Part 2
    route = cheapest_route(
        client, "YYZ",
        [("lisbon", "2026-12-01"), ("rome", "2026-12-05"), ("prague", "2026-12-09")],
        passengers=1,
    )
    for leg in route["legs"]:
        print(f"{leg['id']}  ${leg['price_usd']}  {leg['stops']} stops  {leg['seats_left']} seats")
    print(f"total: ${route['total_usd']}\n")

    # Part 3
    bookings_before = len(client._request("GET", "/v1/bookings")["data"])
    bookings = book_route(client, route, ["Ana"])
    bookings_after = len(client._request("GET", "/v1/bookings")["data"])
    print([b["id"] for b in bookings], f"new bookings on server: {bookings_after - bookings_before}")
