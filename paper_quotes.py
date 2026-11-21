"""Read-only option-chain quote validation. No orders or autonomous entries."""
import math
from datetime import date, datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from upstox import get_json
from quote_provenance import audit as quote_provenance_audit
import os

router = APIRouter(prefix='/api/paper', tags=['paper-research'])

class QuoteRequest(BaseModel):
    option_type: Literal['CE', 'PE']
    strike: float = Field(gt=0)
    expiry: date


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _parse_exchange_time(value):
    """Parse explicit broker timestamp; never infer it from HTTP receipt time."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        if isinstance(value, (int, float)):
            if not math.isfinite(value) or value <= 0:
                return None
            # Epoch seconds or milliseconds only; reject ambiguous small numbers.
            seconds = value / 1000 if value > 1e11 else value
            if seconds < 946684800:
                return None
            return datetime.fromtimestamp(seconds, timezone.utc)
        if isinstance(value, str):
            if value.isdecimal():
                return _parse_exchange_time(int(value))
            parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
            return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except (ValueError, OverflowError, OSError, TypeError):
        return None
    return None


def _timestamp_quality(md, now):
    # last_trade_time is a trade timestamp, not proof that bid/ask is current.
    # Only an explicit quote-level timestamp is considered, never HTTP receipt time.
    raw = md.get('quote_timestamp')
    if raw is None:
        return None, ['EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED']
    ts = _parse_exchange_time(raw)
    if ts is None:
        return None, ['INVALID_EXCHANGE_QUOTE_TIMESTAMP']
    reasons = []
    if ts > now + timedelta(seconds=5):
        reasons.append('EXCHANGE_TIMESTAMP_IN_FUTURE')
    if now - ts > timedelta(seconds=60):
        reasons.append('STALE_EXCHANGE_QUOTE')
    ist = ts.astimezone(ZoneInfo('Asia/Kolkata'))
    if ist.weekday() >= 5 or not (9 * 60 + 15 <= ist.hour * 60 + ist.minute <= 15 * 60 + 30):
        reasons.append('OUTSIDE_NSE_SESSION')
    # Broker REST quote_timestamp semantics not independently established.
    reasons.append('QUOTE_TIMESTAMP_PROVENANCE_UNVERIFIED')
    return ts.isoformat(), reasons


def validate_chain_quote(rows, option_type, strike, expiry, *, observed_at=None):
    """Conservative validation: no exchange quote timestamp => no verified live quote."""
    if not isinstance(rows, list):
        raise ValueError('Invalid option chain data')
    matching = [r for r in rows if isinstance(r, dict) and _number(r.get('strike_price')) == float(strike)]
    if len(matching) != 1:
        return {'quote_usable': False, 'quote_verified': False, 'reasons': ['STRIKE_NOT_UNIQUELY_FOUND']}
    row = matching[0]
    side = row.get('call_options' if option_type == 'CE' else 'put_options')
    if not isinstance(side, dict):
        side = {}
    md = side.get('market_data')
    if not isinstance(md, dict):
        md = {}
    bid, ask = _number(md.get('bid_price')), _number(md.get('ask_price'))
    volume, oi = _number(md.get('volume')), _number(md.get('oi'))
    reasons = []
    if bid is None or ask is None or bid <= 0 or ask <= 0 or ask < bid:
        reasons.append('INVALID_BID_ASK')
    spread = ((ask-bid)/((ask+bid)/2)*100) if bid and ask and ask >= bid else None
    if spread is not None and spread > 3:
        reasons.append('WIDE_SPREAD')
    if volume is None or volume <= 0:
        reasons.append('NO_VOLUME')
    if oi is None or oi <= 0:
        reasons.append('NO_OPEN_INTEREST')
    now = observed_at or datetime.now(timezone.utc)
    if not isinstance(now, datetime) or now.tzinfo is None:
        raise ValueError('observed_at must be a timezone-aware datetime')
    if not isinstance(expiry, date) or isinstance(expiry, datetime):
        raise ValueError('expiry must be a date')
    if expiry < now.astimezone(ZoneInfo('Asia/Kolkata')).date():
        reasons.append('EXPIRED_CONTRACT')
    exchange_timestamp, timestamp_reasons = _timestamp_quality(md, now)
    reasons.extend(timestamp_reasons)
    return {'quote_usable': False, 'quote_verified': False, 'reasons': reasons,
            'strike': strike, 'option_type': option_type, 'expiry': expiry.isoformat(),
            'bid': bid, 'ask': ask, 'spread_pct': round(spread, 3) if spread is not None else None,
            'volume': volume, 'open_interest': oi,
            'received_at': now.isoformat(), 'exchange_timestamp': exchange_timestamp,
            'received_at_is_exchange_timestamp': False,
            'provenance_audit': quote_provenance_audit(md, now),
            'research_only': True, 'decision': 'NO_TRADE'}


@router.get('/verified-quote')
async def verified_quote(option_type: Literal['CE', 'PE'], strike: float = Query(gt=0), expiry: date = Query(...)):
    key = os.getenv('NIFTY_INSTRUMENT_KEY', 'NSE_INDEX|Nifty 50')
    payload = await get_json('/v2/option/chain', {'instrument_key': key, 'expiry_date': expiry.isoformat()})
    if not isinstance(payload, dict) or not isinstance(payload.get('data'), list):
        raise HTTPException(502, 'Unexpected option chain response')
    return validate_chain_quote(payload['data'], option_type, strike, expiry)
