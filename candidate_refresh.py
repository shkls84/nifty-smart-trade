"""Scheduled research candidate refresh; never authorizes orders."""
import asyncio
from contextlib import suppress
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from nse_calendar_2026 import session_status
from upstox_stream import market_open


def eligible():
    day = datetime.now(ZoneInfo('Asia/Kolkata')).date()
    return day.year == 2026 and market_open() and session_status(day)['status'] != 'VERIFIED_HOLIDAY'


class CandidateRefresh:
    def __init__(self, refresh, clear, is_open=eligible, interval=60, timeout=45, retry_interval=15):
        self.refresh, self.clear, self.is_open = refresh, clear, is_open
        self.interval = interval
        self.timeout = timeout
        self.retry_interval = retry_interval
        self.attempt_count = self.success_count = self.failure_count = self.no_candidate_count = 0
        self.last_success = None
        self.next_delay = None
        self._step_lock = asyncio.Lock()
        self.task = None
        self.status = 'not_started'
        self.last_attempt = None
        self.last_error = None

    async def step(self):
        async with self._step_lock:
            await self._step()

    async def _step(self):
        if not self.is_open():
            if self.status != 'market_closed':
                self.clear()
            self.status = 'market_closed'
            self.next_delay = 10
            return
        self.attempt_count += 1
        self.status = 'refreshing'
        self.next_delay = None
        self.last_attempt = datetime.now(timezone.utc).isoformat()
        try:
            result = await asyncio.wait_for(self.refresh(), timeout=self.timeout)
            if not self.is_open():
                self.clear()
                self.status = 'market_closed'
            elif not result.get('option_subscription', {}).get('instrument_key'):
                self.clear()
                self.status = 'no_candidate'
                self.no_candidate_count += 1
            else:
                self.status = 'candidate_observed'
                self.success_count += 1
                self.last_success = datetime.now(timezone.utc).isoformat()
            self.last_error = None
            self.next_delay = 10 if self.status == 'market_closed' else self.interval
        except Exception as exc:
            self.clear()
            self.status = 'refresh_failed'
            self.last_error = type(exc).__name__
            self.failure_count += 1
            # HTTP 429 and unknown failures retain normal cadence to avoid retry storms.
            self.next_delay = self.retry_interval if isinstance(exc, (TimeoutError, ConnectionError)) else self.interval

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
        self.clear()
        self.status = 'stopped'
        self.next_delay = None

    def snapshot(self):
        return {'status': self.status, 'last_attempt': self.last_attempt,
                'last_error_type': self.last_error, 'interval_seconds': self.interval,
                'attempt_count': self.attempt_count, 'success_count': self.success_count,
                'failure_count': self.failure_count, 'no_candidate_count': self.no_candidate_count,
                'last_successful_refresh': self.last_success, 'planned_delay_seconds': self.next_delay,
                'refresh_timeout_seconds': self.timeout, 'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE'}
