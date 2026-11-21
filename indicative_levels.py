"""Research-only option-premium scenarios, not executable orders or forecasts."""
from math import isfinite


def build(ask, bid, *, sl_pct=6.0, target_multiples=(1.0, 1.5, 2.0)):
    """Build premium-relative illustrative levels; does not validate quote freshness."""
    for value in (ask, bid, sl_pct, *target_multiples):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            raise ValueError('non-finite or non-numeric scenario input')
    if ask <= 0 or bid <= 0 or bid > ask or not 5 <= sl_pct <= 8:
        raise ValueError('invalid bid/ask or SL range')
    if len(target_multiples) != 3 or any(x <= 0 for x in target_multiples) or list(target_multiples) != sorted(set(target_multiples)):
        raise ValueError('three increasing positive targets required')
    risk = ask * sl_pct / 100
    return {
        'type': 'ILLUSTRATIVE_ONLY',
        'reference_ask': round(ask, 4),
        'reference_bid': round(bid, 4),
        'sl_pct': sl_pct,
        'illustrative_stop': round(ask - risk, 4),
        'illustrative_targets': [round(ask + risk * multiple, 4) for multiple in target_multiples],
        'risk_per_unit_before_costs': round(risk, 4),
        'spread_per_unit': round(ask - bid, 4),
        'executable': False,
        'warning': 'Not a live trade recommendation. Quote timestamp, execution costs, slippage and forward validation pending.'
    }
