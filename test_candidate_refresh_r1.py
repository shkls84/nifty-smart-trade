import asyncio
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
        return {'option_subscription': {'instrument_key': 'NSE_FO|123'}}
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
        return {'option_subscription': {'instrument_key': 'NSE_FO|123'}}
    worker = CandidateRefresh(refresh, lambda: calls.append('clear'), lambda: state[0])
    asyncio.run(worker.step())
    assert calls == ['clear'] and worker.status == 'market_closed'
