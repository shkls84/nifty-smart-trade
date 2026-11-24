"""Read-only candidate and option quote safety gate; never authorizes orders."""
from quote_identity import assess_quote_identity


def apply_freshness_gate(result, worker):
    sub = result.get('option_subscription') or {}
    key = sub.get('instrument_key')
    fresh = worker.candidate_valid()
    matched = bool(key and key == worker.candidate_key and str(worker.candidate_expiry) == result.get('expiry'))
    quote = result.get('quote_diagnostics') or {}
    identity = assess_quote_identity(quote, sub, expiry=result.get('expiry'),
                                     side=result.get('candidate_side'), strike=result.get('strike'))
    result['quote_identity'] = identity
    blockers = []
    if not fresh:
        blockers.append('CANDIDATE_FRESHNESS_UNVERIFIED')
    if not matched:
        blockers.append('CANDIDATE_IDENTITY_UNVERIFIED')
    blockers.extend(identity['reasons'])
    result['candidate_freshness'] = {
        'worker_candidate_instrument_key': worker.candidate_key,
        'selected_instrument_key': key,
        'candidate_fresh': fresh, 'candidate_identity_matches': matched,
        'quote_contract_key_matches': identity['contract_key_matches'],
        'candidate_max_age_seconds': worker.max_age,
        'gate_passed': fresh and matched and identity['quote_identity_verified'],
    }
    if blockers:
        result['blockers'] = list(dict.fromkeys([*(result.get('blockers') or []), *blockers]))
        result.update(decision='NO_TRADE', signal_ready=False, entry=None,
                      stop_loss=None, targets=[], confidence='UNVERIFIED',
                      research_only=True, automatic_trading=False)
        for field in ('target1', 'target2', 'target3'):
            if field in result:
                result[field] = None
    return result
