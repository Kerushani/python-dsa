"""Reference solution for the warm-up. Only open after you've tried a level.
Check it the same way as your own code:  ../../.venv/bin/python check.py --solution"""
import json
import logging
import time
import uuid

import requests

BASE_URL = "http://localhost:8081"
USERNAME = "reader"
PASSWORD = "open-sesame"

log = logging.getLogger("shelf")


# ---- Level 1: HTTP basics ----------------------------------------------------------

class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code


def raise_for_error(response):
    """Turn a non-2xx response into an ApiError that carries the API's error code."""
    if response.ok:
        return
    error = response.json().get("error", {}) if response.content else {}
    raise ApiError(response.status_code, error.get("code"), error.get("message", response.text))


def ping():
    response = requests.get(f"{BASE_URL}/ping", timeout=10)
    raise_for_error(response)
    return response.json()


def echo_roundtrip():
    response = requests.post(
        f"{BASE_URL}/echo",
        params={"q": "hello"},          # -> query string
        json={"n": 1},                  # -> JSON body
        headers={"X-Trace": "abc"},     # -> header
        timeout=10,
    )
    raise_for_error(response)
    return response.json()


def get_public_book(book_id):
    response = requests.get(f"{BASE_URL}/v1/public/books/{book_id}", timeout=10)
    raise_for_error(response)
    return response.json()


# ---- Levels 2-4, 6: the client -----------------------------------------------------

class ShelfClient:
    RETRYABLE = {429, 503, 504}

    def __init__(self, base_url=BASE_URL, max_retries=3, base_delay=0.25):
        self.base_url = base_url
        self.session = requests.Session()
        self.max_retries = max_retries
        self.base_delay = base_delay
        self._token = None

    def login(self):
        response = self.session.post(f"{self.base_url}/v1/login",
                                     json={"username": USERNAME, "password": PASSWORD}, timeout=10)
        raise_for_error(response)
        self._token = response.json()["access_token"]

    def _send(self, method, path, **kwargs):
        headers = {**kwargs.pop("headers", {}), "Authorization": f"Bearer {self._token}"}
        return self.session.request(method, f"{self.base_url}{path}", headers=headers, timeout=10, **kwargs)

    def request(self, method, path, **kwargs):
        if self._token is None:
            self.login()
        refreshed = False
        for attempt in range(self.max_retries + 1):
            response = self._send(method, path, **kwargs)
            if response.status_code == 401 and not refreshed:      # Level 3
                self.login()
                refreshed = True
                continue
            if response.status_code not in self.RETRYABLE or attempt == self.max_retries:
                raise_for_error(response)
                return response.json()
            if response.status_code == 429:                         # Level 6
                delay = float(response.headers.get("Retry-After", 1))
            else:
                delay = self.base_delay * 2 ** attempt
            log.info("%s %s -> %s, retrying in %.2fs", method, path, response.status_code, delay)
            time.sleep(delay)

    def me(self):
        return self.request("GET", "/v1/me")

    def paginate(self, path, params=None):                          # Level 4
        params = dict(params or {})
        items = []
        while True:
            page = self.request("GET", path, params=params)
            items.extend(page["data"])
            if not page["next_cursor"]:
                return items
            params["cursor"] = page["next_cursor"]

    def list_books(self, genre=None):
        return self.paginate("/v1/books", {"genre": genre} if genre else None)

    def availability(self, book_id):
        return self.request("GET", f"/v1/books/{book_id}/availability")["data"]


# ---- Level 5: combine data ---------------------------------------------------------

def reading_plan(client, titles):
    books_by_title = {b["title"].lower(): b for b in client.list_books()}
    picks = []
    for title in titles:
        book = books_by_title.get(title.strip().lower())
        if book is None:
            raise ValueError(f"Unknown title {title!r}")
        on_shelf = [row for row in client.availability(book["id"]) if row["copies_available"] >= 1]
        if not on_shelf:
            raise LookupError(f"No copies of {book['title']!r} at any branch")
        best = min(on_shelf, key=lambda row: (row["transfer_days"], row["branch"]))
        picks.append({"book_id": book["id"], "title": book["title"],
                      "branch": best["branch"], "transfer_days": best["transfer_days"]})
    return {"picks": picks, "ready_in_days": max((p["transfer_days"] for p in picks), default=0)}


# ---- Level 7: safe writes ----------------------------------------------------------

def borrow(client, book_id, member):
    return client.request("POST", "/v1/loans",
                          headers={"Idempotency-Key": str(uuid.uuid4())},
                          json={"book_id": book_id, "member": member})


def borrow_all(client, book_ids, member):
    loans = []
    try:
        for book_id in book_ids:
            loans.append(borrow(client, book_id, member))
    except ApiError:
        for loan in loans:
            try:
                client.request("DELETE", f"/v1/loans/{loan['id']}")
            except ApiError:
                log.exception("could not return loan %s, needs manual cleanup", loan["id"])
        raise
    return loans


# ---- Level 8: model output ---------------------------------------------------------

class ModelOutputError(Exception):
    pass


def extract_json(text):
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ModelOutputError("no JSON object in output")
    try:
        value = json.loads(text[start: end + 1])
    except json.JSONDecodeError as e:
        raise ModelOutputError(f"invalid JSON: {e}") from None
    if not isinstance(value, dict):
        raise ModelOutputError("expected a JSON object")
    return value


def validate_summary(obj, book_id):
    if obj.get("book_id") != book_id:
        raise ModelOutputError(f"wrong book_id {obj.get('book_id')!r}, expected {book_id!r}")
    summary = obj.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise ModelOutputError("summary must be a non-empty string")
    tags = obj.get("tags")
    if not isinstance(tags, list) or not 1 <= len(tags) <= 5 \
            or not all(isinstance(t, str) and t.strip() for t in tags):
        raise ModelOutputError("tags must be a list of 1-5 non-empty strings")
    return {"book_id": book_id, "summary": summary.strip(), "tags": tags}


def summarize(client, book_id, max_attempts=3):
    prompt = (f"Summarise book {book_id}. Respond only with JSON: "
              '{"book_id": str, "summary": str, "tags": [str]}')
    last_error = None
    for attempt in range(1, max_attempts + 1):
        completion = client.request("POST", "/v1/assistant", json={"prompt": prompt})
        try:
            return validate_summary(extract_json(completion["output"]), book_id)
        except ModelOutputError as e:
            last_error = e
            log.warning("summary attempt %d/%d failed (%s): %s", attempt, max_attempts, completion["id"], e)
    raise ModelOutputError(f"no valid summary after {max_attempts} attempts: {last_error}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    client = ShelfClient()
    print(reading_plan(client, ["The Glass Orchard", "orbitfall"]))
    print(summarize(client, "bk-01"))
