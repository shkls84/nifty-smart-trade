from readiness_merge import merge_readiness


def test_verified_history_removes_stale_blockers_but_not_safety():
    plan = {'blockers': ['INSUFFICIENT_MULTI_SESSION_WARMUP',
                         'INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED'],
            'candidate_side': 'CE', 'entry': 150, 'signal_ready': True}
    audit = {'status': 'HISTORY_EVIDENCE_VERIFIED', 'history': {
        'sessions_checked': 4, 'sessions_reconciled': 4,
        'indicator_continuity_verified': True,
        'independent_reconciliation_verified': True,
        'durable_history_verified': False}}
    result = merge_readiness(plan, audit)
    assert 'INSUFFICIENT_MULTI_SESSION_WARMUP' not in result['blockers']
    assert 'INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED' not in result['blockers']
    assert 'DURABLE_HISTORY_NOT_VERIFIED' in result['blockers']
    assert result['entry'] is None and result['decision'] == 'NO_TRADE'


def test_unavailable_history_fails_closed():
    result = merge_readiness({'blockers': []}, {'status': 'EVIDENCE_UNAVAILABLE'})
    assert 'HISTORICAL_EVIDENCE_UNAVAILABLE' in result['blockers']
    assert 'OPTION_QUOTE_FRESHNESS_UNVERIFIED' in result['blockers']
    assert not result['signal_ready']
