"""Read-only candidate identity and freshness gate; never certifies quotes."""
def apply_freshness_gate(result, worker):
    sub = result.get('option_subscription') or {}
    key = sub.get('instrument_key')
    fresh = worker.candidate_valid()
    matched = bool(key and key == worker.candidate_key and str(worker.candidate_expiry) == result.get('expiry'))
    blockers = []
    if not fresh:
        blockers.append('CANDIDATE_FRESHNESS_UNVERIFIED')
    if not matched:
        blockers.append('CANDIDATE_IDENTITY_UNVERIFIED')
    quote = result.get('quote_diagnostics') or {}
    quote_key = quote.get('instrument_key')
    quote_match = bool(key and quote_key == key)
    if not quote_match:
        blockers.append('OPTION_QUOTE_CONTRACT_KEY_UNVERIFIED')
    result['candidate_freshness'] = {'candidate_fresh': fresh, 'candidate_identity_matches': matched, 'quote_contract_key_matches': quote_match, 'candidate_max_age_seconds': worker.max_age, 'gate_passed': not blockers}
    if blockers:
        result['blockers'] = list(dict.fromkeys([*(result.get('blockers') or []), *blockers]))
        result.update(decision='NO_TRADE', signal_ready=False, entry=None, stop_loss=None, targets=[], confidence='UNVERIFIED', research_only=True, automatic_trading=False)
        for field in ('target1', 'target2', 'target3'):
            if field in result:
                result[field] = None
    return result
