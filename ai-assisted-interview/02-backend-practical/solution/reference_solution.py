"""Reference solution. Only open after a timed attempt.
Run from 02-backend-practical/:  ../../.venv/bin/python solution/reference_solution.py"""
import json
import logging
import time
import uuid
from typing import Dict, List, Optional, Tuple

import requests

BASE_URL = "http://localhost:8080"
CLIENT_ID = "candidate"
CLIENT_SECRET = "wayfare-s3cret"

log = logging.getLogger("wayfare")


class WayfareError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code = status, code


class WayfareClient:
    RETRYABLE = {429, 500, 502, 503, 504}

    def __init__(self, base_url: str = BASE_URL, max_retries: int = 5, base_delay: float = 0.25):
        self.base_url = base_url
        self.session = requests.Session()
        self.max_retries = max_retries
        self.base_delay = base_delay
        self._token: Optional[str] = None

    def _refresh_token(self) -> None:
        resp = self.session.post(f"{self.base_url}/v1/auth/token",
                                 json={"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}, timeout=10)
        resp.raise_for_status()
        self._token = resp.json()["access_token"]

    def request(self, method: str, path: str, **kwargs) -> dict:
        if self._token is None:
            self._refresh_token()
        refreshed = False
        for attempt in range(self.max_retries + 1):
            headers = {**kwargs.pop("headers", {}), "Authorization": f"Bearer {self._token}"}
            kwargs["headers"] = headers
            resp = self.session.request(method, f"{self.base_url}{path}", timeout=10, **kwargs)
            if resp.ok:
                return resp.json()

            err = resp.json().get("error", {}) if resp.content else {}
            code, message = err.get("code", "unknown"), err.get("message", resp.text)
            if resp.status_code == 401 and not refreshed:
                self._refresh_token()
                refreshed = True
                continue
            if resp.status_code not in self.RETRYABLE or attempt == self.max_retries:
                raise WayfareError(resp.status_code, code, message)

            if resp.status_code == 429 and resp.headers.get("Retry-After"):
                delay = float(resp.headers["Retry-After"])
            else:
                delay = self.base_delay * 2 ** attempt
            log.info("%s %s -> %s %s, retrying in %.2fs", method, path, resp.status_code, code, delay)
            time.sleep(delay)
        raise AssertionError("unreachable")

    def paginate(self, path: str, params: Optional[dict] = None) -> List[dict]:
        params = dict(params or {})
        items: List[dict] = []
        while True:
            page = self.request("GET", path, params=params)
            items.extend(page["data"])
            if not page.get("next_cursor"):
                return items
            params["cursor"] = page["next_cursor"]

    def list_destinations(self, region: Optional[str] = None) -> List[dict]:
        return self.paginate("/v1/destinations", {"region": region} if region else None)

    def list_activities(self, destination_id: str) -> List[dict]:
        return self.paginate(f"/v1/destinations/{destination_id}/activities")

    def search_flights(self, origin: str, destination: str, date: str) -> List[dict]:
        return self.request("GET", "/v1/flights/search",
                            params={"origin": origin, "destination": destination, "date": date})["data"]


# Part 2
def cheapest_route(client: WayfareClient, origin_airport: str, stops: List[Tuple[str, str]],
                   passengers: int, max_stops: int = 1) -> dict:
    airports = {d["id"]: d["airport_code"] for d in client.list_destinations()}
    legs, current = [], origin_airport
    for destination_id, date in stops:
        if destination_id not in airports:
            raise ValueError(f"unknown destination {destination_id!r}")
        target = airports[destination_id]
        options = [f for f in client.search_flights(current, target, date)
                   if f["stops"] <= max_stops and f["seats_left"] >= passengers]
        if not options:
            raise LookupError(f"no flight {current}->{target} on {date} for {passengers} pax with <= {max_stops} stops")
        legs.append(min(options, key=lambda f: (f["price_usd"], f["duration_minutes"])))
        current = target
    return {"legs": legs, "passengers": passengers,
            "total_usd": sum(f["price_usd"] for f in legs) * passengers}


# Part 3
def book_route(client: WayfareClient, route: dict, passenger_names: List[str]) -> List[dict]:
    passengers = [{"name": n} for n in passenger_names]
    booked: List[dict] = []
    try:
        for leg in route["legs"]:
            key = str(uuid.uuid4())  # one key per logical booking, reused across retries
            booked.append(client.request("POST", "/v1/bookings", headers={"Idempotency-Key": key},
                                         json={"flight_id": leg["id"], "passengers": passengers}))
    except WayfareError:
        for booking in booked:
            try:
                client.request("DELETE", f"/v1/bookings/{booking['id']}")
            except WayfareError:
                log.exception("failed to cancel %s, needs manual cleanup", booking["id"])
        raise
    return booked


# Part 4
class PlanError(Exception):
    pass


def extract_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise PlanError("no JSON object in output")
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError as e:
        raise PlanError(f"invalid JSON: {e}") from None


def validate_plan(plan: dict, destination_id: str, days: int, activities: Dict[str, dict]) -> List[dict]:
    if plan.get("destination_id") != destination_id:
        raise PlanError(f"wrong destination {plan.get('destination_id')!r}")
    plan_days = plan.get("days")
    if not isinstance(plan_days, list) or sorted(d.get("day") for d in plan_days) != list(range(1, days + 1)):
        raise PlanError(f"days must be exactly 1..{days}")
    seen, result = set(), []
    for day in sorted(plan_days, key=lambda d: d["day"]):
        for aid in day.get("activity_ids", []):
            if aid not in activities:
                raise PlanError(f"unknown activity {aid!r}")
            if aid in seen:
                raise PlanError(f"duplicate activity {aid!r}")
            seen.add(aid)
        result.append({"day": day["day"], "activities": [
            {k: activities[a][k] for k in ("id", "name", "price_usd")} for a in day.get("activity_ids", [])]})
    return result


def plan_days(client: WayfareClient, destination_id: str, days: int, max_attempts: int = 3) -> List[dict]:
    activities = {a["id"]: a for a in client.list_activities(destination_id)}
    prompt = (f"Plan a {days}-day trip to {destination_id}. Respond only with JSON: "
              '{"destination_id": str, "days": [{"day": int, "activity_ids": [str]}]}')
    last_error = None
    for attempt in range(1, max_attempts + 1):
        completion = client.request("POST", "/v1/assistant/complete", json={"prompt": prompt})
        try:
            return validate_plan(extract_json(completion["output"]), destination_id, days, activities)
        except PlanError as e:
            last_error = e
            log.warning("plan attempt %d/%d failed (%s): %s", attempt, max_attempts, completion.get("id"), e)
    raise PlanError(f"no valid plan after {max_attempts} attempts: {last_error}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    client = WayfareClient()

    europe = sorted(client.list_destinations("europe"), key=lambda d: (-d["rating"], d["name"]))
    print("Part 1:", [(d["name"], d["rating"]) for d in europe])

    route = cheapest_route(client, "YYZ", [("lisbon", "2026-12-01"), ("rome", "2026-12-05"),
                                           ("prague", "2026-12-09")], passengers=2)
    print("Part 2:", [(f["id"], f["price_usd"]) for f in route["legs"]], "total", route["total_usd"])

    before = len(client.request("GET", "/v1/bookings")["data"])
    bookings = book_route(client, route, ["Ana", "Ben"])
    after = len(client.request("GET", "/v1/bookings")["data"])
    print("Part 3:", [b["id"] for b in bookings], f"new bookings on server: {after - before}")

    for day in plan_days(client, "lisbon", 3):
        print("Part 4: day", day["day"], [a["name"] for a in day["activities"]])
