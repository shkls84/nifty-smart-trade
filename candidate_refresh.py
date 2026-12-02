"""Scheduled research candidate refresh; never authorizes orders."""
import asyncio
import time
from contextlib import suppress
from datetime import datetime, timezone, date
from zoneinfo import ZoneInfo
from nse_calendar_2026 import session_status
from upstox_stream import market_open


def eligible():
    return market_open()


def safe_failure(exc):
    detail = getattr(exc, 'detail', None)
    status = getattr(exc, 'status_code', None)
    result = {'failure_category': 'WORKER_TIMEOUT' if isinstance(exc, TimeoutError) else 'WORKER_REFRESH_FAILED'}
    if type(status) is int and 400 <= status <= 599:
        result['http_status'] = status
    if isinstance(detail, dict):
        code = detail.get('code')
        if code in ('UPSTREAM_COOLDOWN', 'UPSTREAM_RATE_LIMIT', 'UPSTREAM_ERROR'):
            result['failure_category'] = code
        for key in ('upstream_http_status', 'retry_after_seconds'):
            value = detail.get(key)
            if type(value) is int and (400 <= value <= 599 if key == 'upstream_http_status' else 0 < value <= 86400):
                result[key] = value
    elif isinstance(detail, str):
        result['failure_category'] = {
            'No valid broker-listed option expiry available': 'BROKER_EXPIRY_UNAVAILABLE',
            'UPSTOX_ACCESS_TOKEN not configured on server': 'BROKER_TOKEN_MISSING',
            'Upstox API timed out': 'UPSTREAM_TIMEOUT',
            'Upstox API connection failed': 'UPSTREAM_CONNECTION_FAILED',
        }.get(detail, result['failure_category'])
    return result


class CandidateRefresh:
    def __init__(self, refresh, clear, is_open=eligible, interval=60, timeout=45, retry_interval=15, max_age=120, clock=time.monotonic, today=None):
        self.refresh, self.clear, self.is_open = refresh, clear, is_open
        self.interval = interval
        self.timeout = timeout
        self.retry_interval = retry_interval
        self.max_age, self.clock = max_age, clock
        self.today = today or (lambda: datetime.now(ZoneInfo("Asia/Kolkata")).date())
        self.candidate_at = None
        self.candidate_expiry = None
        self.candidate_key = None
        self.attempt_count = self.success_count = self.failure_count = self.no_candidate_count = 0
        self.last_success = None
        self.next_delay = None
        self._step_lock = asyncio.Lock()
        self.task = None
        self.status = 'not_started'
        self.last_attempt = None
        self.last_error = None
        self.last_error_evidence = None
        self.last_no_candidate_reason = None
        self.last_observation = None

    def invalidate(self):
        self.candidate_at = self.candidate_expiry = self.candidate_key = None
        self.clear()

    def candidate_valid(self):
        return (self.candidate_at is not None and self.is_open()
                and 0 <= self.clock() - self.candidate_at < self.max_age
                and self.candidate_expiry >= self.today())

    async def step(self):
        async with self._step_lock:
            await self._step()

    async def _step(self):
        if not self.is_open():
            if self.status != 'market_closed':
                self.invalidate()
            self.status = 'market_closed'
            self.next_delay = 10
            return
        if self.candidate_at is not None and not self.candidate_valid():
            self.invalidate()
        self.attempt_count += 1
        self.status = 'refreshing'
        self.next_delay = None
        self.last_attempt = datetime.now(timezone.utc).isoformat()
        try:
            result = await asyncio.wait_for(self.refresh(), timeout=self.timeout)
            if not self.is_open():
                self.invalidate()
                self.status = 'market_closed'
            elif not self._accept(result):
                self.invalidate()
                self.status = 'no_candidate'
                self.no_candidate_count += 1
            else:
                self.status = 'candidate_observed'
                self.last_no_candidate_reason = None
                self.success_count += 1
                self.last_success = datetime.now(timezone.utc).isoformat()
            self.last_error = None
            self.last_error_evidence = None
            self.next_delay = 10 if self.status == 'market_closed' else self.interval
        except Exception as exc:
            self.invalidate()
            self.status = 'refresh_failed'
            self.last_error = type(exc).__name__
            self.last_error_evidence = safe_failure(exc)
            self.last_no_candidate_reason = None
            self.failure_count += 1
            # HTTP 429 and unknown failures retain normal cadence to avoid retry storms.
            self.next_delay = self.retry_interval if isinstance(exc, (TimeoutError, ConnectionError)) else self.interval
            detail = getattr(exc, 'detail', None)
            if isinstance(detail, dict) and detail.get('code') in ('UPSTREAM_COOLDOWN', 'UPSTREAM_RATE_LIMIT'):
                delay = detail.get('retry_after_seconds')
                if isinstance(delay, (int, float)) and 0 < delay < float('inf'):
                    self.next_delay = max(self.interval, delay + 2)

    def _accept(self, result):
        """Classify rejected observations without leaking broker payloads or secrets."""
        self.last_no_candidate_reason = None
        if not isinstance(result, dict):
            self.last_observation = {'result_type': type(result).__name__}
            self.last_no_candidate_reason = 'REFRESH_RESULT_NOT_OBJECT'
            return False
        subscription = result.get('option_subscription')
        if not isinstance(subscription, dict):
            subscription = {}
        key = subscription.get('instrument_key')
        raw_expiry = result.get('expiry')
        self.last_observation = {
            'candidate_side': result.get('candidate_side') if result.get('candidate_side') in ('CE', 'PE') else None,
            'strike_present': result.get('strike') is not None,
            'strike': result.get('strike'),
            'trend_context': {k: (result.get('parameters') or {}).get(k) for k in ('trend_5m','trend_15m')},
            'expiry_present': raw_expiry is not None,
            'contract_key_present': isinstance(key, str) and bool(key.strip()),
            'subscription_connection': subscription.get('connection') if isinstance(subscription.get('connection'), str) else None,
            'contract_resolution_error_type': result.get('option_subscription_error_type') if isinstance(result.get('option_subscription_error_type'), str) else None,
            'signal_blockers': [x for x in result.get('blockers', []) if isinstance(x, str)][:20] if isinstance(result.get('blockers'), list) else [],
        }
        try:
            expiry = date.fromisoformat(raw_expiry)
        except (TypeError, ValueError):
            self.last_no_candidate_reason = 'EXPIRY_MISSING_OR_INVALID'
            return False
        if expiry < self.today():
            self.last_no_candidate_reason = 'EXPIRY_IN_PAST'
            return False
        if not isinstance(key, str) or not key.startswith('NSE_FO|') or not key[7:].strip():
            if self.last_observation['contract_resolution_error_type']:
                self.last_no_candidate_reason = 'CONTRACT_RESOLUTION_ERROR'
            elif not self.last_observation['candidate_side'] or not self.last_observation['strike_present']:
                self.last_no_candidate_reason = 'DIRECTIONAL_CANDIDATE_MISSING'
            else:
                self.last_no_candidate_reason = 'CONTRACT_KEY_MISSING_OR_INVALID'
            return False
        self.candidate_at, self.candidate_expiry, self.candidate_key = self.clock(), expiry, key
        return True

    async def run(self):
        while True:
            await self.step()
            await asyncio.sleep(self.next_delay if self.is_open() else 10)

    async def start(self):
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self.run())

    async def stop(self):
        if self.task is not None:
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
            self.task = None
        self.invalidate()
        self.status = 'stopped'
        self.next_delay = None

    def snapshot(self):
        return {'candidate_fresh': self.candidate_valid(),
                'candidate_age_seconds': None if self.candidate_at is None else round(self.clock()-self.candidate_at, 3),
                'candidate_max_age_seconds': self.max_age,
                'status': self.status, 'last_attempt': self.last_attempt,
                'last_error_type': self.last_error, 'last_error_evidence': self.last_error_evidence, 'interval_seconds': self.interval,
                'attempt_count': self.attempt_count, 'success_count': self.success_count,
                'failure_count': self.failure_count, 'no_candidate_count': self.no_candidate_count,
                'last_successful_refresh': self.last_success, 'planned_delay_seconds': self.next_delay,
                'refresh_timeout_seconds': self.timeout,
                'last_no_candidate_reason': self.last_no_candidate_reason,
                'last_observation': self.last_observation,
                'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE'}
