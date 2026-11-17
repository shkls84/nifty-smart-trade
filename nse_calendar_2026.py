"""NSE 2026 published F&O holiday dates, circular NSE/FAOP/71777 dated 2025-12-12.
Only listed holidays are VERIFIED_HOLIDAY. Other dates are NOT verified trading sessions.
Source: https://nsearchives.nseindia.com/content/circulars/FAOP71777.pdf
"""
from datetime import date

NSE_FO_HOLIDAYS_2026 = {
    date(2026,1,26): 'Republic Day',
    date(2026,3,3): 'Holi',
    date(2026,3,26): 'Shri Ram Navami',
    date(2026,3,31): 'Shri Mahavir Jayanti',
    date(2026,4,3): 'Good Friday',
    date(2026,4,14): 'Dr. Baba Saheb Ambedkar Jayanti',
    date(2026,5,1): 'Maharashtra Day',
    date(2026,5,28): 'Bakri Id',
    date(2026,6,26): 'Muharram',
    date(2026,9,14): 'Ganesh Chaturthi',
    date(2026,10,2): 'Mahatma Gandhi Jayanti',
    date(2026,10,20): 'Dussehra',
    date(2026,11,10): 'Diwali-Balipratipada',
    date(2026,11,24): 'Prakash Gurpurb Sri Guru Nanak Dev',
    date(2026,12,25): 'Christmas',
}
SOURCE='https://nsearchives.nseindia.com/content/circulars/FAOP71777.pdf'
def session_status(day: date):
    if day in NSE_FO_HOLIDAYS_2026:
        return {'status':'VERIFIED_HOLIDAY','reason':NSE_FO_HOLIDAYS_2026[day], 'source':SOURCE}
    if day.weekday() >= 5:
        return {'status':'WEEKEND_SPECIAL_SESSION_UNVERIFIED','source':SOURCE}
    return {'status':'NOT_LISTED_AS_HOLIDAY_SESSION_UNVERIFIED','source':SOURCE}
