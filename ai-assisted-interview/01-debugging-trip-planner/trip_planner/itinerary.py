from collections import defaultdict
from typing import Dict, List, Tuple

from .models import Activity

from .models import parse_time

"""
acts = [act("a1", 1, "9:00", "10:00", "lisbon-1"), act("a2", 1, "9:00", "10:00", "porto-1"), act("a3", 2, "9:00", "10:00", "lisbon-1")]
trip_id = lisbon-1


"""

def activities_for_trip(activities: List[Activity], trip_id: str) -> List[Activity]:
    """All activities belonging to `trip_id`, in their original order."""
    return [a for a in activities if a.trip_id == trip_id]


def build_itinerary(activities: List[Activity]) -> Dict[int, List[Activity]]:
    """Group activities by day (ascending). Each day's activities are in chronological order."""
    days: Dict[int, List[Activity]] = defaultdict(list)
    # storing each activity by their days
    for activity in activities:
        days[activity.day].append(activity)
    # sorting the actvities within each of the days
    return {day: sorted(acts, key=lambda a: parse_time(a.start)) for day, acts in sorted(days.items())}
"""
        acts = [act("dinner", 1, "19:30", "21:00"), act("museum", 1, "10:00", "12:00"),
                act("breakfast", 1, "8:30", "9:15"), act("tram", 2, "11:00", "12:00"), act("surf", 2, "7:00", "9:00")]
                
                {
                1: [dinner, museum, breakfast],
                2: [tram, surf]
                }
                
                "dinner", "19:30"
                "museum", "10:00"
                "breakfast", "8:30"
"""

def find_conflicts(day_activities: List[Activity]) -> List[Tuple[str, str]]:
    """Pairs of activity ids that overlap in time. Back-to-back activities (one ends exactly
    when the next starts) are NOT a conflict. Pairs are ordered (earlier, later).
    [start, end)
    """
    ordered = sorted(day_activities, key=lambda a: a.start_minutes)
    conflicts = []
    for i in range(len(ordered)):
        for j in range(i + 1, len(ordered)):
            first, second = ordered[i], ordered[j]
            if second.start_minutes < first.end_minutes:
                conflicts.append((first.id, second.id))
    return conflicts


def free_time_minutes(day_activities: List[Activity], day_start: str = "8:00", day_end: str = "22:00") -> int:
    """Minutes in [day_start, day_end) not covered by any activity."""
    from .models import parse_time

    start, end = parse_time(day_start), parse_time(day_end)
    busy = 0
    cursor = start
    for a in sorted(day_activities, key=lambda a: a.start_minutes):
        s, e = max(a.start_minutes, cursor), min(a.end_minutes, end)
        if e > s:
            busy += e - s
            cursor = e
    return (end - start) - busy
