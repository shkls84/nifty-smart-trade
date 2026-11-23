import asyncio
from datetime import date, timedelta
from candidate_refresh import CandidateRefresh


def run(result):
    async def refresh():
        return result
    worker = CandidateRefresh(refresh, lambda: None, is_open=lambda: True,
                              today=lambda: date(2026, 11, 23))
    asyncio.run(worker.step())
    return worker.snapshot()


def test_missing_direction():
    s = run({'expiry': '2026-11-23', 'candidate_side': None, 'strike': None,
             'blockers': ['TREND_NOT_ALIGNED']})
    assert s['status'] == 'no_candidate'
    assert s['last_no_candidate_reason'] == 'DIRECTIONAL_CANDIDATE_MISSING'
    assert s['last_observation']['signal_blockers'] == ['TREND_NOT_ALIGNED']
    assert s['decision'] == 'NO_TRADE'


def test_contract_resolution_exception_diagnostic():
    s = run({'expiry': '2026-11-23', 'candidate_side': 'PE', 'strike': 25500,
             'option_subscription_error_type': 'TimeoutError'})
    assert s['last_no_candidate_reason'] == 'CONTRACT_RESOLUTION_ERROR'
    assert s['last_observation']['contract_resolution_error_type'] == 'TimeoutError'


def test_missing_key_with_candidate():
    s = run({'expiry': '2026-11-23', 'candidate_side': 'PE', 'strike': 25500})
    assert s['last_no_candidate_reason'] == 'CONTRACT_KEY_MISSING_OR_INVALID'


def test_invalid_expiry():
    assert run({'expiry': 'bad'})['last_no_candidate_reason'] == 'EXPIRY_MISSING_OR_INVALID'
    assert run({'expiry': '2026-11-22'})['last_no_candidate_reason'] == 'EXPIRY_IN_PAST'


def test_invalid_response():
    assert run(None)['last_no_candidate_reason'] == 'REFRESH_RESULT_NOT_OBJECT'


def test_success_and_reset_after_no_candidate():
    results = [{}, {'expiry': '2026-11-23', 'option_subscription': {'instrument_key': 'NSE_FO|64474'}}]
    async def refresh():
        return results.pop(0)
    worker = CandidateRefresh(refresh, lambda: None, is_open=lambda: True,
                              today=lambda: date(2026, 11, 23))
    async def scenario():
        await worker.step()
        assert worker.snapshot()['last_no_candidate_reason'] is not None
        await worker.step()
        s = worker.snapshot()
        assert s['status'] == 'candidate_observed'
        assert s['last_no_candidate_reason'] is None
        assert s['success_count'] == 1
    asyncio.run(scenario())
