from datetime import date
import pytest
from strategy_premium_archive_r1 import PremiumArchive, configured_archive

def test_disabled(monkeypatch):
    monkeypatch.delenv('NST_PREMIUM_ARCHIVE_ENABLED',raising=False)
    assert configured_archive() is None

@pytest.mark.asyncio
async def test_invalid_session_rejected():
    a=PremiumArchive(('https://example.com','test'))
    with pytest.raises(ValueError):
        await a.save('NSE_FO|1',date(2026,11,16),[])
