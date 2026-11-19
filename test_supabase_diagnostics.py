import asyncio
from unittest.mock import patch
import httpx
from supabase_diagnostics import supabase_status


def test_not_configured():
    with patch('supabase_diagnostics.config', return_value=None):
        result = asyncio.run(supabase_status())
    assert result['status'] == 'NOT_CONFIGURED'
    assert result['decision'] == 'NO_TRADE'


def test_table_accessible():
    def handler(request):
        assert request.url.path == '/rest/v1/nst_historical_candles'
        assert request.url.params['limit'] == '0'
        return httpx.Response(200, json=[])
    real_client = httpx.AsyncClient
    def mock_client(*args, **kwargs):
        kwargs['transport'] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)
    with patch('supabase_diagnostics.config', return_value=('https://example.supabase.co', 'fake-key')):
        with patch('supabase_diagnostics.httpx.AsyncClient', side_effect=mock_client):
            result = asyncio.run(supabase_status())
    assert result['history_table_accessible'] is True
    assert result['storage_durable'] is False
    assert result['decision'] == 'NO_TRADE'


def test_auth_failure_does_not_leak_key():
    real_client = httpx.AsyncClient
    def mock_client(*args, **kwargs):
        kwargs['transport'] = httpx.MockTransport(lambda request: httpx.Response(401))
        return real_client(*args, **kwargs)
    with patch('supabase_diagnostics.config', return_value=('https://example.supabase.co', 'SECRET')):
        with patch('supabase_diagnostics.httpx.AsyncClient', side_effect=mock_client):
            result = asyncio.run(supabase_status())
    assert result['status'] == 'AUTH_REJECTED'
    assert 'SECRET' not in str(result)
