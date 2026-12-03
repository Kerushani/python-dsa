import unittest

from trip_planner.itinerary import activities_for_trip, build_itinerary, find_conflicts, free_time_minutes
from trip_planner.models import Activity


def act(id, day, start, end, trip_id="lisbon-1"):
    return Activity(id=id, trip_id=trip_id, name=id, day=day, start=start, end=end, cost=0)


class TestItinerary(unittest.TestCase):
    # test failed
    def test_activities_for_trip_filters_by_trip(self):
        acts = [act("a1", 1, "9:00", "10:00", "lisbon-1"), act("a2", 1, "9:00", "10:00", "porto-1"),
                act("a3", 2, "9:00", "10:00", "lisbon-1")]
        self.assertEqual([a.id for a in activities_for_trip(acts, "lisbon-1")], ["a1", "a3"])

    # test failed
    def test_itinerary_is_chronological(self):
        acts = [act("dinner", 1, "19:30", "21:00"), act("museum", 1, "10:00", "12:00"),
                act("breakfast", 1, "8:30", "9:15"), act("tram", 2, "11:00", "12:00"), act("surf", 2, "7:00", "9:00")]
        itinerary = build_itinerary(acts)
        # returns {1: [act, act,], 2: [...]}
        self.assertEqual(list(itinerary), [1, 2])
        self.assertEqual([a.id for a in itinerary[1]], ["breakfast", "museum", "dinner"])
        # Lists differ: ['museum', 'dinner', 'breakfast'] != ['breakfast', 'museum', 'dinner']
        self.assertEqual([a.id for a in itinerary[2]], ["surf", "tram"])

    # failing test
    def test_conflicts_ignore_back_to_back(self):
        acts = [act("walk", 1, "9:00", "10:00"), act("lunch", 1, "12:00", "13:00"),
                act("cafe", 1, "10:00", "11:00"), act("fado", 1, "12:30", "14:00")]
        self.assertEqual(find_conflicts(acts), [("lunch", "fado")])
        # [('walk', 'cafe'), ('lunch', 'fado')] != [('lunch', 'fado')]

    def test_free_time(self):
        acts = [act("a", 1, "9:00", "10:00"), act("b", 1, "9:30", "11:00")]
        self.assertEqual(free_time_minutes(acts), 14 * 60 - 120)


if __name__ == "__main__":
    unittest.main()
