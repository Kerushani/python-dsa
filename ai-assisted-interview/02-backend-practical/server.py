#!/usr/bin/env python3
"""Mock "Wayfare" travel API for interview practice. Stdlib only.

    python server.py                 # http://localhost:8080
    python server.py --token-ttl 10  # make tokens expire faster

Don't read this file while practicing -- treat it as a black box and work from API_DOCS.md.
"""
import argparse
import hashlib
import json
import re
import secrets
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

CLIENT_ID = "candidate"
CLIENT_SECRET = "wayfare-s3cret"

DESTINATIONS = [
    ("lisbon", "Lisbon", "Portugal", "europe", "LIS", 4.7, 140),
    ("porto", "Porto", "Portugal", "europe", "OPO", 4.6, 120),
    ("barcelona", "Barcelona", "Spain", "europe", "BCN", 4.5, 170),
    ("paris", "Paris", "France", "europe", "CDG", 4.4, 230),
    ("rome", "Rome", "Italy", "europe", "FCO", 4.6, 190),
    ("reykjavik", "Reykjavik", "Iceland", "europe", "KEF", 4.3, 260),
    ("prague", "Prague", "Czechia", "europe", "PRG", 4.5, 110),
    ("tokyo", "Tokyo", "Japan", "asia", "HND", 4.8, 200),
    ("kyoto", "Kyoto", "Japan", "asia", "KIX", 4.7, 170),
    ("seoul", "Seoul", "South Korea", "asia", "ICN", 4.6, 160),
    ("bangkok", "Bangkok", "Thailand", "asia", "BKK", 4.4, 80),
    ("hanoi", "Hanoi", "Vietnam", "asia", "HAN", 4.3, 60),
    ("mexico-city", "Mexico City", "Mexico", "americas", "MEX", 4.6, 90),
    ("lima", "Lima", "Peru", "americas", "LIM", 4.2, 85),
    ("vancouver", "Vancouver", "Canada", "americas", "YVR", 4.4, 210),
    ("new-york", "New York", "USA", "americas", "JFK", 4.5, 320),
]
DEST_BY_ID = {d[0]: d for d in DESTINATIONS}
AIRPORTS = {d[4] for d in DESTINATIONS} | {"YYZ", "SFO"}
ACTIVITY_KINDS = [("Walking tour", "culture"), ("Food market crawl", "food"), ("Museum pass", "culture"),
                  ("Sunset cruise", "outdoors"), ("Cooking class", "food"), ("Day hike", "outdoors"),
                  ("Night market", "food"), ("Bike rental", "outdoors"), ("Live music night", "nightlife")]
AIRLINES = ["Aerolux", "SkyBridge", "NorthJet", "PacificAir", "Corvid"]


def h(*parts) -> int:
    return int(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest(), 16)


def dest_json(d):
    return {"id": d[0], "name": d[1], "country": d[2], "region": d[3], "airport_code": d[4],
            "rating": d[5], "avg_daily_cost_usd": d[6]}


def activities_for(dest_id):
    out = []
    count = 5 + h(dest_id) % 4
    for i in range(count):
        name, category = ACTIVITY_KINDS[(h(dest_id, i) + i) % len(ACTIVITY_KINDS)]
        out.append({"id": f"{dest_id}-act-{i + 1}", "destination_id": dest_id,
                    "name": f"{DEST_BY_ID[dest_id][1]} {name}", "category": category,
                    "price_usd": 15 + h(dest_id, i, "p") % 120, "duration_hours": 1 + h(dest_id, i, "d") % 6,
                    "rating": round(3.5 + (h(dest_id, i, "r") % 15) / 10, 1)})
    return out


def flights_for(origin, dest, date):
    out = []
    for i in range(3 + h(origin, dest, date) % 4):
        seed = h(origin, dest, date, i)
        dep_hour = 6 + seed % 16
        duration = 2 + seed % 11
        out.append({"id": f"FL-{origin}-{dest}-{date.replace('-', '')}-{i + 1}", "airline": AIRLINES[seed % len(AIRLINES)],
                    "origin": origin, "destination": dest,
                    "departure": f"{date}T{dep_hour:02d}:{(seed >> 4) % 4 * 15:02d}:00Z",
                    "duration_minutes": duration * 60 + (seed >> 8) % 60,
                    "stops": (seed >> 12) % 3, "price_usd": 180 + (seed >> 16) % 900,
                    "seats_left": (seed >> 20) % 7})
    return out


def flight_by_id(fid):
    m = re.fullmatch(r"FL-([A-Z]{3})-([A-Z]{3})-(\d{4})(\d{2})(\d{2})-(\d+)", fid)
    if not m:
        return None
    date = f"{m[3]}-{m[4]}-{m[5]}"
    return next((f for f in flights_for(m[1], m[2], date) if f["id"] == fid), None)


class State:
    def __init__(self, token_ttl):
        self.lock = threading.Lock()
        self.token_ttl = token_ttl
        self.tokens = {}
        self.flight_calls = 0
        self.flight_times = deque()
        self.bookings = {}
        self.seats_booked = {}
        self.idempotency = {}
        self.new_booking_count = 0
        self.assistant_calls = 0


class Handler(BaseHTTPRequestHandler):
    state: State = None
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print(f"  {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}")

    def send(self, status, body=None, headers=None):
        payload = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Request-Id", secrets.token_hex(6))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def error(self, status, code, message, headers=None):
        self.send(status, {"error": {"code": code, "message": message}}, headers)

    def body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        try:
            data = json.loads(self.rfile.read(length))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None

    def authed(self):
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            self.error(401, "unauthorized", "Missing bearer token")
            return False
        expires = self.state.tokens.get(auth[7:])
        if expires is None:
            self.error(401, "invalid_token", "Unknown token")
            return False
        if time.time() > expires:
            self.error(401, "token_expired", "Access token has expired")
            return False
        return True

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_DELETE(self):
        self.route("DELETE")

    def route(self, method):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        path = url.path.rstrip("/")
        if method == "POST" and path == "/v1/auth/token":
            return self.token()
        if not path.startswith("/v1/"):
            return self.error(404, "not_found", f"No route {path}")
        if not self.authed():
            return
        m = re.fullmatch(r"/v1/destinations/([\w-]+)/activities", path)
        if method == "GET" and path == "/v1/destinations":
            return self.list_destinations(q)
        if method == "GET" and m:
            return self.list_activities(m[1], q)
        if method == "GET" and path == "/v1/flights/search":
            return self.search_flights(q)
        if method == "POST" and path == "/v1/bookings":
            return self.create_booking()
        if method == "GET" and path == "/v1/bookings":
            return self.send(200, {"data": list(self.state.bookings.values())})
        m = re.fullmatch(r"/v1/bookings/([\w-]+)", path)
        if m and method in ("GET", "DELETE"):
            return self.booking_detail(method, m[1])
        if method == "POST" and path == "/v1/assistant/complete":
            return self.assistant()
        self.error(404, "not_found", f"No route {method} {path}")

    def token(self):
        body = self.body()
        if body is None:
            return self.error(400, "invalid_json", "Body must be a JSON object")
        if body.get("client_id") != CLIENT_ID or body.get("client_secret") != CLIENT_SECRET:
            return self.error(401, "invalid_client", "Bad client credentials")
        token = "wf_" + secrets.token_urlsafe(16)
        self.state.tokens[token] = time.time() + self.state.token_ttl
        self.send(200, {"access_token": token, "token_type": "Bearer", "expires_in": self.state.token_ttl})

    def paginate(self, items, q):
        try:
            limit = min(int(q.get("limit", 5)), 5)
            offset = int(q["cursor"], 16) if q.get("cursor") else 0
        except ValueError:
            return self.error(400, "invalid_request", "Bad limit or cursor")
        page = items[offset: offset + limit]
        nxt = format(offset + limit, "x") if offset + limit < len(items) else None
        self.send(200, {"data": page, "next_cursor": nxt})

    def list_destinations(self, q):
        items = [dest_json(d) for d in DESTINATIONS]
        if q.get("region"):
            items = [d for d in items if d["region"] == q["region"]]
        self.paginate(items, q)

    def list_activities(self, dest_id, q):
        if dest_id not in DEST_BY_ID:
            return self.error(404, "not_found", f"Unknown destination {dest_id}")
        self.paginate(activities_for(dest_id), q)

    def search_flights(self, q):
        missing = [k for k in ("origin", "destination", "date") if not q.get(k)]
        if missing:
            return self.error(400, "invalid_request", f"Missing query params: {', '.join(missing)}")
        if q["origin"] not in AIRPORTS or q["destination"] not in AIRPORTS:
            return self.error(400, "invalid_request", "Unknown airport code")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", q["date"]):
            return self.error(400, "invalid_request", "date must be YYYY-MM-DD")
        st = self.state
        with st.lock:
            now = time.time()
            while st.flight_times and now - st.flight_times[0] > 1:
                st.flight_times.popleft()
            if len(st.flight_times) >= 4:
                return self.error(429, "rate_limited", "Max 4 flight searches per second", {"Retry-After": "1"})
            st.flight_times.append(now)
            st.flight_calls += 1
            flaky = st.flight_calls % 4 == 0
        if flaky:
            return self.error(503, "unavailable", "Upstream flight provider unavailable, try again")
        flights = flights_for(q["origin"], q["destination"], q["date"])
        for f in flights:
            f["seats_left"] = max(0, f["seats_left"] - st.seats_booked.get(f["id"], 0))
        self.send(200, {"data": flights})

    def create_booking(self):
        body = self.body()
        if body is None:
            return self.error(400, "invalid_json", "Body must be a JSON object")
        passengers = body.get("passengers")
        if not body.get("flight_id") or not isinstance(passengers, list) or not passengers \
                or not all(isinstance(p, dict) and p.get("name") for p in passengers):
            return self.error(422, "validation_error", "flight_id and a non-empty passengers[{name}] are required")
        st = self.state
        key = self.headers.get("Idempotency-Key")
        fingerprint = json.dumps(body, sort_keys=True)
        with st.lock:
            if key and key in st.idempotency:
                saved_fp, booking_id = st.idempotency[key]
                if saved_fp != fingerprint:
                    return self.error(422, "idempotency_mismatch", "Idempotency-Key reused with a different body")
                return self.send(200, st.bookings[booking_id])
            flight = flight_by_id(body["flight_id"])
            if not flight:
                return self.error(404, "not_found", "Unknown flight_id")
            left = flight["seats_left"] - st.seats_booked.get(flight["id"], 0)
            if len(passengers) > left:
                return self.error(409, "sold_out", f"Only {left} seats left")
            booking_id = "bk_" + secrets.token_hex(5)
            booking = {"id": booking_id, "flight_id": flight["id"], "passengers": passengers,
                       "total_price_usd": flight["price_usd"] * len(passengers), "status": "confirmed"}
            st.bookings[booking_id] = booking
            st.seats_booked[flight["id"]] = st.seats_booked.get(flight["id"], 0) + len(passengers)
            if key:
                st.idempotency[key] = (fingerprint, booking_id)
            st.new_booking_count += 1
            timeout = st.new_booking_count % 3 == 1
        if timeout:
            time.sleep(0.5)
            return self.error(504, "gateway_timeout", "Upstream timed out")
        self.send(201, booking)

    def booking_detail(self, method, booking_id):
        booking = self.state.bookings.get(booking_id)
        if not booking:
            return self.error(404, "not_found", "Unknown booking")
        if method == "DELETE" and booking["status"] == "confirmed":
            booking["status"] = "cancelled"
            self.state.seats_booked[booking["flight_id"]] -= len(booking["passengers"])
        self.send(200, booking)

    def assistant(self):
        body = self.body()
        if body is None or not isinstance(body.get("prompt"), str):
            return self.error(400, "invalid_request", "prompt (string) is required")
        prompt = body["prompt"].lower()
        dest = next((d for d in DEST_BY_ID if d in prompt or DEST_BY_ID[d][1].lower() in prompt), None)
        if not dest:
            return self.send(200, {"id": "cmpl_" + secrets.token_hex(4), "output":
                                   "I'm not sure which destination you mean. Could you clarify?"})
        days_m = re.search(r"(\d+)[ -]day", prompt)
        days = int(days_m[1]) if days_m else 3
        acts = [a["id"] for a in activities_for(dest)]
        with self.state.lock:
            self.state.assistant_calls += 1
            mode = self.state.assistant_calls % 4
        per_day = max(1, min(2, len(acts) // days))
        plan_days = [{"day": d + 1, "activity_ids": [acts[(d * per_day + k) % len(acts)] for k in range(per_day)],
                      "notes": {"pace": "relaxed" if d % 2 else "busy"}} for d in range(days)]
        if mode == 2:
            plan_days[0]["activity_ids"].append(f"{dest}-act-99")
        plan = json.dumps({"destination_id": dest, "days": plan_days}, indent=2)
        output = {
            1: plan[: len(plan) // 2],
            2: f"```json\n{plan}\n```",
            3: f"```json\n{plan}\n```",
            0: f"Sure! Here's a {days}-day plan for {DEST_BY_ID[dest][1]}:\n\n{plan}\n\nHave a great trip!",
        }[mode]
        self.send(200, {"id": "cmpl_" + secrets.token_hex(4), "output": output,
                        "usage": {"prompt_tokens": len(prompt) // 4, "completion_tokens": len(output) // 4}})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--token-ttl", type=int, default=30)
    args = parser.parse_args()
    Handler.state = State(args.token_ttl)
    server = ThreadingHTTPServer(("localhost", args.port), Handler)
    print(f"Wayfare mock API on http://localhost:{args.port} (token TTL {args.token_ttl}s). Ctrl+C to stop.")
    server.serve_forever()


if __name__ == "__main__":
    main()
