"""NST manual decision diagnostics. Fail closed: no executable trade recommendations.

The candidate is intentionally not a signal until real-time freshness, broker option
quote provenance, independent history reconciliation, and replay tests are certified.
"""
from datetime import datetime, timezone, timedelta, date
from math import isfinite


def _positive(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) and value > 0


def assess(mtf, option_rows, expiry, now=None):
    now = now or datetime.now(timezone.utc)
    blockers = []
    result = {'version': '0.4.0-dev2', 'research_only': True,
              'automatic_trading': False, 'signal_ready': False, 'decision': 'NO_TRADE',
              'candidate_side': None, 'strike': None, 'entry': None, 'stop_loss': None,
              'targets': [], 'expiry': str(expiry), 'confidence': 'UNVERIFIED',
              'blockers': blockers, 'parameters': {'stop_loss_range_pct': [5, 8], 'target_count': 3}}
    try:
        contract_expiry = date.fromisoformat(str(expiry))
        if contract_expiry < now.date():
            blockers.append('EXPIRED_OPTION_CONTRACT')
    except (ValueError, TypeError):
        blockers.append('INVALID_OPTION_EXPIRY')
    quality = mtf.get('quality') or {}
    if quality.get('quality_flags') or quality.get('status') in ('BLOCKED', 'FAILED'):
        blockers.append('CANDLE_QUALITY_NOT_CLEARED')
    frames = mtf.get('timeframes') or {}
    five, fifteen = frames.get('5') or {}, frames.get('15') or {}
    if five.get('complete_count', 0) < 50 or fifteen.get('complete_count', 0) < 50:
        blockers.append('INSUFFICIENT_MULTI_SESSION_WARMUP')
    t5, t15 = five.get('trend_observation'), fifteen.get('trend_observation')
    result['parameters']['trend_5m'] = t5
    result['parameters']['trend_15m'] = t15
    if t5 != t15 or t5 not in ('UPWARD', 'DOWNWARD'):
        blockers.append('TREND_NOT_ALIGNED')
    else:
        result['candidate_side'] = 'CE' if t5 == 'UPWARD' else 'PE'
    # An intraday-only response is not independently reconciled with broker history.
    if not mtf.get('independently_reconciled'):
        blockers.append('INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED')
    if not isinstance(option_rows, list) or not option_rows:
        blockers.append('OPTION_CHAIN_MISSING')
    else:
        side = 'call_options' if result['candidate_side'] == 'CE' else 'put_options'
        spot = next((r.get('underlying_spot_price') for r in option_rows if isinstance(r, dict) and _positive(r.get('underlying_spot_price'))), None)
        if not spot:
            blockers.append('SPOT_PRICE_MISSING')
        elif result['candidate_side']:
            valid = [r for r in option_rows if isinstance(r, dict) and _positive(r.get('strike_price'))]
            if valid:
                row = min(valid, key=lambda r: abs(r['strike_price'] - spot))
                if sum(r['strike_price'] == row['strike_price'] for r in valid) != 1:
                    blockers.append('ATM_STRIKE_NOT_UNIQUE')
                quote = (row.get(side) or {}).get('market_data') or {}
                bid, ask = quote.get('bid_price'), quote.get('ask_price')
                if not (_positive(bid) and _positive(ask) and ask >= bid):
                    blockers.append('OPTION_BID_ASK_INVALID')
                elif (ask - bid) / ((ask + bid) / 2) > 0.03:
                    blockers.append('OPTION_SPREAD_TOO_WIDE')
                elif not _positive(quote.get('volume')):
                    blockers.append('OPTION_VOLUME_MISSING')
                elif not _positive(quote.get('oi')):
                    blockers.append('OPTION_OPEN_INTEREST_MISSING')
                elif 'ATM_STRIKE_NOT_UNIQUE' not in blockers:
                    result['strike'] = row['strike_price']
                    result['parameters']['observed_bid'] = bid
                    result['parameters']['observed_ask'] = ask
                    # Do not publish entry/SL/targets without timestamped, validated quotes.
                    blockers.append('OPTION_QUOTE_FRESHNESS_UNVERIFIED')
            else:
                blockers.append('OPTION_STRIKES_MISSING')
    blockers.append('LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING')
    result['explanation'] = 'Directional observation only; trade blocked until all live-data and execution-safety gates pass.'
    return result
