"""NST option observation diagnostics; fail closed, never emit executable trade levels."""
from datetime import datetime, timezone, date
from zoneinfo import ZoneInfo
from math import isfinite
from indicative_levels import build as indicative_levels
from defensive_inputs import validate
from paper_quotes import validate_chain_quote


def _positive(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) and value > 0


def assess(mtf, option_rows, expiry, now=None):
    errors = validate(mtf, option_rows, expiry, now)
    if errors:
        return {'version': '0.4.0-R1-combined', 'research_only': True, 'automatic_trading': False, 'signal_ready': False, 'decision': 'NO_TRADE', 'candidate_side': None, 'strike': None, 'entry': None, 'stop_loss': None, 'targets': [], 'expiry': str(expiry), 'confidence': 'UNVERIFIED', 'blockers': errors, 'indicative_scenario': None, 'parameters': {}, 'explanation': 'Malformed input rejected; no trade.'}
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    blockers = []
    result = {'version': '0.4.0-R1-combined', 'research_only': True,
              'automatic_trading': False, 'signal_ready': False, 'decision': 'NO_TRADE',
              'candidate_side': None, 'strike': None, 'entry': None, 'stop_loss': None,
              'targets': [], 'expiry': str(expiry), 'confidence': 'UNVERIFIED',
              'blockers': blockers, 'indicative_scenario': None, 'quote_diagnostics': None, 'parameters': {'stop_loss_range_pct': [5, 8], 'target_count': 3}}
    try:
        contract_expiry = date.fromisoformat(str(expiry))
        if contract_expiry < now.astimezone(ZoneInfo("Asia/Kolkata")).date():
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
    result['parameters'].update(trend_5m=t5, trend_15m=t15)
    if t5 != t15 or t5 not in ('UPWARD', 'DOWNWARD'):
        blockers.append('TREND_NOT_ALIGNED')
    else:
        result['candidate_side'] = 'CE' if t5 == 'UPWARD' else 'PE'
    if not mtf.get('independently_reconciled'):
        blockers.append('INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED')
    if not isinstance(option_rows, list) or not option_rows:
        blockers.append('OPTION_CHAIN_MISSING')
    else:
        spots = [r['underlying_spot_price'] for r in option_rows
                 if isinstance(r, dict) and _positive(r.get('underlying_spot_price'))]
        if not spots:
            blockers.append('SPOT_PRICE_MISSING')
        elif max(spots) - min(spots) > max(spots) * 0.0001:
            # Rows in the same option-chain snapshot must not disagree materially on spot.
            blockers.append('OPTION_CHAIN_SPOT_INCONSISTENT')
        elif result['candidate_side'] and not any(b in blockers for b in
                ('EXPIRED_OPTION_CONTRACT', 'INVALID_OPTION_EXPIRY', 'OPTION_CHAIN_SPOT_INCONSISTENT')):
            side = 'call_options' if result['candidate_side'] == 'CE' else 'put_options'
            valid = [r for r in option_rows if isinstance(r, dict) and _positive(r.get('strike_price'))]
            if not valid:
                blockers.append('OPTION_STRIKES_MISSING')
            else:
                spot = spots[0]
                from r1_policy import observation
                result['frozen_policy_observation'] = observation(result['candidate_side'], spot, [r['strike_price'] for r in valid], now)
                if result['frozen_policy_observation']['strike'] is None:
                    blockers.append('FROZEN_ITM_STRIKE_MISSING')
                blockers.extend(result['frozen_policy_observation']['blockers'])
                from strategy45_r1 import eligible_rows
                eligible = eligible_rows(option_rows, result['candidate_side'])
                selected = [r for r in eligible if r['strike_price'] == result['frozen_policy_observation']['strike']]
                if len(selected) != 1:
                    blockers.append('FROZEN_STRIKE_UNAVAILABLE_RESEARCH_FALLBACK')
                    selected = eligible[:1]
                if len(selected) != 1:
                    blockers.append('ITM_STRIKE_NOT_UNIQUE_OR_MISSING')
                else:
                    row = selected[0]
                    contract = row.get(side)
                    quote = contract.get('market_data') if isinstance(contract, dict) else None
                    quote = quote if isinstance(quote, dict) else {}
                    bid, ask = quote.get('bid_price'), quote.get('ask_price')
                    if not (_positive(bid) and _positive(ask) and ask >= bid):
                        blockers.append('OPTION_BID_ASK_INVALID')
                    elif (ask - bid) / ((ask + bid) / 2) > 0.03:
                        blockers.append('OPTION_SPREAD_TOO_WIDE')
                    elif not _positive(quote.get('volume')):
                        blockers.append('OPTION_VOLUME_MISSING')
                    elif not _positive(quote.get('oi')):
                        blockers.append('OPTION_OPEN_INTEREST_MISSING')
                    else:
                        result['quote_diagnostics'] = validate_chain_quote(
                            option_rows, result['candidate_side'], row['strike_price'],
                            contract_expiry, observed_at=now)
                        result['strike'] = row['strike_price']
                        result['parameters'].update(observed_bid=bid, observed_ask=ask,
                                                    observed_spread_pct=round(100 * (ask - bid) / ((ask + bid) / 2), 3),
                                                    observed_volume=quote['volume'], observed_oi=quote['oi'])
                        result['indicative_scenario'] = indicative_levels(ask, bid, sl_pct=result['frozen_policy_observation']['stop_pct'])
                        # Broker timestamps and independently verified quote provenance remain required.
                        blockers.extend(reason for reason in result['quote_diagnostics']['reasons']
                                        if reason not in blockers)
                        blockers.append('OPTION_QUOTE_FRESHNESS_UNVERIFIED')
    blockers.append('LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING')
    result['explanation'] = 'Directional observation only; trade blocked until all live-data and execution-safety gates pass.'
    return result
