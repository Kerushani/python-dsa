"""Acceptance tests for your implementations, built from the interviewer's answers.

    ../../.venv/bin/python check.py 3            # check work/p3.py
    ../../.venv/bin/python check.py 3 --solution # check solutions/p3.py

Starts its own fresh Wayfare server on a private port for every run, so you don't need one running
and earlier bookings never leak into the results.

When a test fails, it tells you which question would have revealed the requirement. That's the point:
a failing test here usually means a missing question in your spec, not just a bug.
"""
import importlib.util
import socket
import subprocess
import sys
import time
import traceback
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")  # urllib3's LibreSSL warning on macOS system Python
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import requests  # noqa: E402
from wayfare_client import WayfareClient, WayfareError  # noqa: E402

SERVER = HERE.parent / "02-backend-practical" / "server.py"
SPEC_ONLY = {6: "booking safety (you built it in 02-backend-practical Part 3)", 8: "performance"}


class Fail(Exception):
    pass


def expect(condition, message):
    if not condition:
        raise Fail(message)


def raises(fn, exc_type):
    try:
        fn()
    except exc_type:
        return True
    except NotImplementedError:
        raise
    except Exception as e:
        raise Fail(f"raised {type(e).__name__}({e}), expected {exc_type.__name__}")
    raise Fail(f"nothing was raised, expected {exc_type.__name__}")


class CallCounter:
    """Counts real HTTP requests a client makes (wraps its session)."""

    def __init__(self, client):
        self.calls = []
        original = client.session.request

        def counted(method, url, *args, **kwargs):
            self.calls.append((method, url.split("localhost")[-1]))
            return original(method, url, *args, **kwargs)

        client.session.request = counted

    def since(self, mark):
        return len(self.calls) - mark


# ---- tests per prompt: (title, test_fn, question that reveals it) ------------------

def p1_tests(m, url):
    oracle = WayfareClient(url)
    every = sorted(oracle.list_destinations(), key=lambda d: (-d["rating"], d["name"]))
    names = lambda ds: [d.get("name") if isinstance(d, dict) else d for d in ds]  # tolerate names-only returns

    def default_five():
        got = m.top_destinations(WayfareClient(url))
        expect(names(got) == names(every[:5]), f"got {names(got)}, expected {names(every[:5])}")

    def region_filter():
        europe = [d for d in every if d["region"] == "europe"][:3]
        got = m.top_destinations(WayfareClient(url), n=3, region="europe")
        expect(names(got) == names(europe), f"got {names(got)}, expected {names(europe)}")

    def n_bigger_than_all():
        got = m.top_destinations(WayfareClient(url), n=100)
        expect(len(got) == 16, f"got {len(got)} destinations, expected all 16")

    def full_objects():
        got = m.top_destinations(WayfareClient(url), n=1)
        expect(isinstance(got[0], dict) and got[0].get("id") == every[0]["id"],
               f"got {got!r}, expected a list of destination dicts")

    def bad_n():
        raises(lambda: m.top_destinations(WayfareClient(url), n=0), ValueError)

    return [
        ("top 5 by rating, across ALL pages", default_five, "Top by what? (and remember the list is paginated: 16 destinations, 5 per page)"),
        ("ties broken by name A-Z", default_five, "What happens with ties? (propose a deterministic order)"),
        ("region filter", region_filter, "Should it filter by region?"),
        ("n larger than the total returns everything", n_bigger_than_all, "What if n is bigger than the number of destinations?"),
        ("returns full destination dicts", full_objects, "Return names or full objects?"),
        ("n < 1 raises ValueError", bad_n, "What if n is 0 or negative?"),
    ]


def p2_tests(m, url):
    oracle = WayfareClient(url)
    flights = [f for f in oracle.search_flights("YYZ", "LIS", "2026-12-01") if f["seats_left"] >= 3]
    other = [f for f in oracle.search_flights("YYZ", "FCO", "2026-12-02") if f["seats_left"] >= 1]
    target, elsewhere = flights[0]["id"], other[0]["id"]
    kept = oracle.book(target, ["Ana", "Ben"])
    dropped = oracle.book(target, ["Cy"])
    oracle.cancel(dropped["id"])
    oracle.book(elsewhere, ["Dee"])

    def finds_confirmed():
        got = m.affected_bookings(WayfareClient(url), target)
        want = [{"booking_id": kept["id"], "passengers": ["Ana", "Ben"]}]
        expect(got == want, f"got {got!r}, expected {want!r}")

    def unknown_flight():
        got = m.affected_bookings(WayfareClient(url), "FL-YYZ-LIS-20991231-9")
        expect(got == [], f"got {got!r}, expected []")

    def read_only():
        before = oracle.request("GET", "/v1/bookings")["data"]
        m.affected_bookings(WayfareClient(url), target)
        after = oracle.request("GET", "/v1/bookings")["data"]
        expect(before == after, "bookings changed: the function should only read, not cancel or rebook")

    return [
        ("only bookings on that flight, with passenger names", finds_confirmed, "What should the output look like?"),
        ("cancelled bookings are excluded", finds_confirmed, "Include bookings that are already cancelled?"),
        ("unknown flight id returns []", unknown_flight, "What if the flight id doesn't exist?"),
        ("read-only: doesn't change any booking", read_only, "Should I just find them, or also cancel/rebook?"),
    ]


def p3_tests(m, url):
    oracle = WayfareClient(url)
    days = [f"2026-12-{d:02d}" for d in range(1, 8)]
    by_day = {d: oracle.search_flights("YYZ", "LIS", d) for d in days}

    def best(passengers=1, max_stops=None, window=days):
        pool = [f for d in window for f in by_day[d]
                if f["seats_left"] >= passengers and (max_stops is None or f["stops"] <= max_stops)]
        return min(pool, key=lambda f: (f["price_usd"], f["departure"]))

    def week():
        got = m.cheapest_in_window(WayfareClient(url), "YYZ", "lisbon", "2026-12-01")
        want = best()
        expect(got and got.get("id") == want["id"], f"got {got and got.get('id')!r} (${got and got.get('price_usd')}), "
                                                     f"expected {want['id']} (${want['price_usd']})")

    def with_filters():
        got = m.cheapest_in_window(WayfareClient(url), "YYZ", "lisbon", "2026-12-01", passengers=4, max_stops=0)
        want = best(passengers=4, max_stops=0)
        expect(got and got.get("id") == want["id"], f"got {got and got.get('id')!r}, expected {want['id']}")

    def window_length():
        got = m.cheapest_in_window(WayfareClient(url), "YYZ", "lisbon", "2026-12-03", days=2)
        want = best(window=days[2:4])
        expect(got and got.get("id") == want["id"], f"got {got and got.get('id')!r}, expected {want['id']}")

    def nothing_fits():
        raises(lambda: m.cheapest_in_window(WayfareClient(url), "YYZ", "lisbon", "2026-12-01",
                                            days=2, passengers=50), LookupError)

    return [
        ("cheapest across 7 days from start_date", week, "Which dates is 'next week'? From which origin?"),
        ("airport looked up by destination id (no hard-coded LIS)", week, "Is 'Lisbon' given as an id, a name or an airport code?"),
        ("passengers and max_stops respected", with_filters, "How many passengers? Any stop limit?"),
        ("days parameter controls the window", window_length, "Should the window length be configurable?"),
        ("no valid flight raises LookupError", nothing_fits, "What if nothing is available all week?"),
    ]


def p4_tests(m, url):
    now = [1000.0]

    def make():
        client = m.CachingClient(url, clock=lambda: now[0])
        return client, CallCounter(client)

    def destinations_cached():
        client, counter = make()
        client.list_destinations()
        mark = len(counter.calls)
        client.list_destinations()
        expect(counter.since(mark) == 0, f"second list_destinations() made {counter.since(mark)} HTTP calls, expected 0")

    def destinations_expire():
        client, counter = make()
        client.list_destinations()
        now[0] += 601
        mark = len(counter.calls)
        client.list_destinations()
        expect(counter.since(mark) > 0, "after 601 s destinations should be fetched again (TTL 600 s)")

    def flights_short_ttl():
        client, counter = make()
        client.search_flights("YYZ", "LIS", "2026-12-01")
        mark = len(counter.calls)
        client.search_flights("YYZ", "LIS", "2026-12-01")
        expect(counter.since(mark) == 0, "repeat flight search within 30 s should be cached")
        client.search_flights("YYZ", "LIS", "2026-12-02")
        expect(counter.since(mark) >= 1, "a different date must not hit the cache (params are part of the key)")
        now[0] += 31
        mark = len(counter.calls)
        client.search_flights("YYZ", "LIS", "2026-12-01")
        expect(counter.since(mark) >= 1, "after 31 s flight searches should be fetched again (TTL 30 s)")

    def bookings_not_cached():
        client, counter = make()
        client.request("GET", "/v1/bookings")
        mark = len(counter.calls)
        client.request("GET", "/v1/bookings")
        expect(counter.since(mark) == 1, "GET /v1/bookings must not be cached (it changes on every booking)")

    def errors_not_cached():
        client, counter = make()
        for _ in range(2):
            try:
                client.list_activities("atlantis")
            except WayfareError:
                pass
        hits = sum(1 for _, path in counter.calls if "atlantis" in path)
        expect(hits == 2, f"a 404 was requested {hits} time(s) for 2 calls: errors must not be cached")

    def booking_invalidates():
        client, counter = make()
        flight = next(f for f in client.search_flights("YYZ", "LIS", "2026-12-01") if f["seats_left"] >= 1)
        client.book(flight["id"], ["Ana"])
        mark = len(counter.calls)
        client.search_flights("YYZ", "LIS", "2026-12-01")
        expect(counter.since(mark) >= 1, "after a booking, cached flight searches must be refetched (seats changed)")

    def token_not_in_key():
        client, counter = make()
        client.list_destinations()
        client._token = None  # forces a new token on the next uncached call
        client._refresh_token()
        mark = len(counter.calls)
        client.list_destinations()
        expect(counter.since(mark) == 0, "a new token shouldn't empty the cache: don't put the token in the key")

    return [
        ("destinations cached", destinations_cached, "What's safe to cache?"),
        ("destinations expire after 600 s", destinations_expire, "How long can each kind of data be stale? (and how will you test TTLs without sleeping?)"),
        ("flight searches: 30 s TTL, params in the key", flights_short_ttl, "Can flight results be cached, given seats change?"),
        ("bookings never cached", bookings_not_cached, "Which endpoints must never be cached?"),
        ("errors never cached", errors_not_cached, "Should failed responses be cached?"),
        ("a booking clears cached flight searches", booking_invalidates, "What invalidates the cache?"),
        ("token isn't part of the cache key", token_not_in_key, "What's the cache key?"),
    ]


def p5_tests(m, url):
    oracle = WayfareClient(url)

    def seat(origin, dest, day):
        return next(f for f in oracle.search_flights(origin, dest, day) if f["seats_left"] >= 2)["id"]

    today_trip = oracle.book(seat("YYZ", "LIS", "2026-12-01"), ["Ana", "Ben"])
    later_trip = oracle.book(seat("FCO", "PRG", "2026-12-09"), [" ana "])
    oracle.book(seat("LIS", "FCO", "2026-11-20"), ["Ana"])                 # in the past
    cancelled = oracle.book(seat("LIS", "FCO", "2026-12-05"), ["Ana"])
    oracle.cancel(cancelled["id"])
    oracle.book(seat("YYZ", "KEF", "2026-12-03"), ["Ben"])                 # someone else

    want = [
        {"booking_id": today_trip["id"], "origin": "YYZ", "destination": "LIS", "date": "2026-12-01"},
        {"booking_id": later_trip["id"], "origin": "FCO", "destination": "PRG", "date": "2026-12-09"},
    ]

    def check(query):
        got = m.upcoming_trips(WayfareClient(url), query, today="2026-12-01")
        expect(got == want, f"upcoming_trips({query!r}) returned\n        {got!r}\n      expected\n        {want!r}")

    return [
        ("matches by passenger name, sorted soonest first", lambda: check("Ana"), "How do we identify the traveller? (the API has no user id)"),
        ("name match ignores case and spaces", lambda: check("  ANA "), "Exact name match, or case-insensitive?"),
        ("a trip today counts as upcoming; past trips don't", lambda: check("Ana"), "Is a trip today 'upcoming'?"),
        ("cancelled bookings are excluded", lambda: check("Ana"), "Show cancelled trips?"),
    ]


def p7_tests(m, url):
    oracle = WayfareClient(url)
    europe = oracle.list_destinations("europe")

    all_options = []  # (-rating, total, id) for every destination with a flight, 3 days, 2 passengers
    for d in europe:
        flights = [f for f in oracle.search_flights("YYZ", d["airport_code"], "2026-12-02") if f["seats_left"] >= 2]
        if flights:
            total = min(f["price_usd"] for f in flights) * 2 + d["avg_daily_cost_usd"] * 3 * 2
            all_options.append((-d["rating"], total, d["id"]))

    def plan(budget):
        fitting = [o for o in all_options if o[1] <= budget]
        return min(fitting) if fitting else None

    rich = plan(100_000)
    # the smallest budget that still fits something, but not the overall winner -> the budget changes the pick
    binding_budget = next((o[1] for o in sorted(all_options, key=lambda o: o[1]) if plan(o[1])[2] != rich[2]), None)

    def best_rated():
        got = m.suggest_trip(WayfareClient(url), 100_000, "YYZ", "2026-12-02", days=3, passengers=2, region="europe")
        expect(got["destination"]["id"] == rich[2] and got["total_usd"] == rich[1],
               f"got {got['destination']['id']} ${got['total_usd']}, expected {rich[2]} ${rich[1]}")

    def budget_binds():
        budget = binding_budget
        expect(budget is not None, "test data has no budget that changes the pick (report this, it's a checker bug)")
        expected = plan(budget)
        got = m.suggest_trip(WayfareClient(url), budget, "YYZ", "2026-12-02", days=3, passengers=2, region="europe")
        expect(got["destination"]["id"] == expected[2] and got["total_usd"] <= budget,
               f"with budget ${budget}: got {got['destination']['id']} ${got['total_usd']}, expected {expected[2]} ${expected[1]}")

    def nothing_fits():
        raises(lambda: m.suggest_trip(WayfareClient(url), 50, "YYZ", "2026-12-02", days=3, passengers=2, region="europe"),
               LookupError)

    def prefilter():
        client = WayfareClient(url)
        counter = CallCounter(client)
        try:
            m.suggest_trip(client, 50, "YYZ", "2026-12-02", days=3, passengers=2, region="europe")
        except LookupError:
            pass
        searches = sum(1 for _, path in counter.calls if "flights/search" in path)
        expect(searches == 0, f"made {searches} flight searches although no destination's daily cost fits $50")

    return [
        ("best-rated destination that fits", best_rated, "What are we optimising: cheapest, best-rated, most days?"),
        ("cost = flight x passengers + daily cost x days x passengers", best_rated, "What does the budget include?"),
        ("budget actually limits the choice", budget_binds, "Is the budget a hard limit?"),
        ("nothing fits raises LookupError", nothing_fits, "What if nothing fits the budget?"),
        ("skips flight searches for destinations that can't fit", prefilter, "How many API calls does this make? (rate limit is 4 searches/s)"),
    ]


# ---- prompts 9-11: scheduling, intervals and grids (pure Python, no server) ----------

def p9_tests(m, url):
    def seg(i, start, end, day="2026-12-01"):
        return {"id": i, "start": f"{day}T{start}", "end": f"{day}T{end}"}

    def pairs(got):
        return [tuple(p) for p in got]

    def basic():
        got = m.find_conflicts([seg("A", "08:00", "10:00"), seg("B", "09:00", "11:00"), seg("C", "12:00", "13:00")])
        expect(pairs(got) == [("A", "B")], f"got {got!r}, expected [('A', 'B')]")

    def touching():
        got = m.find_conflicts([seg("A", "08:00", "10:00"), seg("B", "10:00", "11:00")])
        expect(pairs(got) == [], f"got {got!r}, expected [] (B starts exactly when A ends)")

    long_day = [seg("A", "08:00", "18:00"), seg("B", "09:00", "10:00"), seg("C", "11:00", "12:00")]

    def all_pairs():
        got = m.find_conflicts(long_day)
        want = [("A", "B"), ("A", "C")]
        expect(pairs(got) == want, f"got {got!r}, expected {want!r} (A overlaps both, not just its neighbour)")

    def unsorted():
        got = m.find_conflicts([long_day[2], long_day[0], long_day[1]])
        want = [("A", "B"), ("A", "C")]
        expect(pairs(got) == want, f"got {got!r}, expected {want!r} for the same segments in a different order")

    def overnight():
        got = m.find_conflicts([{"id": "RED", "start": "2026-12-01T23:00", "end": "2026-12-02T06:00"},
                                seg("AM", "05:00", "07:00", day="2026-12-02")])
        expect(pairs(got) == [("RED", "AM")], f"got {got!r}, expected [('RED', 'AM')]")

    def gap():
        segs = [seg("A", "08:00", "10:00"), seg("B", "10:30", "11:00")]
        got0, got60 = m.find_conflicts(segs), m.find_conflicts(segs, min_gap_minutes=60)
        expect(pairs(got0) == [] and pairs(got60) == [("A", "B")],
               f"gap 0 gave {got0!r} (want []), gap 60 gave {got60!r} (want [('A', 'B')])")

    def invalid():
        raises(lambda: m.find_conflicts([seg("A", "10:00", "09:00")]), ValueError)

    def empty():
        got = m.find_conflicts([])
        expect(list(got) == [], f"got {got!r}, expected []")

    return [
        ("overlapping segments are reported as id pairs", basic, "What should the output look like?"),
        ("touching segments (end == start) don't conflict", touching, "Is back-to-back a conflict?"),
        ("every overlapping pair, not just neighbours", all_pairs, "Can one segment clash with several?"),
        ("input order doesn't matter", unsorted, "Is the input sorted?"),
        ("segments crossing midnight", overnight, "What format are the times in? Can a segment cross midnight?"),
        ("min_gap_minutes makes tight connections conflicts", gap, "Do connections need a minimum gap?"),
        ("end <= start raises ValueError", invalid, "What input is invalid?"),
        ("empty itinerary returns []", empty, "What if there are no segments?"),
    ]


def p10_tests(m, url):
    def pick(i, start, end):
        return {"id": i, "start": start, "end": end}

    def count_overlap():
        got = m.assign_shuttles([pick("p1", "09:00", "10:00"), pick("p2", "09:30", "12:00"), pick("p3", "10:00", "11:00"),
                                 pick("p4", "11:00", "12:30"), pick("p5", "11:30", "13:00")])
        expect(got["count"] == 3, f"got count {got['count']}, expected 3 (p2, p4 and p5 all run at 11:30)")

    def reuse_back_to_back():
        got = m.assign_shuttles([pick("A", "09:00", "10:00"), pick("B", "10:00", "11:00")])
        expect(got["count"] == 1, f"got count {got['count']}, expected 1 (the shuttle is back at 10:00)")

    def turnaround():
        got = m.assign_shuttles([pick("A", "09:00", "10:00"), pick("B", "10:00", "11:00")], turnaround_minutes=15)
        expect(got["count"] == 2, f"got count {got['count']}, expected 2 (A's shuttle isn't free until 10:15)")

    def lowest_free():
        got = m.assign_shuttles([pick("E", "12:00", "13:00"), pick("D", "11:00", "12:00"), pick("C", "10:00", "12:00"),
                                 pick("B", "09:00", "11:00"), pick("A", "09:00", "10:00")])
        want = {"A": 1, "B": 2, "C": 1, "D": 2, "E": 1}  # at 12:00 both are free: E takes shuttle 1
        expect(got.get("assignments") == want, f"got {got.get('assignments')!r}, expected {want!r}")

    def empty():
        got = m.assign_shuttles([])
        expect(got == {"count": 0, "assignments": {}}, f"got {got!r}, expected {{'count': 0, 'assignments': {{}}}}")

    def invalid():
        raises(lambda: m.assign_shuttles([pick("A", "10:00", "10:00")]), ValueError)

    return [
        ("count = most pickups running at once", count_overlap, "What exactly are we minimising?"),
        ("a shuttle can take a pickup that starts when its last one ends", reuse_back_to_back, "Is back-to-back allowed?"),
        ("turnaround_minutes between trips", turnaround, "Does a shuttle need time between pickups?"),
        ("deterministic: lowest-numbered free shuttle, pickups by (start, id)", lowest_free, "Which shuttle gets a pickup when several are free?"),
        ("output shape: {'count', 'assignments'}; empty -> count 0", empty, "Return just the count, or the schedule too?"),
        ("end <= start raises ValueError", invalid, "What input is invalid?"),
    ]


def p11_tests(m, url):
    def pos(got):
        return {k: tuple(v) for k, v in got.items()}

    def basic():
        got = m.simulate_robots(["...", "...", "..."], {"r1": {"start": (0, 0), "commands": "RRD"}})
        expect(pos(got) == {"r1": (1, 2)}, f"got {got!r}, expected {{'r1': (1, 2)}}")

    def walls_and_edges():
        got = m.simulate_robots(["..#", "..."], {"r1": {"start": (0, 0), "commands": "ULRRR"}})
        expect(pos(got) == {"r1": (0, 1)}, f"got {got!r}, expected {{'r1': (0, 1)}} (edge and wall moves are skipped)")

    def blocked_by_robot():
        got = m.simulate_robots(["....."], {"r1": {"start": (0, 0), "commands": "R"},
                                            "r2": {"start": (0, 1), "commands": "R"}})
        want = {"r1": (0, 0), "r2": (0, 2)}
        expect(pos(got) == want, f"got {got!r}, expected {want!r} (r1 moves first, while r2 is still in the way)")

    def id_order():
        got = m.simulate_robots(["....."], {"b": {"start": (0, 0), "commands": "R"},
                                            "a": {"start": (0, 1), "commands": "R"}})
        want = {"a": (0, 2), "b": (0, 1)}
        expect(pos(got) == want, f"got {got!r}, expected {want!r} ('a' moves before 'b', so 'b' can follow)")

    def uneven_commands():
        got = m.simulate_robots([".....", ".....", "....."], {"r1": {"start": (1, 0), "commands": "RRRR"},
                                                              "r2": {"start": (0, 2), "commands": "D"}})
        want = {"r1": (1, 1), "r2": (1, 2)}
        expect(pos(got) == want, f"got {got!r}, expected {want!r} (r2 stops after 1 command but still blocks)")

    def invalid():
        raises(lambda: m.simulate_robots(["..."], {"r1": {"start": (0, 0), "commands": "RX"}}), ValueError)
        raises(lambda: m.simulate_robots([".#."], {"r1": {"start": (0, 1), "commands": "R"}}), ValueError)
        raises(lambda: m.simulate_robots(["..."], {"r1": {"start": (0, 0), "commands": ""},
                                                   "r2": {"start": (0, 0), "commands": ""}}), ValueError)

    return [
        ("moves follow U/D/L/R, row 0 at the top", basic, "What do the commands and coordinates mean?"),
        ("walls and edges: the move is skipped, no error", walls_and_edges, "What happens at a wall or the edge?"),
        ("can't move into a cell another robot occupies", blocked_by_robot, "What if two robots want the same cell?"),
        ("robots move one at a time, in sorted id order", id_order, "Do robots move all at once or in turn? In what order?"),
        ("robots with fewer commands stop but still block", uneven_commands, "What if command strings have different lengths?"),
        ("bad command, start on a wall, shared start -> ValueError", invalid, "What input is invalid?"),
    ]


TESTS = {1: p1_tests, 2: p2_tests, 3: p3_tests, 4: p4_tests, 5: p5_tests, 7: p7_tests,
         9: p9_tests, 10: p10_tests, 11: p11_tests}
NAMES = {1: "top_destinations", 2: "affected_bookings", 3: "cheapest_in_window", 4: "CachingClient",
         5: "upcoming_trips", 7: "suggest_trip", 9: "find_conflicts", 10: "assign_shuttles",
         11: "simulate_robots"}
PURE = {9, 10, 11}  # no API: these don't need a server


# ---- runner -----------------------------------------------------------------------

def free_port():
    with socket.socket() as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


def start_server():
    port = free_port()
    proc = subprocess.Popen([sys.executable, str(SERVER), "--port", str(port)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://localhost:{port}"
    for _ in range(50):
        try:
            requests.post(f"{url}/v1/auth/token", json={}, timeout=1)
            return proc, url
        except requests.ConnectionError:
            time.sleep(0.1)
    proc.kill()
    sys.exit("Couldn't start the test server.")


def load(n, use_solution):
    path = HERE / ("solutions" if use_solution else "work") / f"p{n}.py"
    if not path.exists():
        sys.exit(f"{path.relative_to(HERE)} doesn't exist yet. Run:  ../../.venv/bin/python start.py {n}")
    spec = importlib.util.spec_from_file_location(f"p{n}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def show_stack(error):
    frames = [f for f in traceback.extract_tb(error.__traceback__) if Path(f.filename).name != "check.py"]
    if not frames:
        print("        (your function returned, but the test couldn't use the value: check its type and shape "
              "against the model spec)")
    for line in traceback.format_list(frames):
        print("        " + line.rstrip().replace("\n", "\n        "))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1 or not args[0].isdigit():
        sys.exit("usage: check.py <prompt number> [--solution]")
    n = int(args[0])
    if n in SPEC_ONLY:
        sys.exit(f"Prompt {n} ({SPEC_ONLY[n]}) is spec-only: grade it with the rubric in README.md.")
    if n not in TESTS:
        sys.exit("Prompts are numbered 1-11.")

    module = load(n, "--solution" in sys.argv)
    if not hasattr(module, NAMES[n]):
        sys.exit(f"work/p{n}.py has no `{NAMES[n]}` yet. The tests call the name from the model spec in\n"
                 f"interviewer_answers.md (section {n}): rename your function to `{NAMES[n]}` once your spec is confirmed.")
    proc, url = (None, None) if n in PURE else start_server()
    try:
        tests = TESTS[n](module, url)
        passed = 0
        missed_questions = []
        for title, fn, question in tests:
            try:
                fn()
            except NotImplementedError:
                print(f"[ TODO ] {title}")
                continue
            except Fail as e:
                print(f"[ FAIL ] {title}\n      {e}")
                missed_questions.append(question)
                continue
            except AttributeError as e:
                print(f"[ERROR ] {title}\n      {e}  (use the signature from the model spec in interviewer_answers.md)")
                continue
            except Exception as e:
                print(f"[ERROR ] {title}\n      {type(e).__name__}: {e}")
                show_stack(e)
                missed_questions.append(question)
                continue
            passed += 1
            print(f"[ PASS ] {title}")
        print(f"\n{passed}/{len(tests)} passing.")
        if missed_questions:
            print("\nQuestions that would have revealed what failed. Were they in your spec?")
            for q in dict.fromkeys(missed_questions):
                print(f"  - {q}")
    finally:
        if proc:
            proc.terminate()


if __name__ == "__main__":
    main()
