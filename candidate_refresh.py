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
    def __init__(self, refresh, clear, is_open=eligible, interval=60):
        self.refresh, self.clear, self.is_open = refresh, clear, is_open
        self.interval = interval
        self.task = None
        self.status = 'not_started'
        self.last_attempt = None
        self.last_error = None

    async def step(self):
        if not self.is_open():
            if self.status != 'market_closed':
                self.clear()
            self.status = 'market_closed'
            return
        self.last_attempt = datetime.now(timezone.utc).isoformat()
        try:
            result = await asyncio.wait_for(self.refresh(), timeout=45)
            if not self.is_open():
                self.clear()
                self.status = 'market_closed'
            elif not result.get('option_subscription', {}).get('instrument_key'):
                self.clear()
                self.status = 'no_candidate'
            else:
                self.status = 'candidate_observed'
            self.last_error = None
        except Exception as exc:
            self.clear()
            self.status = 'refresh_failed'
            self.last_error = type(exc).__name__

    async def run(self):
        while True:
            await self.step()
            await asyncio.sleep(self.interval if self.is_open() else 10)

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

    def snapshot(self):
        return {'status': self.status, 'last_attempt': self.last_attempt,
                'last_error_type': self.last_error, 'interval_seconds': self.interval,
                'research_only': True, 'automatic_trading': False, 'decision': 'NO_TRADE'}
