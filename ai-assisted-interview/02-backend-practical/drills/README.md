# Drills: JSON, collections, and how `_request` works (≈40 min)

Small exercises to make the Python in `starter.py` feel automatic: reading JSON, strings, lists, dicts,
sets, small helpers, and raw HTTP with a token. No AI. Don't open `solution.py` until you've tried.

```bash
cd ai-assisted-interview/02-backend-practical
../../.venv/bin/python server.py                 # terminal 1 (needed for Part C only)
../../.venv/bin/python drills/check.py           # terminal 2: checks every drill
../../.venv/bin/python drills/check.py B3        # one drill
```

Work in `drills/exercises.py`. Each function has a docstring with an example, and `check.py` prints
PASS / FAIL (with what it got vs. expected) / TODO.

| Part | What it trains | Server? |
|---|---|---|
| A | Reading JSON: `json.loads`, nested access, `.get` with defaults | no |
| B | Strings, lists, dicts, sets, and helper functions on API-shaped data | no |
| C | Raw `requests` with a token: how auth, headers, params and pagination actually work | yes |
| D | Reading `starter.py`: trace questions, answered in your own words | no |

Part C is what `_request` does for you, by hand. Once you've written it yourself, `_request` is just those
steps in a function.

## Part D: trace `starter.py` (write your answers at the bottom of `exercises.py`)

Use `WayfareClient` in `starter.py`. Answer in 1–3 sentences each, then compare with the bottom of `solution.py`.

1. `cheapest_route` calls `client.search_flights("YYZ", "LIS", "2026-12-01")`. Write out the exact arguments
   `_request` receives, and what `kwargs` is inside it.
2. In `_send`, what's in `headers` when `book_route` calls `_request`? And when `list_destinations` does?
3. Why does `_send` build the `Authorization` header on every call instead of setting it once in `__init__`?
4. The token expires between page 1 and page 2 of `list_destinations`. List every HTTP request that happens,
   in order.
5. The server returns `401` twice in a row for the same request. What does `_request` do, and why is that
   better than looping?
6. A booking POST gets `504`, then `201`. Why is the `Idempotency-Key` the same on both attempts? Which line
   makes that true?
7. A search gets `400 invalid_request`. How many times is it sent? Which line decides that?
8. What would break if `_paginate` did `params["cursor"] = ...` on the caller's dict instead of `dict(params or {})`?
