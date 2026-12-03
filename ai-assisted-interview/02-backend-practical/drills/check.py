"""Checks drills/exercises.py.

    ../../.venv/bin/python drills/check.py            # all drills
    ../../.venv/bin/python drills/check.py B3 C5      # some drills
    ../../.venv/bin/python drills/check.py --solution # the answers
    ../../.venv/bin/python drills/check.py A1 --pdb   # on an error, open the debugger where it crashed

When a drill raises, the call stack is printed (your code only; the checker's own frames are hidden).
"""
import importlib
import os
import pdb
import sys
import traceback
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")  # urllib3's LibreSSL warning on macOS system Python
sys.path.insert(0, str(Path(__file__).parent))
import requests  # noqa: E402

DESTS = [
    {"id": "lisbon", "name": "Lisbon", "country": "Portugal", "region": "europe", "airport_code": "LIS", "rating": 4.7},
    {"id": "tokyo", "name": "Tokyo", "country": "Japan", "region": "asia", "airport_code": "HND", "rating": 4.8},
    {"id": "porto", "name": "Porto", "country": "Portugal", "region": "europe", "airport_code": "OPO", "rating": 4.6},
    {"id": "lima", "name": "Lima", "country": "Peru", "region": "americas", "airport_code": "LIM", "rating": 4.2},
    {"id": "kyoto", "name": "Kyoto", "country": "Japan", "region": "asia", "airport_code": "KIX", "rating": 4.7},
]
FLIGHTS = [
    {"id": "F1", "price_usd": 300, "stops": 2, "seats_left": 9},
    {"id": "F2", "price_usd": 450, "stops": 0, "seats_left": 1},
    {"id": "F3", "price_usd": 500, "stops": 1, "seats_left": 4},
    {"id": "F4", "price_usd": 520, "stops": 0, "seats_left": 6},
]


def cases(m):
    """(name, needs_server, thunk, expected). thunk() is compared to expected with ==."""
    token = {}

    def tok():
        if "t" not in token:
            token["t"] = m.C1_get_token()
        return token["t"]

    return [
        ("A1", False, lambda: m.A1_parse_page(m.RAW_PAGE), (DESTS, "5")),
        ("A2", False, lambda: m.A2_first_name(m.RAW_PAGE), "Lisbon"),
        ("A3", False, lambda: [m.A3_error_parts(b) for b in (
            {"error": {"code": "x", "message": "y"}}, {"error": {"code": "x"}}, {},
            __import__("json").loads(m.RAW_ERROR))],
         [("x", "y"), ("x", ""), ("unknown", ""), ("rate_limited", "Max 4 flight searches per second")]),
        ("A4", False, lambda: [m.A4_is_last_page(p) for p in (
            {"next_cursor": "a"}, {"next_cursor": None}, {"next_cursor": ""}, {})], [False, True, True, True]),

        ("B1", False, lambda: m.B1_label(DESTS[0]), "Lisbon (LIS) - 4.7"),
        ("B2", False, lambda: m.B2_ids(DESTS), ["lisbon", "tokyo", "porto", "lima", "kyoto"]),
        ("B3", False, lambda: m.B3_airport_lookup(DESTS),
         {"lisbon": "LIS", "tokyo": "HND", "porto": "OPO", "lima": "LIM", "kyoto": "KIX"}),
        ("B4", False, lambda: m.B4_regions(DESTS), {"europe", "asia", "americas"}),
        ("B5", False, lambda: m.B5_names_by_country(DESTS),
         {"Portugal": ["Lisbon", "Porto"], "Japan": ["Kyoto", "Tokyo"], "Peru": ["Lima"]}),
        ("B6", False, lambda: [m.B6_top_rated(DESTS, 3), m.B6_top_rated(DESTS, 10)[-1]],
         [["Tokyo", "Kyoto", "Lisbon"], "Lima"]),
        ("B7", False, lambda: [m.B7_unique_in_order(["b", "a", "b", "c", "a"]), m.B7_unique_in_order([])],
         [["b", "a", "c"], []]),
        ("B8", False, lambda: m.B8_missing_ids(["lisbon", "paris", "tokyo", "oslo", "paris"], ["lisbon", "tokyo"]),
         ["oslo", "paris"]),
        ("B9", False, lambda: [(m.B9_cheapest(FLIGHTS, 1, 2) or {}).get("id"),
                               (m.B9_cheapest(FLIGHTS, 1, 1) or {}).get("id"),
                               m.B9_cheapest(FLIGHTS, 0, 7)], ["F3", "F2", None]),
        ("B10", False, lambda: [m.B10_join_url("http://h:8080/", "/v1/x"), m.B10_join_url("http://h:8080", "v1/x"),
                                m.B10_join_url("http://h:8080", "/v1/x")], ["http://h:8080/v1/x"] * 3),

        ("C1", True, lambda: (lambda t: (type(t).__name__, t[:3]))(tok()), ("str", "wf_")),
        ("C2", True, lambda: m.C2_without_token(), (401, "unauthorized")),
        ("C3", True, lambda: m.C3_bad_token(), (401, "invalid_token")),
        ("C4", True, lambda: m.C4_first_page(tok()), (5, "5")),
        ("C5", True, lambda: [sorted(m.C5_all_ids(tok(), "europe")), len(m.C5_all_ids(tok(), "asia"))],
         [["barcelona", "lisbon", "paris", "porto", "prague", "reykjavik", "rome"], 5]),
        ("C6", True, lambda: m.C6_flight_search_url(tok()),
         f"{m.BASE_URL}/v1/flights/search?origin=YYZ&destination=LIS&date=2026-12-01"),
    ]


def print_stack(error):
    """Print the traceback without the checker's own frames, so the first line shown is your call."""
    frames = [f for f in traceback.extract_tb(error.__traceback__) if Path(f.filename).name != "check.py"]
    if not frames:
        print("      Your function returned without crashing, but the checker couldn't use what it returned.\n"
              "      Check the return value's type against the docstring (e.g. a dict where a string was expected).\n")
        return
    print("      Traceback (most recent call last):")
    for line in traceback.format_list(frames):
        print("      " + line.rstrip().replace("\n", "\n      "))
    print(f"      {type(error).__name__}: {error}\n")


def main():
    wanted = {a.upper() for a in sys.argv[1:] if not a.startswith("--")}
    module = importlib.import_module("solution" if "--solution" in sys.argv else "exercises")
    module.BASE_URL = os.environ.get("WAYFARE_URL", module.BASE_URL)
    try:
        requests.get(f"{module.BASE_URL}/v1/destinations", timeout=2)
        server_up = True
    except requests.ConnectionError:
        server_up = False

    passed = total = 0
    for name, needs_server, thunk, expected in cases(module):
        if wanted and name not in wanted:
            continue
        total += 1
        if needs_server and not server_up:
            print(f"[ SKIP ] {name}  (server not running: ../../.venv/bin/python server.py)")
            continue
        try:
            got = thunk()
        except NotImplementedError:
            print(f"[ TODO ] {name}")
            continue
        except Exception as e:
            print(f"[ERROR ] {name}  {type(e).__name__}: {e}")
            print_stack(e)
            if "--pdb" in sys.argv:
                pdb.post_mortem(e.__traceback__)
            continue
        if got == expected:
            passed += 1
            print(f"[ PASS ] {name}")
        else:
            print(f"[ FAIL ] {name}\n      got:      {got!r}\n      expected: {expected!r}")
    print(f"\n{passed}/{total} passing. Part D (trace questions) is in drills/README.md.")


if __name__ == "__main__":
    main()
