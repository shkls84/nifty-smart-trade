from datetime import datetime, timezone
from trend_decision_r1 import build


def fixture(a='UPWARD', b='DOWNWARD', verified=True):
    def frame(trend):
        closes = [100, 101, 102] if trend == 'UPWARD' else [102, 101, 100] if trend == 'DOWNWARD' else [100, 100, 100]
        return {'candles': [{'timestamp': '2026-11-23T06:00:00+00:00', 'close': c} for c in closes],
                'trend_observation': trend, 'complete_count': 100, 'analysis': {'rsi14': 55}}
    return {'timeframes': {'5': dict(frame(a), candles=[dict(c, timestamp='2026-11-23T06:10:00+00:00') for c in frame(a)['candles']]), '15': frame(b)},
            'reconciliation': {'5': {'verified': verified}, '15': {'verified': verified}},
            'independently_reconciled': verified, 'quality': {'quality_flags': []}}


def test_misaligned():
    r = build(fixture()); assert not r['trend_aligned']; assert 'TREND_NOT_ALIGNED' in r['eligibility_blockers']; assert r['indicative_side_only'] is None

def test_aligned_is_still_no_trade():
    r = build(fixture('DOWNWARD','DOWNWARD'), now=datetime(2026,11,23,6,15,tzinfo=timezone.utc)); assert r['indicative_side_only'] == 'PE'; assert r['decision'] == 'NO_TRADE'; assert not r['signal_ready']

def test_reconciliation_gate():
    r = build(fixture('UPWARD','UPWARD',False)); assert not r['directional_candidate_eligible_on_trend_and_candle_evidence']

def test_rule_mismatch():
    m=fixture('UPWARD','UPWARD'); m['timeframes']['5']['trend_observation']='DOWNWARD'; r=build(m); assert 'TREND_RECOMPUTATION_MISMATCH' in r['eligibility_blockers']

def test_sideways():
    r=build(fixture('SIDEWAYS','SIDEWAYS')); assert 'TREND_NOT_ALIGNED' in r['eligibility_blockers']

def test_missing_bars():
    m=fixture();m['timeframes']['5']['candles']=[];r=build(m);assert 'TREND_RECOMPUTATION_MISMATCH' in r['eligibility_blockers']
