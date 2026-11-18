"""Merge independent historical evidence into a research-only diagnostic.

This is an on-demand snapshot, not a certification or trade authorization.
"""

HISTORY_FLAGS = frozenset({'INSUFFICIENT_MULTI_SESSION_WARMUP',
                           'INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED'})


def merge_readiness(plan, audit):
    result = dict(plan)
    history = audit.get('history') if isinstance(audit, dict) else None
    history = history if isinstance(history, dict) else {}
    reconciled = history.get('independent_reconciliation_verified') is True
    continuity = history.get('indicator_continuity_verified') is True
    durable = history.get('durable_history_verified') is True
    blockers = [b for b in plan.get('blockers', []) if b not in HISTORY_FLAGS]
    if not continuity:
        blockers.append('INSUFFICIENT_MULTI_SESSION_WARMUP')
    if not reconciled:
        blockers.append('INDEPENDENT_HISTORY_RECONCILIATION_NOT_VERIFIED')
    if not durable:
        blockers.append('DURABLE_HISTORY_NOT_VERIFIED')
    if not (continuity and reconciled) and audit.get('status') == 'EVIDENCE_UNAVAILABLE':
        blockers.append('HISTORICAL_EVIDENCE_UNAVAILABLE')
    blockers.extend(['OPTION_QUOTE_FRESHNESS_UNVERIFIED',
                     'LIVE_END_TO_END_SIGNAL_CERTIFICATION_PENDING'])
    result['blockers'] = list(dict.fromkeys(blockers))
    result['historical_evidence'] = {
        'sessions_checked': history.get('sessions_checked'),
        'sessions_reconciled': history.get('sessions_reconciled'),
        'indicator_continuity_verified': continuity,
        'independent_reconciliation_verified': reconciled,
        'durable_history_verified': durable,
        'audit_status': audit.get('status'),
    }
    result.update(decision='NO_TRADE', signal_ready=False, entry=None,
                  stop_loss=None, target1=None, target2=None, target3=None,
                  confidence='UNVERIFIED', research_only=True)
    result['explanation'] = ('On-demand historical evidence combined with candidate observation. '
                             'Live quote provenance and end-to-end certification remain pending.')
    return result
