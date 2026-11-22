import asyncio
from datetime import date
from candidate_refresh import CandidateRefresh


def test_closed_does_not_fetch():
    calls = []
    async def refresh():
        calls.append('fetch')
    worker = CandidateRefresh(refresh, lambda: calls.append('clear'), lambda: False)
    asyncio.run(worker.step())
    asyncio.run(worker.step())
    assert calls == ['clear']
    assert worker.snapshot()['decision'] == 'NO_TRADE'


def test_open_refresh():
    async def refresh():
        return {'expiry': date.max.isoformat(), 'option_subscription': {'instrument_key': 'NSE_FO|123'}}
    worker = CandidateRefresh(refresh, lambda: None, lambda: True)
    asyncio.run(worker.step())
    assert worker.status == 'candidate_observed'
    assert worker.snapshot()['automatic_trading'] is False


def test_error_clears():
    calls = []
    async def refresh():
        raise RuntimeError('secret')
    worker = CandidateRefresh(refresh, lambda: calls.append('clear'), lambda: True)
    asyncio.run(worker.step())
    assert calls == ['clear']
    assert worker.last_error == 'RuntimeError'


def test_close_during_refresh():
    calls = []
    state = [True]
    async def refresh():
        state[0] = False
        return {'expiry': date.max.isoformat(), 'option_subscription': {'instrument_key': 'NSE_FO|123'}}
    worker = CandidateRefresh(refresh, lambda: calls.append('clear'), lambda: state[0])
    asyncio.run(worker.step())
    assert calls == ['clear'] and worker.status == 'market_closed'


def test_timeout_retries_and_recovers():
    calls = []
    async def refresh():
        if not calls:
            await asyncio.sleep(1)
        return {'expiry': date.max.isoformat(), 'option_subscription': {'instrument_key': 'NSE_FO|123'}}
    async def scenario():
        worker = CandidateRefresh(refresh, lambda: calls.append('clear'), lambda: True, timeout=.01)
        await worker.step()
        assert worker.snapshot()['planned_delay_seconds'] == 15
        assert worker.snapshot()['failure_count'] == 1
        await worker.step()
        assert worker.snapshot()['success_count'] == 1
        assert worker.snapshot()['last_successful_refresh']
        assert worker.last_error is None
    asyncio.run(scenario())


def test_no_candidate_and_error_cadence():
    async def refresh():
        return {}
    async def scenario():
        worker = CandidateRefresh(refresh, lambda: None, lambda: True)
        await worker.step()
        assert worker.snapshot()['no_candidate_count'] == 1
        assert worker.snapshot()['success_count'] == 0
        assert worker.snapshot()['planned_delay_seconds'] == 60
    asyncio.run(scenario())


def test_concurrent_steps_serialized():
    active = 0
    async def refresh():
        nonlocal active
        active += 1
        assert active == 1
        await asyncio.sleep(.001)
        active -= 1
        return {'expiry': date.max.isoformat(), 'option_subscription': {'instrument_key': 'NSE_FO|123'}}
    async def scenario():
        worker = CandidateRefresh(refresh, lambda: None, lambda: True)
        await asyncio.gather(worker.step(), worker.step())
        assert worker.success_count == 2 and worker.failure_count == 0
    asyncio.run(scenario())


def test_expired_candidate_rejected():
    async def refresh():
        return {'expiry': '2020-01-01', 'option_subscription': {'instrument_key': 'NSE_FO|123'}}
    calls = []
    worker = CandidateRefresh(refresh, lambda: calls.append('clear'), lambda: True)
    asyncio.run(worker.step())
    assert calls == ['clear'] and not worker.snapshot()['candidate_fresh']


def test_candidate_age_and_failure_invalidation():
    now = [0]
    calls = []
    async def refresh():
        if now[0] >= 120:
            raise RuntimeError()
        return {'expiry': date.max.isoformat(), 'option_subscription': {'instrument_key': 'NSE_FO|123'}}
    async def scenario():
        worker = CandidateRefresh(refresh, lambda: calls.append('clear'), lambda: True, clock=lambda: now[0])
        await worker.step()
        assert worker.snapshot()['candidate_fresh']
        now[0] = 120
        assert not worker.snapshot()['candidate_fresh']
        await worker.step()
        assert worker.snapshot()['candidate_age_seconds'] is None
        assert calls
    asyncio.run(scenario())


def test_missing_expiry_rejected():
    async def refresh():
        return {'option_subscription': {'instrument_key': 'NSE_FO|123'}}
    worker = CandidateRefresh(refresh, lambda: None, lambda: True)
    asyncio.run(worker.step())
    assert worker.status == 'no_candidate'
    assert not worker.snapshot()['candidate_fresh']
