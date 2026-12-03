"""Reference solution for prompt 9: itinerary conflicts (intervals)."""
from datetime import datetime, timedelta


def find_conflicts(segments, min_gap_minutes=0):
    """All pairs of itinerary segments that overlap, or that are closer than min_gap_minutes.

    segments: list of {"id": str, "start": "YYYY-MM-DDTHH:MM", "end": "YYYY-MM-DDTHH:MM"}, any order.
    A conflict is next.start < prev.end + min_gap. Touching (end == start) is fine when the gap is 0.
    Returns [(id_a, id_b), ...] with a starting first (ties by id), sorted by a's then b's start.
    Raises ValueError if a segment ends at or before it starts. Empty input -> [].
    Times are assumed to be in one timezone (already normalised); overnight is fine (full datetimes).
    """
    gap = timedelta(minutes=min_gap_minutes)
    parsed = []
    for s in segments:
        start, end = datetime.fromisoformat(s["start"]), datetime.fromisoformat(s["end"])
        if end <= start:
            raise ValueError(f"segment {s['id']} ends at or before it starts")
        parsed.append((start, end, s["id"]))
    parsed.sort(key=lambda p: (p[0], p[2]))

    conflicts = []
    for i, (_, end_i, id_i) in enumerate(parsed):
        for start_j, _, id_j in parsed[i + 1:]:
            if start_j >= end_i + gap:      # sorted by start: nothing later can conflict with i
                break
            conflicts.append((id_i, id_j))  # not just neighbours: a long segment can clash with many
    return conflicts
