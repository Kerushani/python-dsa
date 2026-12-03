from typing import Dict, List, Tuple

from .models import Activity

BOOKED = "BOOKED"
WAITLISTED = "WAITLISTED"


class BookingError(Exception):
    pass


class BookingManager:
    """Seat bookings for activities. A booking reserves `party_size` seats.
    When an activity is full, the request goes on a FIFO waitlist instead."""

    def __init__(self, activities: List[Activity]):
        self.activities: Dict[str, Activity] = {a.id: a for a in activities}
        self.bookings: Dict[str, List[Tuple[str, int]]] = {}  # activity_id -> [(traveler_id, party_size)]
        self.waitlists: Dict[str, List[Tuple[str, int]]] = {}

    def seats_taken(self, activity_id: str) -> int:
        return sum(size for _, size in self.bookings.get(activity_id, []))

    def seats_left(self, activity_id: str) -> int:
        return self.activities[activity_id].capacity - self.seats_taken(activity_id)

    def book(self, activity_id: str, traveler_id: str, party_size: int = 1) -> str:
        if party_size <= 0:
            raise BookingError("party_size must be at least 1")
        if activity_id not in self.activities:
            raise BookingError(f"unknown activity {activity_id}")

        activity = self.activities[activity_id]
        if self.seats_taken(activity_id) + party_size  > activity.capacity:
            self.waitlists.setdefault(activity_id, []).append((traveler_id, party_size))
            return WAITLISTED

        self.bookings.setdefault(activity_id, []).append((traveler_id, party_size))
        return BOOKED

    def cancel(self, activity_id: str, traveler_id: str) -> List[str]:
        """Cancel the traveler's booking, then promote waitlisted travelers in the order they
        joined for as long as the next person in line fits. Returns promoted traveler ids."""
        current = self.bookings.get(activity_id, [])
        remaining = [b for b in current if b[0] != traveler_id]
        if len(remaining) == len(current):
            raise BookingError(f"{traveler_id} has no booking for {activity_id}")
        self.bookings[activity_id] = remaining

        promoted = []
        waitlist = self.waitlists.get(activity_id, [])
        while waitlist and waitlist[-1][1] <= self.seats_left(activity_id):
            traveler, size = waitlist.pop(0)
            self.bookings[activity_id].append((traveler, size))
            promoted.append(traveler)
        return promoted
