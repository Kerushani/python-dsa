"""Prompt 1: "Write a function that gives me the top destinations." (reference)"""


def top_destinations(client, n=5, region=None):
    """Top n destinations by rating (desc), ties by name (A-Z), across all pages.
    region: optional filter (europe | asia | americas).
    Returns up to n destination dicts. Raises ValueError if n < 1."""
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    ranked = sorted(client.list_destinations(region), key=lambda d: (-d["rating"], d["name"]))
    return ranked[:n]
