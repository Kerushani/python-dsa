"""Shelf warm-up. Work through the levels in TASKS.md, and run check.py after each one.

    ../../.venv/bin/python check.py 1     # check one level
    ../../.venv/bin/python check.py       # check them all
"""
import json
import logging
import time
import uuid

import requests

BASE_URL = "http://localhost:8081"
USERNAME = "reader"
PASSWORD = "open-sesame"

log = logging.getLogger("shelf")


# ---- Level 1: HTTP basics (no auth) ------------------------------------------------

class ApiError(Exception):
    """TODO (Level 1): an error for non-2xx responses. Give it `.status` (int) and `.code` (the API's
    error code string, e.g. "not_found"). Its message should include both."""


def ping():
    """GET /ping and return the JSON body."""
    raise NotImplementedError


def echo_roundtrip():
    """POST /echo with: query param q=hello, JSON body {"n": 1}, header X-Trace: abc.
    Return the JSON body (the server echoes back what it received)."""
    raise NotImplementedError


def get_public_book(book_id):
    """GET /v1/public/books/{book_id}. Return the book, or raise ApiError on a non-2xx response."""
    raise NotImplementedError


# ---- Levels 2, 3, 4 and 6: the client ----------------------------------------------

class ShelfClient:
    def __init__(self, base_url=BASE_URL, max_retries=3, base_delay=0.25):
        self.base_url = base_url
        self.session = requests.Session()
        self.max_retries = max_retries   # used in Level 6
        self.base_delay = base_delay     # used in Level 6

    def login(self):
        """Level 2: POST /v1/login and keep the access token."""
        raise NotImplementedError

    def request(self, method, path, **kwargs):
        """Level 2: send any request with the bearer token; return the JSON body or raise ApiError.
        Level 3: on a 401, log in again and retry once.
        Level 6: retry 429 / 503 / 504 (see TASKS.md)."""
        raise NotImplementedError

    def me(self):
        """Level 2: GET /v1/me."""
        raise NotImplementedError

    def list_books(self, genre=None):
        """Level 4: every book (optionally one genre), following pagination."""
        raise NotImplementedError


# ---- Level 5: combine data ---------------------------------------------------------

def reading_plan(client, titles):
    """See TASKS.md, Level 5."""
    raise NotImplementedError


# ---- Level 7: safe writes ----------------------------------------------------------

def borrow(client, book_id, member):
    """Borrow one book. Must never create two loans, even when the server times out."""
    raise NotImplementedError


def borrow_all(client, book_ids, member):
    """Borrow every book, or none: if one fails, return the ones already borrowed, then raise."""
    raise NotImplementedError


# ---- Level 8: model output ---------------------------------------------------------

class ModelOutputError(Exception):
    """The assistant's output couldn't be parsed or failed validation."""


def extract_json(text):
    """Pull the JSON object out of model text (fences, prose, ...). Raise ModelOutputError if you can't."""
    raise NotImplementedError


def validate_summary(obj, book_id):
    """Check the parsed summary (see TASKS.md). Return {"book_id", "summary", "tags"} or raise ModelOutputError."""
    raise NotImplementedError


def summarize(client, book_id, max_attempts=3):
    """Ask the assistant for a summary; retry bad output up to max_attempts, logging each failure."""
    raise NotImplementedError


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # Try things by hand here; check.py imports this file without running this block.
    print(ping())
