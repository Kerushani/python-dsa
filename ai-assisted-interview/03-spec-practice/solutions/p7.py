"""Prompt 7: "Given a budget, suggest a trip." (reference)"""


def suggest_trip(client, budget_usd, origin, date, days, passengers=1, region=None):
    """Best-rated destination whose cost fits the budget:
        cost = cheapest valid outbound flight * passengers + avg_daily_cost_usd * days * passengers.
    Pre-filters destinations whose daily costs alone exceed the budget (saves flight searches).
    Ties: lower cost. Returns {"destination", "flight", "total_usd"}, or raises LookupError if nothing fits."""
    options = []
    for dest in client.list_destinations(region):
        stay = dest["avg_daily_cost_usd"] * days * passengers
        if stay > budget_usd or dest["airport_code"] == origin:
            continue  # can't fit even before flights, so skip the search
        flights = [f for f in client.search_flights(origin, dest["airport_code"], date)
                   if f["seats_left"] >= passengers]
        if not flights:
            continue
        flight = min(flights, key=lambda f: f["price_usd"])
        total = flight["price_usd"] * passengers + stay
        if total <= budget_usd:
            options.append({"destination": dest, "flight": flight, "total_usd": total})
    if not options:
        raise LookupError(f"Nothing fits ${budget_usd} for {passengers} passengers, {days} days from {origin} on {date}")
    return min(options, key=lambda o: (-o["destination"]["rating"], o["total_usd"]))
