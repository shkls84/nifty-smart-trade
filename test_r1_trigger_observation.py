from r1_live_context import combine
import pytest
@pytest.mark.parametrize('side,confirmed,match,expected',[('CE',False,True,True),('PE',False,True,False),('PE',True,True,True),('PE',True,False,False)])
def test_observation(side,confirmed,match,expected):
    r=combine(dict(candidate_side=side,index_filter_observation=dict(filter_passed=True,as_of='t'),premium_preview=dict(instrument_key='k',as_of='t',premium_confirmation_observed=confirmed),option_subscription=dict(instrument_key='k' if match else 'other')))
    assert r['filters_observed']==expected
    assert r['decision']=='NO_TRADE' and not r['signal_ready'] and not r['event_anchor_verified']

def test_anchor_match_requires_original_event():
    e=dict(side='PE',timestamp='2026-11-30T10:45:00+05:30')
    r=dict(candidate_side='PE',index_filter_observation=dict(as_of='t'),premium_preview=dict(instrument_key='k',as_of='t',confirmed_anchors=[e]),option_subscription=dict(instrument_key='k'),event_anchor_candidates=[e])
    assert combine(r)['anchor_match_observed']
    r['event_anchor_candidates']=[]
    assert not combine(r)['anchor_match_observed']
    assert combine(r)['decision']=='NO_TRADE'
