import pytest
from unittest.mock import AsyncMock, patch
import supabase_history

@pytest.mark.asyncio
async def test_readback_unconfigured_fails_closed():
    with patch.object(supabase_history, 'config', return_value=None):
        result = await supabase_history.verify_existing('key','2026-11-17', [])
    assert result['readback_verified'] is False
    assert result['status'] == 'NOT_CONFIGURED'

@pytest.mark.asyncio
async def test_readback_exact_match():
    candles = [{'timestamp':'2026-11-17T09:15:00+05:30','open':100}]
    response = type('Response', (), {'status_code':200, 'json':lambda self:[{'candle_count':1,'sha256':supabase_history.digest(candles),'candles':candles}]})()
    client = AsyncMock()
    client.get.return_value = response
    client.__aenter__.return_value = client
    with patch.object(supabase_history,'config',return_value=('https://example.supabase.co','secret')):
        with patch.object(supabase_history.httpx,'AsyncClient',return_value=client):
            result = await supabase_history.verify_existing('key','2026-11-17',candles)
    assert result['readback_verified'] is True

@pytest.mark.asyncio
async def test_readback_checksum_mismatch_fails_closed():
    candles = [{'close':100}]
    response = type('Response', (), {'status_code':200, 'json':lambda self:[{'candle_count':1,'sha256':'wrong','candles':candles}]})()
    client = AsyncMock()
    client.get.return_value = response
    client.__aenter__.return_value = client
    with patch.object(supabase_history,'config',return_value=('https://example.supabase.co','secret')):
        with patch.object(supabase_history.httpx,'AsyncClient',return_value=client):
            result = await supabase_history.verify_existing('key','2026-11-17',candles)
    assert result['readback_verified'] is False
