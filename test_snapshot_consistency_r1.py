"""Ensure readiness does not silently mix quotes from two different snapshots."""
import asyncio
import main

def test_readiness_reuses_signal_quote_snapshot(monkeypatch):
    async def diagnostic():
        return {
            'candidate_side': 'CE', 'strike': 25000, 'expiry': '2099-11-19',
            'blockers': ['EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED'],
            'quote_diagnostics': {
                'quote_verified': False, 'ask': 120,
                'reasons': ['EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED']}}
    async def must_not_fetch(_):
        raise AssertionError('second option-chain request is not snapshot consistent')
    monkeypatch.setattr(main, 'manual_signal_diagnostics', diagnostic)
    monkeypatch.setattr(main, 'option_chain', must_not_fetch)
    result = asyncio.run(main.option_quote_readiness())
    assert result['quote']['ask'] == 120
    assert result['stage'] == 'quote_validation'
    assert result['decision'] == 'NO_TRADE'
    assert result['blockers'].count('EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED') == 1

def test_readiness_never_promotes_unverified_quote(monkeypatch):
    async def diagnostic():
        return {
            'candidate_side': 'PE', 'strike': 25000, 'expiry': '2099-11-19',
            'blockers': [],
            'quote_diagnostics': {'quote_verified': True, 'ask': 90, 'reasons': []}}
    monkeypatch.setattr(main, 'manual_signal_diagnostics', diagnostic)
    result = asyncio.run(main.option_quote_readiness())
    assert result['quote_verified'] is False
    assert result['decision'] == 'NO_TRADE'
    assert 'LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING' in result['blockers']
