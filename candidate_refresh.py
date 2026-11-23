"""Scheduled research candidate refresh; never authorizes orders."""
import asyncio
import time
from contextlib import suppress
from datetime import datetime, timezone, date
from zoneinfo import ZoneInfo
from nse_calendar_2026 import session_status
from upstox_stream import market_open


def eligible():
    day = datetime.now(ZoneInfo('Asia/Kolkata')).date()
    return day.year == 2026 and market_open() and session_status(day)['status'] != 'VERIFIED_HOLIDAY'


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
                self.success_count += 1
                self.last_success = datetime.now(timezone.utc).isoformat()
            self.last_error = None
            self.next_delay = 10 if self.status == 'market_closed' else self.interval
        except Exception as exc:
            self.invalidate()
            self.status = 'refresh_failed'
            self.last_error = type(exc).__name__
            self.failure_count += 1
            # HTTP 429 and unknown failures retain normal cadence to avoid retry storms.
            self.next_delay = self.retry_interval if isinstance(exc, (TimeoutError, ConnectionError)) else self.interval

    def _accept(self, result):
        key = result.get("option_subscription", {}).get("instrument_key")
        try:
            expiry = date.fromisoformat(result.get("expiry", ""))
        except (TypeError, ValueError):
            return False
        if not isinstance(key, str) or not key.startswith("NSE_FO|") or not key[7:].strip() or expiry < self.today():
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
                'candidate_instrument_key': self.candidate_key,
                'candidate_expiry': self.candidate_expiry.isoformat() if self.candidate_expiry else None,
                'candidate_age_seconds': None if self.candidate_at is None else round(self.clock()-self.candidate_at, 3),
                'candidate_max_age_seconds': self.max_age,
                'status': self.status, 'last_attempt': self.last_attempt,
                'last_error_type': self.last_error, 'interval_seconds': self.interval,
                'attempt_count': self.attempt_count, 'success_count': self.success_count,
                'failure_count': self.failure_count, 'no_candidate_count': self.no_candidate_count,
                'last_successful_refresh': self.last_success, 'planned_delay_seconds': self.next_delay,
                'refresh_timeout_seconds': self.timeout, 'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE'}
