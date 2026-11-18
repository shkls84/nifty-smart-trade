import asyncio
import main


def test_no_candidate_fail_closed(monkeypatch):
    async def diagnostic():
        return {'candidate_side': None, 'strike': None, 'expiry': '2026-11-23', 'blockers': ['TREND_NOT_ALIGNED']}
    monkeypatch.setattr(main, 'manual_signal_diagnostics', diagnostic)
    result = asyncio.run(main.option_quote_readiness())
    assert result['decision'] == 'NO_TRADE'
    assert result['quote_verified'] is False
    assert 'NO_VALIDATED_OPTION_CANDIDATE' in result['blockers']


def test_candidate_without_timestamp_remains_blocked(monkeypatch):
    async def diagnostic():
        return {'candidate_side': 'CE', 'strike': 25000, 'expiry': '2026-11-23', 'blockers': []}
    async def chain(expiry):
        return {'data': [{'strike_price': 25000, 'call_options': {'market_data': {'bid_price': 99, 'ask_price': 100, 'volume': 100, 'oi': 100}}}]}
    monkeypatch.setattr(main, 'manual_signal_diagnostics', diagnostic)
    monkeypatch.setattr(main, 'option_chain', chain)
    result = asyncio.run(main.option_quote_readiness())
    assert result['decision'] == 'NO_TRADE'
    assert result['quote_verified'] is False
    assert 'EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED' in result['blockers']
    assert result['quote']['ask'] == 100


def test_broker_error_fail_closed(monkeypatch):
    async def diagnostic():
        raise RuntimeError('secret broker token')
    monkeypatch.setattr(main, 'manual_signal_diagnostics', diagnostic)
    result = asyncio.run(main.option_quote_readiness())
    assert result['decision'] == 'NO_TRADE'
    assert result['error_type'] == 'RuntimeError'
    assert 'secret' not in str(result)
