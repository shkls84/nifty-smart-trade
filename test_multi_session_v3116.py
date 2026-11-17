import unittest
from datetime import date
from nse_calendar_2026 import session_status

class TestSessionSelection(unittest.TestCase):
    def test_dates_not_marked_holiday(self):
        for d in (11,12,13,16):
            self.assertEqual(session_status(date(2026,11,d))['status'], 'NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED')
    def test_holiday_excluded(self):
        self.assertEqual(session_status(date(2026,11,10))['status'], 'VERIFIED_HOLIDAY')

if __name__ == '__main__': unittest.main()
