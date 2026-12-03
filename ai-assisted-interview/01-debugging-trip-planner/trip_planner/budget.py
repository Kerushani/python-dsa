from typing import Dict, List

from .models import Trip

RATES_TO_USD = {"USD": 1.0, "EUR": 1.10, "CAD": 0.73, "JPY": 0.0067}


def to_usd(amount: float, currency: str) -> float:
    return amount * RATES_TO_USD[currency]


def trip_cost_usd(trip: Trip) -> float:
    """Total cost of all activities for every traveler on the trip, in USD."""
    per_person = sum(to_usd(a.cost, a.currency) for a in trip.activities)
    return round(per_person * len(trip.travelers), 2)


def split_cost(total_usd: float, traveler_ids: List[str]) -> Dict[str, float]:
    """Split `total_usd` evenly. Work in whole cents; any leftover cents go one each to the
    first travelers in the list, so the shares always add up to exactly `total_usd`."""

    """
    100.00
    """
    if not traveler_ids:
        raise ValueError("need at least one traveler")
    total_cents = total_usd*100
    base, extra = divmod(total_cents, len(traveler_ids))
    result = {}
    for index, id in enumerate(traveler_ids):
        if index < extra:
            result[id] = (base + 1)/100
        else:
            result[id] = base/100
    return result
