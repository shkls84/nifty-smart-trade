from datetime import datetime, timezone
import pytest
from readiness_r1 import regular_session_open, candle_freshness
from test_trend_decision_r1 import fixture
from trend_decision_r1 import build

@pytest.mark.parametrize('stamp,expected', [('2026-11-24T09:20:00+05:30',False),('2026-11-25T09:14:59+05:30',False),('2026-11-25T09:15:00+05:30',True),('2026-11-25T15:30:00+05:30',False),('2026-11-28T10:00:00+05:30',False),('2027-01-04T10:00:00+05:30',False)])
def test_session(stamp,expected):
    assert regular_session_open(datetime.fromisoformat(stamp)) is expected

@pytest.mark.parametrize('stamp,expected', [('2026-11-23T06:15:00+00:00',True),('2026-11-23T06:14:59+00:00',False),('2026-11-23T06:22:00+00:00',False),('2026-11-24T06:15:00+00:00',False)])
def test_freshness(stamp,expected):
    m=fixture('UPWARD','UPWARD'); now=datetime.fromisoformat(stamp)
    assert candle_freshness(m,now)['gate_passed'] is expected
    assert build(m,now)['directional_candidate_eligible_on_trend_and_candle_evidence'] is expected

def test_missing_timestamp():
    m=fixture('UPWARD','UPWARD'); del m['timeframes']['5']['candles'][-1]['timestamp']
    assert 'CANDLE_5M_FRESHNESS_UNVERIFIED' in candle_freshness(m,datetime(2026,11,23,6,15,tzinfo=timezone.utc))['blockers']
