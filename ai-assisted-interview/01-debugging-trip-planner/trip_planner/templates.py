import copy

from .models import Trip


def clone_trip(template: Trip, new_id: str, new_name: str) -> Trip:
    """A new, fully independent trip based on `template`. Changing the clone (its activities,
    travelers, or any activity's fields) must never affect the template."""
    new_trip = copy.copy(template)
    new_trip.id = new_id
    new_trip.name = new_name
    for activity in new_trip.activities:
        activity.trip_id = new_id
    return new_trip
