"""Read-only option-chain quote validation. No orders or autonomous entries."""
import math
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from upstox import get_json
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


def validate_chain_quote(rows, option_type, strike, expiry, *, observed_at=None):
    """Conservative validation: no exchange quote timestamp => no verified live quote."""
    if not isinstance(rows, list):
        raise ValueError('Invalid option chain data')
    matching = [r for r in rows if isinstance(r, dict) and _number(r.get('strike_price')) == float(strike)]
    if len(matching) != 1:
        return {'quote_usable': False, 'quote_verified': False, 'reasons': ['STRIKE_NOT_UNIQUELY_FOUND']}
    row = matching[0]
    side = row.get('call_options' if option_type == 'CE' else 'put_options') or {}
    md = side.get('market_data') or {}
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
    if expiry < datetime.now(timezone.utc).date():
        reasons.append('EXPIRED_CONTRACT')
    # A REST response receipt time is NOT an exchange quote timestamp.
    reasons.append('EXCHANGE_QUOTE_TIMESTAMP_UNVERIFIED')
    return {'quote_usable': False, 'quote_verified': False, 'reasons': reasons,
            'strike': strike, 'option_type': option_type, 'expiry': expiry.isoformat(),
            'bid': bid, 'ask': ask, 'spread_pct': round(spread, 3) if spread is not None else None,
            'volume': volume, 'open_interest': oi,
            'received_at': (observed_at or datetime.now(timezone.utc)).isoformat(),
            'received_at_is_exchange_timestamp': False,
            'research_only': True, 'decision': 'NO_TRADE'}


@router.get('/verified-quote')
async def verified_quote(option_type: Literal['CE', 'PE'], strike: float = Query(gt=0), expiry: date = Query(...)):
    key = os.getenv('NIFTY_INSTRUMENT_KEY', 'NSE_INDEX|Nifty 50')
    payload = await get_json('/v2/option/chain', {'instrument_key': key, 'expiry_date': expiry.isoformat()})
    if not isinstance(payload, dict) or not isinstance(payload.get('data'), list):
        raise HTTPException(502, 'Unexpected option chain response')
    return validate_chain_quote(payload['data'], option_type, strike, expiry)
