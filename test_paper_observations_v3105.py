from datetime import date
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
import paper_observations
from main import app


def test_observation_does_not_create_trade(monkeypatch, tmp_path):
    monkeypatch.setenv('NST_PAPER_DB_PATH', str(tmp_path / 'journal.sqlite3'))
    future = date(2099, 1, 1)
    payload = {'data': [{'strike_price': 25300, 'call_options': {'market_data': {
        'bid_price': 80, 'ask_price': 81, 'volume': 100, 'oi': 100}}}]}
    monkeypatch.setattr(paper_observations, 'get_json', AsyncMock(return_value=payload))
    with TestClient(app) as client:
        res = client.post('/api/paper/observe-quote', params={
            'option_type': 'CE', 'strike': 25300, 'expiry': future.isoformat()})
        assert res.status_code == 200, res.text
        body = res.json()
        assert body['quote_verified'] is False
        assert body['paper_trade_created'] is False
        assert 'EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED' in body['reasons']
        records = client.get('/api/paper/quote-observations').json()['observations']
        assert len(records) == 1
        assert records[0]['quote_verified'] == 0
        assert client.get('/api/paper/trades').json()['trades'] == []
