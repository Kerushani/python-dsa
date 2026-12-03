"""Drill answers. Check them the same way:  ../../.venv/bin/python drills/check.py --solution"""
import json

import requests

from exercises import BASE_URL, CLIENT_ID, CLIENT_SECRET, RAW_ERROR, RAW_PAGE  # noqa: F401


# ---- Part A ------------------------------------------------------------------------

def A1_parse_page(raw):
    page = json.loads(raw)                 # str -> dict
    return page["data"], page["next_cursor"]


def A2_first_name(raw):
    return json.loads(raw)["data"][0]["name"]


def A3_error_parts(body):
    error = body.get("error", {})          # .get with a default never raises KeyError
    return error.get("code", "unknown"), error.get("message", "")


def A4_is_last_page(page):
    return not page.get("next_cursor")     # None, "" and missing are all falsy


# ---- Part B ------------------------------------------------------------------------

def B1_label(dest):
    return f"{dest['name']} ({dest['airport_code']}) - {dest['rating']}"


def B2_ids(dests):
    return [d["id"] for d in dests]


def B3_airport_lookup(dests):
    return {d["id"]: d["airport_code"] for d in dests}


def B4_regions(dests):
    return {d["region"] for d in dests}


def B5_names_by_country(dests):
    by_country = {}
    for d in dests:
        by_country.setdefault(d["country"], []).append(d["name"])
    return {country: sorted(names) for country, names in by_country.items()}


def B6_top_rated(dests, n):
    ranked = sorted(dests, key=lambda d: (-d["rating"], d["name"]))
    return [d["name"] for d in ranked[:n]]


def B7_unique_in_order(items):
    seen, result = set(), []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def B8_missing_ids(requested, known):
    return sorted(set(requested) - set(known))


def B9_cheapest(flights, max_stops, passengers):
    valid = [f for f in flights if f["stops"] <= max_stops and f["seats_left"] >= passengers]
    return min(valid, key=lambda f: f["price_usd"]) if valid else None


def B10_join_url(base, path):
    return base.rstrip("/") + "/" + path.lstrip("/")


# ---- Part C ------------------------------------------------------------------------

def C1_get_token():
    response = requests.post(f"{BASE_URL}/v1/auth/token",
                             json={"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}, timeout=10)
    response.raise_for_status()
    return response.json()["access_token"]


def C2_without_token():
    response = requests.get(f"{BASE_URL}/v1/destinations", timeout=10)
    return response.status_code, response.json()["error"]["code"]


def C3_bad_token():
    response = requests.get(f"{BASE_URL}/v1/destinations",
                            headers={"Authorization": "Bearer not-a-real-token"}, timeout=10)
    return response.status_code, response.json()["error"]["code"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def C4_first_page(token):
    response = requests.get(f"{BASE_URL}/v1/destinations", params={"region": "europe"},
                            headers=auth(token), timeout=10)
    response.raise_for_status()
    page = response.json()
    return len(page["data"]), page["next_cursor"]


def C5_all_ids(token, region):
    params = {"region": region}
    ids = []
    while True:
        response = requests.get(f"{BASE_URL}/v1/destinations", params=params, headers=auth(token), timeout=10)
        response.raise_for_status()
        page = response.json()
        ids.extend(d["id"] for d in page["data"])
        if not page["next_cursor"]:
            return ids
        params["cursor"] = page["next_cursor"]


def C6_flight_search_url(token):
    for _ in range(5):
        response = requests.get(f"{BASE_URL}/v1/flights/search",
                                params={"origin": "YYZ", "destination": "LIS", "date": "2026-12-01"},
                                headers=auth(token), timeout=10)
        if response.ok:
            return response.url
    response.raise_for_status()


# ---- Part D: trace answers ---------------------------------------------------------
"""
1. search_flights calls  _request("GET", "/v1/flights/search", params={"origin": "YYZ", "destination": "LIS",
   "date": "2026-12-01"}).  Inside _request, method="GET", path="/v1/flights/search", and
   kwargs == {"params": {"origin": "YYZ", "destination": "LIS", "date": "2026-12-01"}}.

2. book_route: {"Idempotency-Key": "<uuid>", "Authorization": "Bearer <token>"}. The caller's headers are
   merged with auth. list_destinations passes no headers, so it's just {"Authorization": "Bearer <token>"}.

3. The token changes when it's refreshed. Building the header at send time means the retry after
   _refresh_token() automatically uses the new token. If it were set once in __init__, every request after the
   first expiry would keep sending the dead token.

4. GET page 1 (200) -> GET page 2 with cursor (401 token_expired) -> POST /v1/auth/token -> GET page 2 with the
   same cursor and new token (200) -> ... continues. The cursor survives because the retry reuses the same kwargs.

5. The first 401 refreshes and `continue`s (refreshed=True). The second 401 isn't retryable, so it raises
   WayfareError. A fresh token being rejected isn't an expiry, so looping would just hammer the auth server.

6. book_route creates the key once, before calling _request, and passes it in headers=. _request's loop calls
   _send(method, path, **kwargs) with the same kwargs each attempt, so the same headers (and key) go out every
   time. The `key = str(uuid.uuid4())` line sitting *outside* _request's loop is what makes it true.

7. Once. 400 isn't in RETRYABLE, so `if response.status_code not in self.RETRYABLE ...: raise` fires on the
   first attempt. Retrying a malformed request can't succeed.

8. The caller's dict would be changed as a side effect: after one call it would still contain an old cursor.
   For example, a shared params dict reused for a second list call would start from the last page and miss items.
   Copying makes _paginate safe to call repeatedly.
"""
