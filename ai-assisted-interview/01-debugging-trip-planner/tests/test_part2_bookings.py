import unittest

from trip_planner.bookings import BOOKED, WAITLISTED, BookingError, BookingManager
from trip_planner.models import Activity


def make_manager(capacity):
    tour = Activity(id="tour", trip_id="t", name="Boat tour", day=1, start="10:00", end="12:00",
                    cost=40, capacity=capacity)
    return BookingManager([tour])


class TestBookings(unittest.TestCase):
    # failed
    def test_party_size_must_be_positive(self):
        manager = make_manager(4)
        with self.assertRaises(BookingError):
            manager.book("tour", "ana", party_size=0)
        # BookingError not raised

    # failed
    def test_never_overbooks(self):
        manager = make_manager(4)
        self.assertEqual(manager.book("tour", "ana", 2), BOOKED)
        self.assertEqual(manager.book("tour", "ben", 2), BOOKED)
        self.assertEqual(manager.book("tour", "cal", 1), WAITLISTED)
        # BOOKED' != 'WAITLISTED'
        self.assertEqual(manager.seats_taken("tour"), 4)

    # failed
    def test_party_that_does_not_fit_is_waitlisted(self):
        manager = make_manager(4)
        manager.book("tour", "ana", 3)
        self.assertEqual(manager.book("tour", "ben", 2), WAITLISTED)
        # 'BOOKED' != 'WAITLISTED'
        self.assertLessEqual(manager.seats_taken("tour"), 4)

    # failed
    def test_cancel_promotes_waitlist_in_fifo_order(self):
        manager = make_manager(2)
        manager.book("tour", "ana", 2)
        manager.book("tour", "ben", 1)  # first in line
        manager.book("tour", "cal", 1)
        manager.book("tour", "dee", 1)
        self.assertEqual(manager.cancel("tour", "ana"), ["ben", "cal"])
        # []'dee', 'cal'] != ['ben', 'cal']
        self.assertEqual(manager.waitlists["tour"], [("dee", 1)])

    def test_cancel_unknown_booking_raises(self):
        manager = make_manager(2)
        with self.assertRaises(BookingError):
            manager.cancel("tour", "nobody")


if __name__ == "__main__":
    unittest.main()
