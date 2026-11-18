from datetime import date
from main import recent_completed_sessions

def test_last_four_completed_sessions_november_18():
    assert recent_completed_sessions(date(2026,11,18)) == (
        date(2026,11,12), date(2026,11,13), date(2026,11,16), date(2026,11,17))

def test_holiday_excluded():
    sessions = recent_completed_sessions(date(2026,11,25))
    assert date(2026,11,24) not in sessions
    assert len(sessions) == 4

def test_no_current_day_included():
    assert date(2026,11,18) not in recent_completed_sessions(date(2026,11,18))
