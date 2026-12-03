# Backend Practical: Trip Planner (mock)

**Time: 60 min total.** No AI. Web search is fine. Work in `starter.py` and read `API_DOCS.md`.
Don't open `server.py` or `solution/`.

Setup (separate terminal):

```bash
cd ai-assisted-interview/02-backend-practical
../../.venv/bin/python server.py --token-ttl 15   # short TTL so you hit expiry
```

Run your code: `../../.venv/bin/python starter.py`

The interviewer cares about whether it works, how you unblock yourself, and code you'd ship:
clear names, no copy-paste, errors handled on purpose, and explaining as you go.

---

## Part 1: Client + auth (≈10 min)

Build a small `WayfareClient` wrapping `requests.Session`.

- Fetch a token and send it on every request.
- When a token expires, get a new one and retry the request transparently (once).
- `list_destinations(region=None)` returns **every** destination, following pagination.

✅ Check: print the European destinations sorted by rating (desc), then name. There are 7.
Run it twice with a 15s wait between, using the same client, to prove refresh works.

## Part 2: Cheapest multi-city route (≈15 min)

```python
cheapest_route(origin_airport, stops: list[tuple[destination_id, date]], passengers, max_stops=1)
```

Example: `cheapest_route("YYZ", [("lisbon", "2026-12-01"), ("rome", "2026-12-05"), ("prague", "2026-12-09")], passengers=2)`
means YYZ→LIS on Dec 1, LIS→FCO on Dec 5, FCO→PRG on Dec 9.

- Look up each destination's airport via the API (don't hard-code it).
- For each leg, pick the cheapest flight with `stops <= max_stops` and `seats_left >= passengers`.
- Return the chosen flights and `total_usd` (price × passengers, summed).
- If a leg has no valid flight, raise a clear error naming the leg.
- Flight search **will** give you `429`s and `503`s. Handle them properly: honour `Retry-After`,
  back off exponentially on `503`, cap the retries, and don't retry `4xx`s that won't change.

## Part 3: Book it safely (≈10 min)

`book_route(route, passenger_names)` books every leg.

- The booking endpoint sometimes returns `504` **after** creating the booking. Your retries must
  never double-book. (Check with `GET /v1/bookings`.)
- If a later leg fails (e.g. `409 sold_out`), cancel the legs you already booked so the traveller
  isn't left with half a trip, then raise.

## Part 4: LLM day planner (≈15 min)

`plan_days(destination_id, days)` asks the assistant for an itinerary and returns a validated plan:

```python
[{"day": 1, "activities": [{"id": ..., "name": ..., "price_usd": ...}, ...]}, ...]
```

- Extract the JSON from the model output (fences, prose, etc.).
- Validate: `destination_id` matches; days are exactly `1..days`; every activity id exists for the
  destination (fetch them from the API); no activity appears twice in the plan.
- If parsing or validation fails, retry (max 3 attempts), then raise an error with the reason.
- Log each failed attempt with the reason (and the completion `id`).

## Follow-ups to talk through (the interviewer will probably ask a few)

1. Your legs are searched one after another. How would you parallelise them without breaking the rate limit?
2. Two threads share one client and the token expires. What goes wrong, and how do you fix it?
3. How would you unit test `cheapest_route` without the server running?
4. Where should retry config live? What would you log or measure in production?
5. The assistant is slow (5s) and costly. What would you cache, and what's the cache key?
6. Booking leg 2 fails and the cancellation of leg 1 *also* fails. Now what?
