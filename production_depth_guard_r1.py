"""Fail-closed observation guard for option depth. No exchange timestamp/sequence claims."""
import math
import time

class ProductionDepthGuard:
    def __init__(self, max_age_seconds=10):
        self.max_age_seconds = max_age_seconds
        self.key = None
        self.generation = None
        self.subscribed = False
        self.last_receipt_monotonic = None
        self.accepted_count = 0
        self.rejected_count = 0
        self.last_rejection = None

    def invalidate(self):
        self.key = None
        self.generation = None
        self.subscribed = False
        self.last_receipt_monotonic = None

    def subscribe(self, key, generation):
        self.invalidate()
        if not isinstance(key, str) or not key.startswith('NSE_FO|') or not isinstance(generation, int) or isinstance(generation, bool) or generation < 1:
            self.last_rejection = 'INVALID_SUBSCRIPTION_IDENTITY'
            return False
        self.key, self.generation, self.subscribed = key, generation, True
        return True

    def observe(self, *, key, generation, bid, ask, receipt_monotonic=None, now_monotonic=None):
        now = time.monotonic() if now_monotonic is None else now_monotonic
        receipt = now if receipt_monotonic is None else receipt_monotonic
        reason = None
        if not self.subscribed or key != self.key or generation != self.generation:
            reason = 'SUBSCRIPTION_IDENTITY_MISMATCH'
        elif not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (now, receipt)) or receipt > now or now - receipt > self.max_age_seconds or (self.last_receipt_monotonic is not None and receipt <= self.last_receipt_monotonic):
            reason = 'RECEIPT_NOT_FRESH_OR_MONOTONIC'
        elif not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (bid, ask)) or not 0 < bid <= ask:
            reason = 'INVALID_TOP_BOOK'
        if reason:
            self.rejected_count += 1
            self.last_rejection = reason
            return False
        self.last_receipt_monotonic = receipt
        self.accepted_count += 1
        self.last_rejection = None
        return True

    def snapshot(self):
        return {'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE',
                'contract': self.key, 'generation': self.generation, 'subscribed': self.subscribed,
                'accepted_observations': self.accepted_count, 'rejected_observations': self.rejected_count,
                'last_rejection': self.last_rejection, 'exchange_bbo_timestamp_verified': False,
                'replay_certified': False, 'live_reconnect_certified': False,
                'warning': 'Local receipt monotonicity is not broker sequence validation or exchange timestamp verification.'}
