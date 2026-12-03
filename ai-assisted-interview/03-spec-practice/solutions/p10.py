"""Reference solution for prompt 10: shuttle scheduling."""
import heapq


def _minutes(hhmm):
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)


def assign_shuttles(pickups, turnaround_minutes=0):
    """Fewest shuttles that cover every pickup, and which shuttle does which pickup.

    pickups: list of {"id": str, "start": "HH:MM", "end": "HH:MM"} on one day, any order.
    A shuttle that finishes at T can start another pickup at T + turnaround_minutes.
    Pickups are handled in order of (start, id); each takes the LOWEST-numbered free shuttle.
    Returns {"count": int, "assignments": {pickup_id: shuttle_number}}, shuttles numbered from 1.
    Raises ValueError if a pickup ends at or before it starts. Crossing midnight is out of scope.
    """
    parsed = []
    for p in pickups:
        start, end = _minutes(p["start"]), _minutes(p["end"])
        if end <= start:
            raise ValueError(f"pickup {p['id']} ends at or before it starts")
        parsed.append((start, end, p["id"]))
    parsed.sort(key=lambda p: (p[0], p[2]))

    free = []    # min-heap of shuttle numbers that are idle
    busy = []    # min-heap of (free_at, shuttle number)
    count = 0
    assignments = {}
    for start, end, pickup_id in parsed:
        while busy and busy[0][0] <= start:          # release every shuttle that's back in time
            heapq.heappush(free, heapq.heappop(busy)[1])
        if free:
            shuttle = heapq.heappop(free)
        else:
            count += 1
            shuttle = count
        assignments[pickup_id] = shuttle
        heapq.heappush(busy, (end + turnaround_minutes, shuttle))
    return {"count": count, "assignments": assignments}
