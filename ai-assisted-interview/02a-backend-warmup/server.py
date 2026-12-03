#!/usr/bin/env python3
"""Mock "Shelf" library API for the backend warm-up. Stdlib only.

    python server.py                  # http://localhost:8081
    python server.py --token-ttl 10   # make tokens expire faster

Treat this as a black box and work from API_DOCS.md. check.py resets its state between levels.
"""
import argparse
import base64
import hashlib
import json
import re
import secrets
import threading
import time
from collections import Counter, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

USERNAME = "reader"
PASSWORD = "open-sesame"
PAGE_LIMIT = 4
BRANCHES = ["central", "eastside", "harbour"]

BOOKS = [
    ("bk-01", "The Glass Orchard", "Mara Venn", "fantasy", 2019, 4.6),
    ("bk-02", "Ashes of Tallow", "Oren Pike", "fantasy", 2015, 4.2),
    ("bk-03", "The Lantern Road", "Ines Calder", "fantasy", 2021, 4.4),
    ("bk-04", "Saltwind", "Oren Pike", "fantasy", 2012, 3.9),
    ("bk-05", "Crown of Moths", "Mara Venn", "fantasy", 2018, 4.7),
    ("bk-06", "Orbitfall", "Dev Raman", "scifi", 2020, 4.5),
    ("bk-07", "The Quiet Engine", "Lena Ostrova", "scifi", 2017, 4.1),
    ("bk-08", "Red Static", "Dev Raman", "scifi", 2022, 4.3),
    ("bk-09", "Low Earth Hours", "Theo Marsh", "scifi", 2014, 4.0),
    ("bk-10", "Parallax Garden", "Lena Ostrova", "scifi", 2023, 4.8),
    ("bk-11", "The Fourth Key", "Ada Quill", "mystery", 2016, 4.2),
    ("bk-12", "Murder at Millbrook", "Ada Quill", "mystery", 2011, 3.8),
    ("bk-13", "A Room Without Doors", "Sami Holt", "mystery", 2019, 4.5),
    ("bk-14", "Coldwater Lane", "Sami Holt", "mystery", 2021, 4.1),
    ("bk-15", "Empires of Salt", "R. Okafor", "history", 2013, 4.4),
    ("bk-16", "The Long Winter War", "Hanna Berg", "history", 2018, 4.6),
    ("bk-17", "Rivers and Kings", "R. Okafor", "history", 2020, 4.0),
    ("bk-18", "Paper Cities", "Hanna Berg", "history", 2022, 4.3),
]
BOOK_BY_ID = {b[0]: b for b in BOOKS}
NO_COPIES = {"bk-07"}  # nothing on the shelves anywhere


def h(*parts) -> int:
    return int(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest(), 16)


def book_json(b):
    return {"id": b[0], "title": b[1], "author": b[2], "genre": b[3], "year": b[4], "rating": b[5]}


def availability_for(book_id):
    rows = []
    for branch in BRANCHES:
        copies = 0 if book_id in NO_COPIES else h(book_id, branch) % 3
        transfer = 0 if branch == "central" else 1 + h(book_id, branch, "t") % 4
        rows.append({"branch": branch, "copies_available": copies, "transfer_days": transfer})
    if book_id not in NO_COPIES and not any(r["copies_available"] for r in rows):
        rows[-1]["copies_available"] = 1
    return rows


def total_copies(book_id):
    return sum(r["copies_available"] for r in availability_for(book_id))


def encode_cursor(offset):
    return base64.urlsafe_b64encode(f"offset={offset}".encode()).decode().rstrip("=")


def decode_cursor(cursor):
    raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
    if not raw.startswith("offset="):
        raise ValueError(cursor)
    return int(raw[len("offset="):])


class State:
    def __init__(self, token_ttl):
        self.lock = threading.Lock()
        self.token_ttl = token_ttl
        self.reset()

    def reset(self):
        self.tokens = {}
        self.logins = 0
        self.requests = Counter()
        self.recommendation_calls = 0
        self.search_times = deque()
        self.loans = {}
        self.on_loan = Counter()
        self.idempotency = {}
        self.loans_created = 0
        self.assistant_calls = 0


class Handler(BaseHTTPRequestHandler):
    state: State = None
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print(f"  {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}")

    # ---- plumbing -----------------------------------------------------------

    def send(self, status, body=None, headers=None):
        payload = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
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
        expires = self.state.tokens.get(auth[len("Bearer "):])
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

    # ---- routing ------------------------------------------------------------

    def route(self, method):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        path = url.path.rstrip("/") or "/"
        st = self.state

        if path.startswith("/_debug") or path == "/_reset":
            return self.debug(method, path)
        with st.lock:
            st.requests[f"{method} {path}"] += 1

        # public, no auth
        if method == "GET" and path == "/ping":
            return self.send(200, {"ok": True, "service": "shelf"})
        if path == "/echo" and method in ("GET", "POST"):
            body = self.body() if method == "POST" else None
            return self.send(200, {"method": method, "query": q, "json": body,
                                   "headers": {k.lower(): v for k, v in self.headers.items()}})
        m = re.fullmatch(r"/v1/public/books/([\w-]+)", path)
        if method == "GET" and m:
            return self.get_book(m[1])
        if method == "POST" and path == "/v1/login":
            return self.login()

        if not path.startswith("/v1/"):
            return self.error(404, "not_found", f"No route {method} {path}")
        if not self.authed():
            return

        if method == "GET" and path == "/v1/me":
            return self.send(200, {"username": USERNAME})
        if method == "GET" and path == "/v1/books":
            return self.list_books(q)
        m = re.fullmatch(r"/v1/books/([\w-]+)/availability", path)
        if method == "GET" and m:
            if m[1] not in BOOK_BY_ID:
                return self.error(404, "not_found", f"Unknown book {m[1]}")
            return self.send(200, {"data": availability_for(m[1])})
        m = re.fullmatch(r"/v1/books/([\w-]+)", path)
        if method == "GET" and m:
            return self.get_book(m[1])
        if method == "GET" and path == "/v1/recommendations":
            return self.recommendations(q)
        if method == "GET" and path == "/v1/search":
            return self.search(q)
        if method == "GET" and path == "/v1/outage":
            return self.error(503, "unavailable", "This endpoint is always down")
        if method == "POST" and path == "/v1/loans":
            return self.create_loan()
        if method == "GET" and path == "/v1/loans":
            loans = [l for l in st.loans.values() if not q.get("member") or l["member"] == q["member"]]
            return self.send(200, {"data": loans})
        m = re.fullmatch(r"/v1/loans/([\w-]+)", path)
        if method == "DELETE" and m:
            return self.return_loan(m[1])
        if method == "POST" and path == "/v1/assistant":
            return self.assistant()
        self.error(404, "not_found", f"No route {method} {path}")

    # ---- handlers -----------------------------------------------------------

    def debug(self, method, path):
        st = self.state
        with st.lock:
            if method == "POST" and path == "/_reset":
                st.reset()
                return self.send(200, {"ok": True})
            if method == "POST" and path == "/_debug/expire-tokens":
                for token in st.tokens:
                    st.tokens[token] = 0
                return self.send(200, {"expired": len(st.tokens)})
            if method == "GET" and path == "/_debug/stats":
                return self.send(200, {"logins": st.logins, "requests": dict(st.requests),
                                       "loans_created": st.loans_created,
                                       "assistant_calls": st.assistant_calls})
        self.error(404, "not_found", f"No route {method} {path}")

    def login(self):
        body = self.body()
        if body is None:
            return self.error(400, "invalid_json", "Body must be a JSON object")
        if body.get("username") != USERNAME or body.get("password") != PASSWORD:
            return self.error(401, "invalid_credentials", "Wrong username or password")
        token = "sh_" + secrets.token_urlsafe(12)
        with self.state.lock:
            self.state.tokens[token] = time.time() + self.state.token_ttl
            self.state.logins += 1
        self.send(200, {"access_token": token, "token_type": "Bearer", "expires_in": self.state.token_ttl})

    def get_book(self, book_id):
        book = BOOK_BY_ID.get(book_id)
        if not book:
            return self.error(404, "not_found", f"Unknown book {book_id}")
        self.send(200, book_json(book))

    def list_books(self, q):
        items = [book_json(b) for b in BOOKS]
        if q.get("genre"):
            items = [b for b in items if b["genre"] == q["genre"]]
        try:
            limit = max(1, min(int(q.get("limit", PAGE_LIMIT)), PAGE_LIMIT))
            offset = decode_cursor(q["cursor"]) if q.get("cursor") else 0
        except (ValueError, UnicodeDecodeError):
            return self.error(400, "invalid_request", "Bad limit or cursor")
        page = items[offset: offset + limit]
        nxt = encode_cursor(offset + limit) if offset + limit < len(items) else None
        self.send(200, {"data": page, "next_cursor": nxt})

    def recommendations(self, q):
        book = BOOK_BY_ID.get(q.get("book_id", ""))
        if not book:
            return self.error(400, "invalid_request", "book_id query param must be a known book")
        with self.state.lock:
            self.state.recommendation_calls += 1
            flaky = self.state.recommendation_calls % 2 == 1
        if flaky:
            return self.error(503, "unavailable", "Recommendation engine warming up, try again")
        same_genre = [b[0] for b in BOOKS if b[3] == book[3] and b[0] != book[0]]
        self.send(200, {"data": same_genre[:3]})

    def search(self, q):
        if not q.get("q"):
            return self.error(400, "invalid_request", "Missing query param: q")
        st = self.state
        with st.lock:
            now = time.time()
            while st.search_times and now - st.search_times[0] > 1:
                st.search_times.popleft()
            if len(st.search_times) >= 2:
                return self.error(429, "rate_limited", "Max 2 searches per second", {"Retry-After": "1"})
            st.search_times.append(now)
        term = q["q"].lower()
        self.send(200, {"data": [book_json(b) for b in BOOKS if term in b[1].lower()]})

    def create_loan(self):
        body = self.body()
        if body is None:
            return self.error(400, "invalid_json", "Body must be a JSON object")
        if not isinstance(body.get("book_id"), str) or not isinstance(body.get("member"), str) or not body["member"]:
            return self.error(422, "validation_error", "book_id and member (strings) are required")
        st = self.state
        key = self.headers.get("Idempotency-Key")
        fingerprint = json.dumps(body, sort_keys=True)
        with st.lock:
            if key and key in st.idempotency:
                saved_fp, loan_id = st.idempotency[key]
                if saved_fp != fingerprint:
                    return self.error(422, "idempotency_mismatch", "Idempotency-Key reused with a different body")
                return self.send(200, st.loans[loan_id])
            if body["book_id"] not in BOOK_BY_ID:
                return self.error(404, "not_found", f"Unknown book {body['book_id']}")
            left = total_copies(body["book_id"]) - st.on_loan[body["book_id"]]
            if left <= 0:
                return self.error(409, "no_copies", f"No copies of {body['book_id']} left to lend")
            loan_id = "ln_" + secrets.token_hex(4)
            loan = {"id": loan_id, "book_id": body["book_id"], "member": body["member"], "status": "active"}
            st.loans[loan_id] = loan
            st.on_loan[body["book_id"]] += 1
            if key:
                st.idempotency[key] = (fingerprint, loan_id)
            st.loans_created += 1
            timeout = st.loans_created % 2 == 1
        if timeout:
            time.sleep(0.3)
            return self.error(504, "gateway_timeout", "Upstream timed out")
        self.send(201, loan)

    def return_loan(self, loan_id):
        st = self.state
        with st.lock:
            loan = st.loans.get(loan_id)
            if not loan:
                return self.error(404, "not_found", f"Unknown loan {loan_id}")
            if loan["status"] == "active":
                loan["status"] = "returned"
                st.on_loan[loan["book_id"]] -= 1
        self.send(200, loan)

    def assistant(self):
        body = self.body()
        if body is None or not isinstance(body.get("prompt"), str):
            return self.error(400, "invalid_request", "prompt (string) is required")
        cid = "cmpl_" + secrets.token_hex(4)
        m = re.search(r"bk-\d\d", body["prompt"])
        if not m or m[0] not in BOOK_BY_ID:
            return self.send(200, {"id": cid, "output": "Which book do you mean? Please include its id."})
        book = BOOK_BY_ID[m[0]]
        with self.state.lock:
            self.state.assistant_calls += 1
            mode = self.state.assistant_calls % 4
        summary = {"book_id": book[0],
                   "summary": f"{book[1]} is a {book[3]} novel by {book[2]}, first published in {book[4]}.",
                   "tags": [book[3], "fiction" if book[3] != "history" else "non-fiction"]}
        if mode == 2:
            summary["book_id"] = "bk-99"
        text = json.dumps(summary, indent=2)
        output = {
            1: text[: len(text) // 2],
            2: f"```json\n{text}\n```",
            3: f"Here's a summary of {book[1]}:\n\n{text}\n\nHappy reading!",
            0: f"```json\n{text}\n```",
        }[mode]
        self.send(200, {"id": cid, "output": output})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8081)
    parser.add_argument("--token-ttl", type=int, default=30)
    args = parser.parse_args()
    Handler.state = State(args.token_ttl)
    server = ThreadingHTTPServer(("localhost", args.port), Handler)
    print(f"Shelf mock API on http://localhost:{args.port} (token TTL {args.token_ttl}s). Ctrl+C to stop.")
    server.serve_forever()


if __name__ == "__main__":
    main()
