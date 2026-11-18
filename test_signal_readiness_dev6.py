import asyncio
from unittest.mock import AsyncMock, patch
import main


def test_audit_unverified_stays_blocked():
    mock = AsyncMock(return_value={'session_count': 4, 'complete_and_reconciled_count': 2,
                                    'all_sessions_reconciled': False,
                                    'indicator_continuity_verified': False,
                                    'all_sessions_persisted': False})
    with patch.object(main, 'multi_session_continuity', mock):
        result = asyncio.run(main.signal_readiness_audit())
    assert result['decision'] == 'NO_TRADE'
    assert 'INSUFFICIENT_MULTI_SESSION_WARMUP' in result['blockers']
    assert result['history']['sessions_reconciled'] == 2


def test_audit_verified_history_does_not_enable_trade():
    mock = AsyncMock(return_value={'session_count': 4, 'complete_and_reconciled_count': 4,
                                    'all_sessions_reconciled': True,
                                    'indicator_continuity_verified': True,
                                    'all_sessions_persisted': True})
    with patch.object(main, 'multi_session_continuity', mock):
        result = asyncio.run(main.signal_readiness_audit())
    assert result['status'] == 'HISTORY_EVIDENCE_VERIFIED'
    assert result['decision'] == 'NO_TRADE'
    assert result['signal_ready'] is False
    assert 'OPTION_QUOTE_FRESHNESS_UNVERIFIED' in result['blockers']


def test_audit_upstream_failure_fail_closed():
    with patch.object(main, 'multi_session_continuity', AsyncMock(side_effect=RuntimeError('secret'))):
        result = asyncio.run(main.signal_readiness_audit())
    assert result['status'] == 'EVIDENCE_UNAVAILABLE'
    assert 'secret' not in str(result)
    assert result['decision'] == 'NO_TRADE'


def test_version_and_route():
    assert main.app.version == '0.4.0-integrated4'
    assert main.health()['openapi_version_matches'] is True
    assert any(r.path == '/api/signal-readiness-audit' for r in main.app.routes)
