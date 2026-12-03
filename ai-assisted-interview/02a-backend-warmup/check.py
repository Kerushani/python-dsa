"""Checks your warm-up code against the Shelf server, one level at a time.

    ../../.venv/bin/python check.py          # every level, stops at the first failing one
    ../../.venv/bin/python check.py 3        # just level 3
    ../../.venv/bin/python check.py --solution   # check the reference solution instead

The server must be running (python server.py). Each level resets the server's state first.
"""
import importlib.util
import sys
import time
import traceback
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")  # urllib3's LibreSSL warning on macOS system Python
import requests  # noqa: E402

SERVER = "http://localhost:8081"
HERE = Path(__file__).parent


def load(use_solution):
    path = HERE / ("solution/solution.py" if use_solution else "starter.py")
    spec = importlib.util.spec_from_file_location("candidate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reset():
    requests.post(f"{SERVER}/_reset", timeout=5).raise_for_status()


def stats():
    return requests.get(f"{SERVER}/_debug/stats", timeout=5).json()


def calls(path):
    return stats()["requests"].get(path, 0)


class Fail(Exception):
    pass


def expect(condition, message, hint=None):
    if not condition:
        raise Fail(message + (f"\n      hint: {hint}" if hint else ""))


def expect_raises(fn, exc_type, message, check=None):
    try:
        fn()
    except exc_type as e:
        if check:
            check(e)
        return e
    except NotImplementedError:
        raise
    except Exception as e:
        raise Fail(f"{message}: raised {type(e).__name__}({e}) instead of {exc_type.__name__}")
    raise Fail(f"{message}: nothing was raised, expected {exc_type.__name__}")


# ---- levels ------------------------------------------------------------------------

def level_1(m):
    """HTTP basics: GET, params vs json vs headers, turning errors into exceptions."""
    expect(m.ping() == {"ok": True, "service": "shelf"}, "ping() should return the JSON body as a dict")

    echo = m.echo_roundtrip()
    expect(echo.get("method") == "POST", f"echo: method was {echo.get('method')!r}, expected 'POST'")
    expect(echo.get("query") == {"q": "hello"}, f"echo: query string was {echo.get('query')!r}",
           "query-string values go in params=")
    expect(echo.get("json") == {"n": 1}, f"echo: JSON body was {echo.get('json')!r}",
           "request bodies go in json=")
    expect(echo.get("headers", {}).get("x-trace") == "abc", "echo: X-Trace header missing",
           "headers go in headers=")

    book = m.get_public_book("bk-01")
    expect(book.get("title") == "The Glass Orchard", f"get_public_book('bk-01') returned {book!r}")

    def check_error(e):
        expect(getattr(e, "status", None) == 404, f"ApiError.status was {getattr(e, 'status', None)!r}, expected 404")
        expect(getattr(e, "code", None) == "not_found", f"ApiError.code was {getattr(e, 'code', None)!r}",
               "read the code from the JSON error body: response.json()['error']['code']")
    expect_raises(lambda: m.get_public_book("bk-99"), m.ApiError, "get_public_book('bk-99')", check_error)


def level_2(m):
    """Log in once, send the token on every request."""
    client = m.ShelfClient()
    expect(client.me() == {"username": "reader"}, "client.me() should return {'username': 'reader'}")
    client.me()
    logins = stats()["logins"]
    expect(logins == 1, f"two me() calls logged in {logins} times, expected once",
           "store the token on the client and reuse it")


def level_3(m):
    """Refresh an expired token and retry the request, once."""
    client = m.ShelfClient()
    client.me()
    requests.post(f"{SERVER}/_debug/expire-tokens", timeout=5)
    try:
        result = client.me()
    except Exception as e:
        raise Fail(f"me() after the token expired raised {type(e).__name__}: {e}",
                   ) from None
    expect(result == {"username": "reader"}, f"me() after expiry returned {result!r}")
    expect(stats()["logins"] == 2, f"expected 2 logins (initial + refresh), got {stats()['logins']}")
    expect(calls("GET /v1/me") == 3, f"expected 3 GET /v1/me calls (ok, 401, retry), got {calls('GET /v1/me')}",
           "retry the same request exactly once after refreshing")


def level_4(m):
    """Follow cursors until next_cursor is null."""
    client = m.ShelfClient()
    books = client.list_books()
    expect(len(books) == 18, f"list_books() returned {len(books)} books, expected 18",
           "keep requesting with cursor=next_cursor until next_cursor is null")
    expect(len({b["id"] for b in books}) == 18, "list_books() returned duplicates",
           "pass the new cursor each time, and use extend() not append()")
    expect(calls("GET /v1/books") == 5, f"expected 5 page requests (18 books, 4 per page), got {calls('GET /v1/books')}")

    fantasy = client.list_books("fantasy")
    expect(len(fantasy) == 5 and all(b["genre"] == "fantasy" for b in fantasy),
           f"list_books('fantasy') returned {len(fantasy)} books, expected 5 fantasy books",
           "keep genre in params on every page, not just the first")


def level_5(m):
    """Combine endpoints: titles -> ids -> availability -> best branch."""
    client = m.ShelfClient()
    plan = m.reading_plan(client, ["The Glass Orchard", "the fourth key", "  The Lantern Road "])
    expected = {
        "picks": [
            {"book_id": "bk-01", "title": "The Glass Orchard", "branch": "central", "transfer_days": 0},
            {"book_id": "bk-11", "title": "The Fourth Key", "branch": "harbour", "transfer_days": 3},
            {"book_id": "bk-03", "title": "The Lantern Road", "branch": "eastside", "transfer_days": 1},
        ],
        "ready_in_days": 3,
    }
    expect(plan == expected, f"reading_plan returned\n      {plan}\n      expected\n      {expected}",
           "filter to copies_available >= 1 BEFORE picking the smallest transfer_days")

    expect_raises(lambda: m.reading_plan(client, ["Not A Real Book"]), ValueError, "unknown title")

    def names_book(e):
        expect("Quiet Engine" in str(e), f"error should name the book, got: {e}")
    expect_raises(lambda: m.reading_plan(client, ["The Quiet Engine"]), LookupError,
                  "book with no copies anywhere", names_book)
    expect(m.reading_plan(client, []) == {"picks": [], "ready_in_days": 0}, "empty titles should give an empty plan")


def level_6(m):
    """Retry 503 with backoff, honour Retry-After on 429, cap retries, don't retry 4xx."""
    client = m.ShelfClient(max_retries=3, base_delay=0.05)

    for _ in range(3):
        recs = client.request("GET", "/v1/recommendations", params={"book_id": "bk-01"})
        expect(len(recs["data"]) == 3, f"recommendations returned {recs!r}")

    start = time.time()
    for _ in range(5):
        client.request("GET", "/v1/search", params={"q": "the"})
    elapsed = time.time() - start
    expect(elapsed >= 1.5, f"5 searches finished in {elapsed:.1f}s, which is too fast to have waited on 429s")

    e = expect_raises(lambda: client.request("GET", "/v1/outage"), m.ApiError, "always-down endpoint")
    expect(e.status == 503, f"outage should end with ApiError status 503, got {e.status}")
    expect(calls("GET /v1/outage") == 4, f"expected 4 attempts (1 + max_retries=3), got {calls('GET /v1/outage')}",
           "stop after max_retries and raise")

    e = expect_raises(lambda: client.request("GET", "/v1/books/bk-99"), m.ApiError, "unknown book")
    expect(e.status == 404, f"expected status 404, got {e.status}")
    expect(calls("GET /v1/books/bk-99") == 1, f"a 404 was sent {calls('GET /v1/books/bk-99')} times",
           "4xx errors (except 401 and 429) won't change on retry, so raise immediately")


def level_7(m):
    """Idempotent writes and rolling back a partial batch."""
    client = m.ShelfClient(base_delay=0.05)
    loan = m.borrow(client, "bk-01", "sam")
    expect(loan.get("status") == "active" and loan.get("book_id") == "bk-01", f"borrow returned {loan!r}",
           "the first loan times out with 504 after being created; retry it")
    created = stats()["loans_created"]
    expect(created == 1, f"one borrow() created {created} loans",
           "send an Idempotency-Key, and reuse the SAME key when you retry")

    reset()
    client = m.ShelfClient(base_delay=0.05)
    e = expect_raises(lambda: m.borrow_all(client, ["bk-02", "bk-03", "bk-07"], "sam"), m.ApiError,
                      "borrow_all with a book that has no copies")
    expect(e.status == 409, f"expected the 409 to be re-raised, got status {e.status}")
    loans = requests.Session()
    token = loans.post(f"{SERVER}/v1/login", json={"username": "reader", "password": "open-sesame"}).json()
    active = [l for l in loans.get(f"{SERVER}/v1/loans", params={"member": "sam"},
                                   headers={"Authorization": f"Bearer {token['access_token']}"}).json()["data"]
              if l["status"] == "active"]
    expect(not active, f"sam still has {len(active)} active loans after the batch failed",
           "DELETE the loans you already made, then re-raise")
    expect(stats()["loans_created"] == 2, f"expected 2 loans created before the 409, got {stats()['loans_created']}")


def level_8(m):
    """Extract, validate and retry model output."""
    good = '{"book_id": "bk-01", "summary": "A story.", "tags": ["fantasy"]}'
    samples = {
        "plain JSON": good,
        "markdown fence": f"```json\n{good}\n```",
        "prose around it": f"Sure! Here you go:\n{good}\nEnjoy!",
    }
    for name, text in samples.items():
        try:
            result = m.extract_json(text)
        except NotImplementedError:
            raise
        except Exception as e:
            raise Fail(f"extract_json({name}) raised {type(e).__name__}: {e}") from None
        expect(result.get("book_id") == "bk-01", f"extract_json({name}) returned {result!r}")
    for name, text in {"cut off": good[:30], "no JSON": "I'm not sure which book you mean."}.items():
        expect_raises(lambda: m.extract_json(text), m.ModelOutputError, f"extract_json({name})")

    obj = {"book_id": "bk-01", "summary": "A story.", "tags": ["fantasy"], "extra": 1}
    expect(m.validate_summary(obj, "bk-01") == {"book_id": "bk-01", "summary": "A story.", "tags": ["fantasy"]},
           "validate_summary should return only book_id, summary and tags")
    bad = {
        "wrong book": {**obj, "book_id": "bk-02"},
        "empty summary": {**obj, "summary": "  "},
        "no tags": {**obj, "tags": []},
        "too many tags": {**obj, "tags": list("abcdef")},
        "tags not strings": {**obj, "tags": [1, 2]},
    }
    for name, value in bad.items():
        expect_raises(lambda: m.validate_summary(value, "bk-01"), m.ModelOutputError, f"validate_summary({name})")

    client = m.ShelfClient()
    result = m.summarize(client, "bk-05")
    expect(result.get("book_id") == "bk-05" and result.get("tags"), f"summarize returned {result!r}")
    used = stats()["assistant_calls"]
    expect(used == 3, f"summarize used {used} assistant calls, expected 3 (cut off, wrong id, then valid)")


LEVELS = [level_1, level_2, level_3, level_4, level_5, level_6, level_7, level_8]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    use_solution = "--solution" in sys.argv
    try:
        requests.get(f"{SERVER}/ping", timeout=2)
    except requests.ConnectionError:
        sys.exit("Server isn't running. In another terminal: ../../.venv/bin/python server.py")

    module = load(use_solution)
    selected = [LEVELS[int(a) - 1] for a in args] or LEVELS
    for level in selected:
        number = LEVELS.index(level) + 1
        label = f"Level {number}: {level.__doc__.strip().splitlines()[0]}"
        reset()
        try:
            level(module)
        except NotImplementedError:
            print(f"[ TODO ] {label}")
            if not args:
                break
            continue
        except Fail as e:
            print(f"[ FAIL ] {label}\n      {e}")
            if not args:
                break
            continue
        except Exception:
            print(f"[ERROR ] {label}\n")
            traceback.print_exc()
            if not args:
                break
            continue
        print(f"[ PASS ] {label}")


if __name__ == "__main__":
    main()
