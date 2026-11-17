from datetime import date
from nse_calendar_2026 import session_status

def test_nov10_holiday():
    assert session_status(date(2026,11,10))['status']=='VERIFIED_HOLIDAY'

def test_nov11_not_proven_open():
    assert session_status(date(2026,11,11))['status']=='NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED'

def test_muhurat_not_auto_weekend_closed():
    assert session_status(date(2026,11,8))['status']=='WEEKEND_SPECIAL_SESSION_UNVERIFIED'
