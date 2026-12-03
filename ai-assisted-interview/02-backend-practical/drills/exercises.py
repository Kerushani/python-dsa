"""Drills. Replace each `raise NotImplementedError` and run:  ../../.venv/bin/python drills/check.py"""
import json

import requests

BASE_URL = "http://localhost:8080"
CLIENT_ID = "candidate"
CLIENT_SECRET = "wayfare-s3cret"

# A raw response body, exactly as the server sends it (a string, not a dict yet).
RAW_PAGE = """
{
  "data": [
    {"id": "lisbon", "name": "Lisbon", "country": "Portugal", "region": "europe", "airport_code": "LIS", "rating": 4.7},
    {"id": "tokyo", "name": "Tokyo", "country": "Japan", "region": "asia", "airport_code": "HND", "rating": 4.8},
    {"id": "porto", "name": "Porto", "country": "Portugal", "region": "europe", "airport_code": "OPO", "rating": 4.6},
    {"id": "lima", "name": "Lima", "country": "Peru", "region": "americas", "airport_code": "LIM", "rating": 4.2},
    {"id": "kyoto", "name": "Kyoto", "country": "Japan", "region": "asia", "airport_code": "KIX", "rating": 4.7}
  ],
  "next_cursor": "5"
}
"""

RAW_ERROR = '{"error": {"code": "rate_limited", "message": "Max 4 flight searches per second"}}'


# ---- Part A: reading JSON ----------------------------------------------------------
# makes sure that session is a reusable requests object that remebers things between requests
# session = requests.Session()
def A1_parse_page(raw):
    """Turn the raw JSON string into Python and return (list_of_items, next_cursor).
    A1_parse_page(RAW_PAGE) -> ([{...lisbon...}, ...5 items], "5")
    
    return ([.....], next_cursor)
    """
    page = json.loads(raw)
    return (page["data"], page["next_cursor"])


def A2_first_name(raw):
    """Name of the first destination on the page.  A2_first_name(RAW_PAGE) -> "Lisbon" """
    page = json.loads(raw)
    return (page["data"][0]["name"])


def A3_error_parts(body):
    """body is an already-parsed dict that may or may not look like an API error.
    Return (code, message). Missing pieces become "unknown" and "" (never raise KeyError).
      {"error": {"code": "x", "message": "y"}} -> ("x", "y")
      {"error": {"code": "x"}}                 -> ("x", "")
      {}                                       -> ("unknown", "")"""
    error = body.get("error", {})
    return (error.get("code", "unknown"), error.get("message", ""))
    # raise NotImplementedError


def A4_is_last_page(page):
    """page is a parsed dict. True if there are no more pages (next_cursor missing, None or "")."""
    if page.get("next_cursor") == None or page.get("next_cursor") == "":
        return True
    else:
        return False
    # raise NotImplementedError


# ---- Part B: strings, lists, dicts, sets -------------------------------------------

def B1_label(dest):
    """One-line label.  {"name": "Lisbon", "airport_code": "LIS", "rating": 4.7} -> "Lisbon (LIS) - 4.7" """
    return f"{dest['name']} ({dest['airport_code']}) - {dest['rating']}"


def B2_ids(dests):
    """List of ids, in the same order.  -> ["lisbon", "tokyo", ...]"""
    id_list = []

    for dest in dests:
        id_list.append(dest["id"])
    return id_list


def B3_airport_lookup(dests):
    """Dict from id to airport code.  -> {"lisbon": "LIS", "tokyo": "HND", ...}
    {dest[id]: dest[airport_code]}
    """
    lookup = {}

    for dest in dests:
        lookup[f"{dest['id']}"] = f"{dest['airport_code']}"
    return lookup


def B4_regions(dests):
    """Set of distinct regions.  -> {"europe", "asia", "americas"}"""
    regions = set()

    for dest in dests:
        regions.add(dest["region"])
    return regions


def B5_names_by_country(dests):
    """Dict from country to a list of names, each list sorted A-Z.
    -> {"Portugal": ["Lisbon", "Porto"], "Japan": ["Kyoto", "Tokyo"], "Peru": ["Lima"]}"""
    raise NotImplementedError


def B6_top_rated(dests, n):
    """Names of the n highest-rated, best first; ties broken by name A-Z.
    B6_top_rated(dests, 3) -> ["Tokyo", "Kyoto", "Lisbon"]"""
    raise NotImplementedError


def B7_unique_in_order(items):
    """Remove duplicates but keep first-seen order.  ["b", "a", "b", "c", "a"] -> ["b", "a", "c"]
    (A plain set() loses the order. Use a set to remember what you've seen, plus a list for the result.)"""
    raise NotImplementedError


def B8_missing_ids(requested, known):
    """Which requested ids aren't known? Return them sorted.
    B8_missing_ids(["lisbon", "paris", "tokyo", "oslo"], ["lisbon", "tokyo"]) -> ["oslo", "paris"]"""
    raise NotImplementedError


def B9_cheapest(flights, max_stops, passengers):
    """Cheapest flight with stops <= max_stops and seats_left >= passengers, or None if there isn't one.
    Each flight is {"id", "price_usd", "stops", "seats_left"}."""
    raise NotImplementedError


def B10_join_url(base, path):
    """Join without doubled or missing slashes.
    ("http://h:8080/", "/v1/x") -> "http://h:8080/v1/x"     ("http://h:8080", "v1/x") -> "http://h:8080/v1/x" """
    raise NotImplementedError


# ---- Part C: raw HTTP, the steps _request does for you -----------------------------
# Use plain `requests` here (not WayfareClient). Always pass timeout=10.

def C1_get_token():
    """POST /v1/auth/token with the client credentials as a JSON body. Return the access_token string."""
    response = requests.request("POST", f"{BASE_URL}/v1/auth/token", json={"client_id":CLIENT_ID, "client_secret": CLIENT_SECRET}, timeout=10)
    return response.json().get("access_token", "")

def C2_without_token():
    """GET /v1/destinations with NO Authorization header. Return (status_code, error_code).  -> (401, "unauthorized")"""
    response = requests.request("GET", f"{BASE_URL}/v1/destinations", timeout = 10)
    error_code = response.json().get("error", {}).get("code", "")
    return (response.status_code, error_code)


def C3_bad_token():
    """Same, but with the header `Authorization: Bearer not-a-real-token`.  -> (401, "invalid_token")"""
    response = requests.request("GET", f"{BASE_URL}/v1/auth/token", headers={"Authorization": "Bearer not-a-real-token"}, timeout=10)
    return (response.status_code, response.json().get("error", {}).get("code", ""))


def C4_first_page(token):
    """GET /v1/destinations?region=europe with the token. Return (number_of_items, next_cursor) for that ONE page."""
    response = requests.request("GET", f"{BASE_URL}/v1/destinations", params={"region": "europe"}, headers={"Authorization":f"Bearer {token}"}, timeout=10)
    return (len(response.json().get("data", [])), response.json().get("next_cursor", 0))
    # raise NotImplementedError


def C5_all_ids(token, region):
    """Every destination id in `region`, following next_cursor until it's null. Plain requests, a while loop."""
    raise NotImplementedError


def C6_flight_search_url(token):
    """Search YYZ -> LIS on 2026-12-01 using params=. Return response.url (the full URL requests built).
    If you get a 429 or 503, just try again. You're learning what params= does to the URL, not retries."""
    raise NotImplementedError


# ---- Part D: answers to the trace questions in README.md --------------------------
"""
1.
2.
3.
4.
5.
6.
7.
8.
"""
