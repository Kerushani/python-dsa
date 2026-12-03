from dataclasses import dataclass
from typing import List, Optional


def parse_time(hhmm: str) -> int:
    """'9:30' -> 570 (minutes since midnight)."""
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)


@dataclass
class Traveler:
    id: str
    name: str


@dataclass
class Activity:
    id: str
    trip_id: str
    name: str
    day: int
    start: str  # "H:MM" or "HH:MM", local time
    end: str
    cost: float  # per person, in `currency`
    currency: str = "USD"
    capacity: int = 10

    @property
    def start_minutes(self) -> int:
        return parse_time(self.start)

    @property
    def end_minutes(self) -> int:
        return parse_time(self.end)


class Trip:
    def __init__(self, id: str, name: str, travelers: Optional[List[Traveler]] = None, activities: Optional[List[Activity]] = None):
        self.id = id
        self.name = name
        self.travelers = travelers if travelers is not None else []
        self.activities = activities if activities is not None else []

    def add_traveler(self, traveler: Traveler) -> None:
        self.travelers.append(traveler)

    def add_activity(self, activity: Activity) -> None:
        activity.trip_id = self.id
        self.activities.append(activity)

    def __repr__(self) -> str:
        return f"Trip({self.id!r}, travelers={len(self.travelers)}, activities={len(self.activities)})"
