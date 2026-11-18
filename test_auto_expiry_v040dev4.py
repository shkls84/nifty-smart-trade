from datetime import date, timedelta
import pytest
from fastapi import HTTPException
from main import _valid_expiries, _reject_expired_expiry

def test_auto_expiry_selects_earliest_broker_listed_future():
    today=date.today()
    future=today+timedelta(days=8)
    later=today+timedelta(days=15)
    assert _valid_expiries([{'expiry':str(later)},{'expiry':str(future)},{'expiry':str(today-timedelta(days=1))},{'expiry':'bad'}], today)==[future,later]

def test_bad_contract_response_fails_closed():
    with pytest.raises(HTTPException) as e:
        _valid_expiries({'data':'wrong'},date.today())
    assert e.value.status_code==502

def test_expired_date_rejected():
    with pytest.raises(HTTPException) as e:
        _reject_expired_expiry(date(2020,1,1))
    assert e.value.status_code==400
