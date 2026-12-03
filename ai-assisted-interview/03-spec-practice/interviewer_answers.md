# Interviewer's notes (open only after writing your spec)

For each prompt:
- **What they have in mind**: the hidden intent. The interviewer only reveals it if you ask.
- **The question that matters most**: the one that changes the design. Missing it costs the most.
- **Good follow-ups**: edge cases worth raising for *this* problem.
- **How they'd answer**: what you'd hear if you asked. "Your call" means propose something sensible.
- **Model spec**: what a strong candidate reads back.
- **Traps**: what weaker candidates do.

---

## 1. "Write a function that gives me the top destinations."

**What they have in mind:** the top N destinations by rating, optionally filtered to a region, across *all* pages.

**The question that matters most:** "Top by what?" Rating is the obvious choice, but `avg_daily_cost_usd`
(cheapest) is also plausible. Then "how many?"

**Good follow-ups:**
- Region filter? → "Nice to have."
- Ties? → "Your call." (Propose: by name A–Z, so the order is deterministic.)
- N larger than the number of destinations? → Return them all. N ≤ 0? → Raise `ValueError`.
- What to return: full objects or names? → "Full objects is fine."

**Model spec:**
```python
def top_destinations(client, n=5, region=None):
    """Top n destinations by rating (desc), ties by name (A-Z), across all pages.
    region: optional filter (europe | asia | americas).
    Returns up to n destination dicts. Raises ValueError if n < 1."""
```

**Traps:** forgetting pagination (only the first 5 get ranked); a non-deterministic tie order.

---

## 2. "Which bookings are affected if a flight gets cancelled?"

**What they have in mind:** given a `flight_id`, return the **confirmed** bookings on it, with passengers,
so someone can contact them. Read-only.

**The question that matters most:** "Do you want me to *find* them or *handle* them (cancel or rebook)?"
→ "Just find them." Scope cut: rebooking is a much bigger task.

**Good follow-ups:**
- Include already-cancelled bookings? → No, only `status == "confirmed"`.
- Output shape? → "Your call." (Propose: a list of `{booking_id, passengers}`, or a flat list of passenger names.)
- Unknown flight id? → Return an empty list (nothing is affected), or raise? Propose an empty list, but mention it.
- `GET /v1/bookings` isn't paginated, so it's one call. Mention that you checked the docs.

**Model spec:**
```python
def affected_bookings(client, flight_id):
    """Confirmed bookings on flight_id: [{"booking_id", "passengers": [names]}], in API order.
    Cancelled bookings are excluded. An unknown flight_id returns []. Read-only."""
```

**Traps:** cancelling or rebooking without being asked; including cancelled bookings.

---

## 3. "Find me the cheapest flight to Lisbon next week."

**What they have in mind:** search each day of a 7-day window and return the single cheapest valid flight.

**The question that matters most:** "From where, and which dates exactly?" The prompt has no origin.
And "next week" could mean the next 7 days or Monday–Sunday. Propose taking `origin` and `start_date`
parameters and searching 7 days from `start_date`.

**Good follow-ups:**
- Passengers and stops? → "1 passenger, any stops by default. Make them parameters."
- Lisbon by name → look up the airport code through the destinations API (don't hard-code `LIS`).
- **Rate limit:** 7 searches at 4 per second, so you *will* hit 429s and need the retrying client.
  Mentioning this unprompted is a strong signal.
- No valid flight all week → raise `LookupError` naming the route and dates.
- Ties on price? → The earlier departure wins.
- Timezones: departures are UTC. "I'll treat dates as the API's dates" is fine.

**Model spec:**
```python
def cheapest_in_window(client, origin, destination_id, start_date, days=7, passengers=1, max_stops=None):
    """Search start_date .. start_date+days-1 and return the cheapest flight with enough seats
    (and stops <= max_stops if given). Ties: earlier departure. Raises LookupError if none.
    Makes `days` flight searches (rate-limited, so it relies on the client's retries)."""
```

**Traps:** hard-coding today's date or `"YYZ"`; not noticing the call count versus the rate limit.

---

## 4. "Add caching to the client so we stop hitting the API so much."

**What they have in mind:** a small in-memory cache for **GET** responses with a TTL. Destinations rarely change,
but flight seats do.

**The question that matters most:** "What's safe to cache, and for how long?" Destinations are near-static,
so a long TTL is fine. Flight search results change as seats sell, so use a short TTL or no cache.
Bookings and POSTs: never.

**Good follow-ups:**
- Cache key → `(method, path, sorted params)`. **Not** the token: it changes on refresh, but the data doesn't.
- Errors → don't cache them (a 503 shouldn't stick).
- Invalidation → after a successful booking or cancel, drop cached flight searches.
- Size limit → "Not for v1, but I'd use an LRU if memory matters."
- In-memory per client or shared (Redis)? → "In-memory is fine."
- Thread safety? → "Out of scope, but mention it."

- How will you test the TTL without sleeping? → "Make the clock injectable." (A strong candidate proposes this.)

**Model spec:**
```python
class CachingClient(WayfareClient):
    """WayfareClient that caches successful GET responses in memory.
    Key: (path, sorted query params). Never includes the token.
    TTL by path prefix: /v1/destinations 600 s, /v1/flights/search 30 s; any other path is not cached.
    Never caches non-GET requests or errors. A successful POST or DELETE to /v1/bookings clears cached
    flight searches (seats changed).
    __init__(self, *args, clock=time.monotonic, **kwargs): clock is injectable for tests.
    Out of scope: size bounds, cross-process sharing, thread safety (follow-ups)."""
```

**Traps:** caching everything, including bookings; including the token in the key; caching a 503.

---

## 5. "Show a traveller their upcoming trips."

**What they have in mind:** this prompt tests whether you **check the API before promising something**.

**The question that matters most:** "How do we identify the traveller?" The API has **no user or account
concept**. Bookings only have passenger names. A strong candidate spots this in the docs and says so:
"The only link is the passenger name, which is fragile (two Anas?). Is matching by name acceptable for v1?"
→ "Yes, for v1."

**Good follow-ups:**
- Name matching: case-insensitive and whitespace-trimmed? → Yes.
- "Upcoming" relative to what? You need each booking's flight date. The booking only has
  `flight_id`, but the id encodes the date (`FL-YYZ-LIS-20261201-1`), or you can look the flight up.
  Ask which is acceptable. Parsing the id is fragile; propose it explicitly and name the risk. → "Parsing is fine."
- Is a trip **today** upcoming? → "Yes, include today." Make "today" a parameter so it's testable.
- Exclude cancelled bookings. Sort by date, soonest first.
- Output → per trip: booking id, route, date.

**Model spec:**
```python
def upcoming_trips(client, passenger_name, today=None):
    """Confirmed bookings that include passenger_name (case-insensitive, trimmed) whose flight date is on
    or after `today` ("YYYY-MM-DD", default: today's UTC date), sorted soonest first:
    [{"booking_id", "origin", "destination", "date"}], with date as "YYYY-MM-DD".
    The flight date and route come from the flight id (FL-ORG-DST-YYYYMMDD-n): a documented, fragile assumption."""
```

**Traps:** inventing a `/users/{id}/trips` endpoint; assuming bookings have a user id.

---

## 6. "Booking isn't safe enough. Make it safer."

**What they have in mind:** a deliberately vague prompt. They want you to **list the failure modes** and
agree which to fix.

**The question that matters most:** "Safe against what?" Offer the menu, then ask them to pick:
1. Double booking on a timeout retry → idempotency key (`Idempotency-Key`).
2. A half-booked trip when a later leg fails → roll back the earlier legs.
3. Seats selling out between search and booking → handle `409` with a clear error, and maybe re-search.
4. The rollback itself failing → log it and surface it for manual cleanup.
5. Two concurrent bookings by the same client → out of scope unless asked.

→ "1 and 2, and tell me what you'd do about 4."

**Good follow-ups:**
- Which errors are retried? (5xx and 504 yes; 409 and 422 never.)
- Where does the idempotency key come from? (One per leg, generated *before* the retries, so every retry sends the same key.)
- How do we verify it? (Count `GET /v1/bookings` before and after.)

**Model spec:**
```text
book_route books each leg with its own Idempotency-Key (created once, reused across retries), so a 504
can't double-book. If any leg fails, cancel the legs already booked, then re-raise the original error.
If a cancel fails, log the booking id at ERROR and keep cancelling the rest; the raised error lists
anything left un-cancelled. Out of scope: concurrency across processes, automatic re-search on 409.
```

**Traps:** jumping straight into idempotency without asking what "safe" means; fixing all five and running out of time.

---

## 7. "Given a budget, suggest a trip."

**What they have in mind:** a scoping exercise. The full problem is huge, and they want to see you **cut it
down to a v1**.

**The questions that matter most:**
- "What's in the budget?" Flights only, or flights plus daily costs (`avg_daily_cost_usd × days`)?
  → Both, and the outbound flight only.
- "What are we optimising?" The cheapest trip, the best-rated destination that fits, or the most days?
  → "Best-rated destination that fits."
- "What's fixed?" Origin, dates, number of days and passengers → all given as inputs.

**Good follow-ups:**
- Search every destination? That's 16 flight searches against a 4-per-second limit. Propose a region filter, or
  pre-filter by daily cost first (cheap, with no flight calls) to cut the number of searches.
- Nothing fits → return `None`, or raise? Propose returning `None` with the reason, or a clear error.
- Ties on rating → the cheaper total wins.
- Currency → everything is in USD.

**Model spec:**
```python
def suggest_trip(client, budget_usd, origin, date, days, passengers=1, region=None):
    """Best-rated destination whose cost fits the budget:
        cost = cheapest valid outbound flight * passengers + avg_daily_cost_usd * days * passengers.
    Pre-filters destinations whose daily costs alone exceed the budget (saves flight searches).
    Ties: lower cost. Returns {"destination", "flight", "total_usd"}, or raises LookupError if nothing fits.
    Out of scope (v1): return flights, multi-city trips, hotels, currency conversion."""
```

**Traps:** trying to build a multi-city optimiser; not stating what "cost" includes; ignoring the call count.

---

## 8. "The route planner is too slow. Speed it up."

**What they have in mind:** whether you **measure before optimising**, and whether you respect the rate limit.

**The question that matters most:** "Where is the time going, and what's the target?" Propose timing it first.
The likely culprits are:
1. `list_destinations()` on every call, just to map ids to airports → cache it (it's near-static).
2. Sequential flight searches → parallelise the legs, **but** there's a limit of 4 per second, so use a bounded
   pool or a rate limiter, or you'll just buy more 429s.
3. Retry backoff sleeps → check whether most of the time is spent sleeping on 503s.

→ "Typical route is 3 legs, takes about 3 s, target under 1 s. Don't change the results."

**Good follow-ups:**
- Is the result allowed to change? → No, it must be identical.
- Can the cache be stale? → Destinations: yes, for minutes.
- How will you prove it's faster? → Time it before and after, and check the server log's request count.

**Model spec:**
```text
1. Measure: time each phase (destination lookup, each leg's search, sleeps in retries).
2. Cache the id → airport map for 10 min (removes 4 paginated calls per route).
3. Search legs concurrently with at most 4 in flight, behind a shared rate limiter (4 per second).
   Leg order and results are unchanged; failures still name the leg.
Success = the same output, under 1 s for a 3-leg route, with no extra 429s.
Out of scope: changing retry policy, caching flight results.
```

**Traps:** parallelising everything at once (a burst of 429s); optimising before measuring; changing the behaviour.

---

# Scheduling, intervals and grids (9–11)

## 9. "Check a traveller's itinerary for conflicts."

**What they have in mind:** a list of itinerary segments (flights, hotel check-ins, tours), each with a start and
end. Report every **pair** that overlaps, so the traveller knows what to fix.

**The question that matters most:** "What counts as a conflict?" → Overlapping times. Back-to-back
(one ends at 10:00, the next starts at 10:00) is **not** a conflict. Then: "Do connections need a minimum gap?"
→ Good catch: add `min_gap_minutes`, default 0.

**Good follow-ups:**
- Input format? → `[{"id", "start", "end"}]` with ISO datetimes, `"2026-12-01T08:00"`, in any order.
- Can a segment cross midnight? → Yes (a red-eye). Full datetimes make that free; `"HH:MM"` alone would break it.
- Timezones? → Assume they're already normalised to one zone. Out of scope.
- Output? → "Your call." Propose a list of `(id_a, id_b)` pairs, earlier start first, sorted. (Booleans lose
  *which* segments clash.)
- end <= start? → Invalid: raise `ValueError`.

**Model spec:**
```python
def find_conflicts(segments, min_gap_minutes=0):
    """Pairs of segments that overlap, or are closer than min_gap_minutes.
    segments: [{"id", "start": "YYYY-MM-DDTHH:MM", "end": ...}], any order.
    Conflict: next.start < prev.end + gap (touching is fine at gap 0).
    Returns [(id_a, id_b)], a starts first (ties by id), sorted. [] if none.
    Raises ValueError if end <= start. O(n log n + conflicts)."""
```

**Traps:** comparing only *neighbours* after sorting (one long segment can clash with several); assuming the
input is sorted; using `<=`, so back-to-back counts as a conflict; only returning `True`/`False`.

---

## 10. "We run airport shuttles for pickups. How many shuttles do we need?"

**What they have in mind:** the minimum number of shuttles so every pickup is covered (the "meeting rooms II"
pattern), **plus** which shuttle does which pickup, because ops needs a schedule, not just a number.

**The question that matters most:** "Just the count, or the actual schedule?" → Both. Then: "Can a shuttle start
a pickup the minute it finishes one?" → It needs a turnaround: make it `turnaround_minutes`, default 0.

**Good follow-ups:**
- Input format? → `[{"id", "start": "HH:MM", "end": "HH:MM"}]`, one day, any order. Crossing midnight: out of scope.
- Which shuttle gets a pickup when several are free? → "Your call, but it must be deterministic." Propose: handle
  pickups by (start, id) and give each the **lowest-numbered** free shuttle. Shuttles are numbered from 1.
- Output? → `{"count": int, "assignments": {pickup_id: shuttle_number}}`.
- end <= start? → `ValueError`. Empty → `{"count": 0, "assignments": {}}`.

**Model spec:**
```python
def assign_shuttles(pickups, turnaround_minutes=0):
    """Fewest shuttles covering all pickups, and who does what.
    pickups: [{"id", "start": "HH:MM", "end": "HH:MM"}], one day, any order.
    A shuttle finishing at T is free at T + turnaround. Pickups in (start, id) order
    take the lowest-numbered free shuttle (numbered from 1).
    Returns {"count", "assignments": {pickup_id: shuttle}}. Raises ValueError if end <= start.
    O(n log n): sort, a min-heap of (free_at, shuttle) and a min-heap of free shuttle numbers."""
```

**Traps:** returning only the count; treating back-to-back as a clash; picking "any" free shuttle so the
schedule changes from run to run; counting overlaps but forgetting turnaround.

---

## 11. "Simulate the baggage robots moving around the warehouse floor."

**What they have in mind:** a grid with walls and several robots, each with a string of moves. Run the
simulation and return where every robot ends up. The point is pinning down the **rules**, because a simulation
has no single obvious answer.

**The question that matters most:** "What happens when two robots want the same cell, and do they move at
the same time or in turn?" → In turn: each step, robots move one at a time in **sorted id order**. A robot
can't enter a cell that's occupied *at that moment*, so it stays put. (So a robot can follow one that just moved.)

**Good follow-ups:**
- Grid format? → A list of strings, `"."` open and `"#"` wall, row 0 at the top. Positions are `(row, col)`.
- Commands? → `"U" "D" "L" "R"`, one per step.
- Wall or edge? → The move is skipped, with no error. The robot stays.
- Command strings of different lengths? → A robot that's out of commands stays where it is, **and still blocks**.
- Invalid input? → `ValueError` for an unknown letter, a start on a wall or off the grid, or two robots on one start.
- Output? → `{robot_id: (row, col)}`. (Follow-up idea, out of scope: the full path history, or collision counts.)

**Model spec:**
```python
def simulate_robots(grid, robots):
    """grid: list of strings, "." open, "#" wall, row 0 at the top.
    robots: {id: {"start": (row, col), "commands": "UDLR..."}}
    Each step, robots move one at a time in sorted-id order. A move into a wall, off the grid or into an
    occupied cell is skipped. Robots out of commands stay put and still block.
    Returns {id: (row, col)}. Raises ValueError for a bad letter, a bad start or a shared start.
    O(steps × robots), using a set of occupied cells."""
```

**Traps:** using the dict's insertion order instead of a defined order; moving robots "simultaneously" without
saying how conflicts resolve; raising on a wall; dropping robots that finished early from the occupied set;
mixing up (x, y) and (row, col).
