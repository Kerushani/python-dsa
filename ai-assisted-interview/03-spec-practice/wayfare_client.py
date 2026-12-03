"""GIVEN: a working Wayfare client. Treat it like a library the interviewer hands you.

It already handles auth, token refresh, retries (429 / 503 / 504) and pagination, so the prompts in this
folder are about *what* to build, not about HTTP plumbing. Read the method list below, then use it.

    client = WayfareClient()                       # defaults to http://localhost:8080
    client.list_destinations(region=None)          # every destination (all pages)
    client.search_flights("YYZ", "LIS", "2026-12-01")
    client.request("GET", "/v1/bookings")          # any endpoint; returns the JSON body
    client.request("POST", "/v1/bookings", headers={...}, json={...})

Errors raise WayfareError (with .status and .code).
"""
import logging
import time
import uuid
from typing import List, Optional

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
            delay = float(resp.headers.get("Retry-After", 0)) if resp.status_code == 429 else 0
            delay = delay or self.base_delay * 2 ** attempt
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

    def book(self, flight_id: str, passenger_names: List[str]) -> dict:
        """Book one flight (idempotent across retries). Returns the booking."""
        return self.request("POST", "/v1/bookings", headers={"Idempotency-Key": str(uuid.uuid4())},
                            json={"flight_id": flight_id, "passengers": [{"name": n} for n in passenger_names]})

    def cancel(self, booking_id: str) -> dict:
        return self.request("DELETE", f"/v1/bookings/{booking_id}")
