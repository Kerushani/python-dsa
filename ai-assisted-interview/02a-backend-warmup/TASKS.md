# Backend Warm-up: Shelf (library API)

Do this **before** `02-backend-practical`. It teaches the same skills (auth, pagination, combining
endpoints, retries, safe writes, model output) one at a time, with a checker that tells you right away
whether each level works. Untimed at first. On a second pass, aim for about 45 minutes total.

No AI. Web search is fine. Work in `starter.py`, read `API_DOCS.md`. Don't open `server.py` or `solution/`.

```bash
cd ai-assisted-interview/02a-backend-warmup
../../.venv/bin/python server.py           # terminal 1, leave running
../../.venv/bin/python check.py 1          # terminal 2: check one level
../../.venv/bin/python check.py            # all levels, stops at the first that isn't done
../../.venv/bin/python starter.py          # try things by hand
```

`check.py` resets the server before each level, so you never have to restart it to clear old data.

## How this maps to the real practical

| Warm-up level | Skill | Practical part |
|---|---|---|
| 1 | `requests` basics, `params=` / `json=` / `headers=`, errors → exceptions | foundation |
| 2–4 | Token, refresh-and-retry-once, cursor pagination | Part 1 |
| 5 | Combine two endpoints, filter, pick the best, raise clearly | Part 2 (logic) |
| 6 | Retry 429 / 503, backoff, caps | Part 2 (resilience) |
| 7 | Idempotency keys, roll back a partial batch | Part 3 |
| 8 | Extract and validate model JSON, retry bad output | Part 4 |

Before each level, read the **Ask first** questions and answer them yourself as if the interviewer had
said "your call". That's the spec-clarifying practice from the interview package.

---

## Level 1: HTTP basics (≈5 min)

No auth yet. These are plain `requests` calls.

1. `ping()`: `GET /ping`, return the parsed JSON.
2. `echo_roundtrip()`: `POST /echo` sending the query param `q=hello`, the JSON body `{"n": 1}` and the
   header `X-Trace: abc`. Return the echoed JSON. The check confirms each one landed in the right place.
3. `ApiError` + `get_public_book(book_id)`: return the book, or raise `ApiError` with `.status` (e.g. 404)
   and `.code` (e.g. `"not_found"`, read from the error body).

**Ask first:** What should a non-JSON error body do? (Fall back to `response.text`.) Do I need a timeout? (Always.)

**Say it out loud:** "`params` goes in the URL, `json` goes in the body, `headers` are headers. I raise on errors so
callers can't mistake an error body for data."

## Level 2: Log in and send the token (≈5 min)

Fill in `ShelfClient.login()`, `request(method, path, **kwargs)` and `me()`.

- `request` is the **one** place HTTP happens. It adds `Authorization: Bearer <token>`, passes `**kwargs` through
  to `self.session.request(...)`, and returns the JSON body or raises `ApiError`.
- Log in lazily (on the first request) and **reuse** the token. The check fails if you log in every call.

**Ask first:** Should the constructor log in, or the first request? Where does the token live?

## Level 3: Expired tokens (≈5 min)

When a request gets `401`, log in again and retry **the same request once**. A second `401` should raise.
The check expires your token on the server instantly, so no waiting.

The check can't tell "retry once" from "retry until it works", so make sure your code can't loop forever.

**Say it out loud:** "Why only once? If a fresh token is still rejected, it's not an expiry problem, and looping
would hammer the server."

## Level 4: Pagination (≈5 min)

`list_books(genre=None)` returns **every** book: 18 in total, 5 fantasy. Pages hold at most 4.

- Loop: request a page, `extend` your list with its `data`, and stop when `next_cursor` is null.
  Otherwise send `cursor=<next_cursor>` with the next request.
- Keep `genre` in the params on **every** page.
- Bonus: put the loop in a `paginate(path, params)` helper. Real APIs have many list endpoints.

## Level 5: Combine data (≈10 min)

```python
reading_plan(client, titles) -> {"picks": [...], "ready_in_days": int}
```

For each title, in order: find the book by title, get its availability, and pick the branch with
`copies_available >= 1` and the smallest `transfer_days` (tie: branch name A–Z).

- Each pick is `{"book_id", "title", "branch", "transfer_days"}`, using the title as the API spells it.
- `ready_in_days` is the largest `transfer_days` across the picks (0 if `titles` is empty).
- Match titles case-insensitively, ignoring surrounding spaces.
- Unknown title: raise `ValueError`. No copies anywhere: raise `LookupError` naming the book.

**Ask first:** Look titles up one by one, or fetch the list once and build a dict? Is the tie-break deterministic?
What happens with an empty list?

**Trap:** the nearest branch often has **0 copies**. Filter first, then pick the minimum.

## Level 6: Retries (≈10 min)

Extend `request()`:

| Response | Do |
|---|---|
| 2xx | Return the JSON |
| 401 (first time) | Log in, retry (Level 3) |
| 429 | Sleep `Retry-After` seconds, retry |
| 503 / 504 | Sleep `base_delay * 2 ** attempt`, retry |
| any other 4xx | Raise immediately; it won't change |
| still failing after `max_retries` retries | Raise `ApiError` |

The check uses `ShelfClient(max_retries=3, base_delay=0.05)`, calls the flaky recommendations endpoint,
5 rate-limited searches, `/v1/outage` (expects exactly 4 attempts) and an unknown book (expects exactly 1).

**Say it out loud:** "Why honour Retry-After instead of my own backoff? The server is telling me exactly when it
will accept the request."

## Level 7: Safe writes (≈10 min)

1. `borrow(client, book_id, member)`: `POST /v1/loans`. The **first** loan the server creates returns `504`
   *after* creating it. Your retry must not create a second loan. (Hint: `Idempotency-Key`, generated once
   per loan, reused by the retries in `request()`.)
2. `borrow_all(client, book_ids, member)`: all or nothing. If any borrow fails (e.g. `409 no_copies`),
   `DELETE` the loans already made, then re-raise the original error. If a return fails, log it and keep going.

**Ask first:** What should `borrow_all` return on success? What if returning a loan also fails?

## Level 8: Model output (≈10 min)

1. `extract_json(text)`: get the JSON object out of plain text, a ```` ```json ```` fence, or prose around it.
   Cut-off or missing JSON raises `ModelOutputError`.
2. `validate_summary(obj, book_id)`: `book_id` matches; `summary` is a non-empty string; `tags` is a list of 1–5
   non-empty strings. Return only `{"book_id", "summary", "tags"}`, or raise `ModelOutputError` with the reason.
3. `summarize(client, book_id, max_attempts=3)`: prompt `POST /v1/assistant`, then extract and validate. On failure,
   log the attempt number, completion `id` and reason, and try again. After `max_attempts`, raise.

The check expects exactly 3 assistant calls for one summary: a cut-off one, one about the wrong book, then a valid one.

---

## When every level passes

1. Reread your `starter.py` as a reviewer would. Are there stray prints, copy-pasted request code, magic numbers,
   or bare `except:`?
2. Explain each level in two sentences, out loud.
3. Then do `02-backend-practical` under a 60-minute timer.

## Python gotchas (all from real practice runs)

| Symptom | Cause |
|---|---|
| `'int' object is not callable` on `response.status_code()` | It's an attribute: `response.status_code`. But `.json()` is a method. |
| `string indices must be integers` | You looped over the response dict (its keys) instead of `response["data"]`. |
| `takes 3 positional arguments but 4 were given` | You passed a dict as `f(..., kwargs)`. Use `f(..., **kwargs)` or keyword arguments. |
| `unexpected keyword argument 'book_id'` | The body dict was unpacked as keyword arguments. Use `json={...}`. |
| f-string `SyntaxError` | Python 3.9 can't reuse the same quote inside `{}`: use `f"{d['title']}"`. |
| `400` with a strange URL | A list or tuple was passed as a param value, so `requests` repeated the key. |
| Results short by one page, or nested lists | Used `append` instead of `extend`, or forgot to send the new cursor. |
