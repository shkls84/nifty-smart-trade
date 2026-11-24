"""Read-only Upstox V3 option-contract full-mode subscription.

A broker-listed exact contract is required. Protobuf feed presence is not a
verified bid/ask snapshot. No orders, prices, or trade authorization emitted.
"""
import asyncio
import json
import os
import time
import uuid
from contextlib import suppress
from datetime import datetime, timezone

import httpx
import websockets
from upstox_stream import _fields, market_open
from option_depth_decoder import decode_option_top_book
from production_depth_guard_r1 import ProductionDepthGuard


def resolve_contract(rows, *, expiry, strike, side):
    """Resolve an unambiguous broker-listed FO instrument key; never synthesize one."""
    if side not in ('CE', 'PE') or not isinstance(rows, list):
        return None
    matches = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            same_strike = abs(float(row.get('strike_price')) - float(strike)) < 0.001
        except (TypeError, ValueError, OverflowError):
            continue
        if not same_strike or str(row.get('expiry') or row.get('expiry_date')) != str(expiry):
            continue
        if str(row.get('instrument_type') or row.get('option_type') or '').upper() != side:
            continue
        key = row.get('instrument_key')
        if isinstance(key, str) and key.startswith('NSE_FO|') and key[7:].strip() == key[7:] and key[7:]:
            matches.append(key)
    return matches[0] if len(matches) == 1 else None


def feed_contains_contract(payload, expected_key):
    """Inspect FeedResponse map keys without interpreting undocumented depth fields."""
    if not isinstance(payload, bytes) or not expected_key:
        return False
    for field, wire, entry in _fields(payload):
        if field != 2 or wire != 2:
            continue
        key = None
        feed_present = False
        for f, w, value in _fields(entry):
            if f == 1 and w == 2:
                key = value.decode('utf-8')
            elif f == 2 and w == 2 and value:
                feed_present = True
        if key == expected_key and feed_present:
            return True
    return False


class OptionSubscription:
    def __init__(self):
        self.production_guard = ProductionDepthGuard()
        self.key = None
        self.status = 'no_candidate'
        self.generation = 0
        self.received_at = None
        self.feed_received_at = None
        self.last_depth = None
        self.last_depth_generation = None
        self.last_error = None
        self.last_frame_status = None
        self.matching_frames = 0
        self.unrelated_frames = 0
        self.connection_started_monotonic = None
        self.last_matching_monotonic = None
        self.task = None
        self.recovery_count = 0
        self.last_recovery_reason = None

    def _clear_connection(self, reason):
        self.production_guard.invalidate()
        self.received_at = self.feed_received_at = self.last_depth = None
        self.last_depth_generation = None
        self.connection_started_monotonic = self.last_matching_monotonic = None
        self.status = 'disconnected'
        self.recovery_count += 1
        self.last_recovery_reason = reason

    def select(self, key):
        if key is not None and (not isinstance(key, str) or not key.startswith('NSE_FO|')
                                or not key[7:] or key[7:].strip() != key[7:]):
            raise ValueError('Broker-listed NSE_FO instrument key required')
        if key != self.key:
            self.production_guard.invalidate()
            self.key = key
            self.received_at = None
            self.feed_received_at = None
            self.last_depth = None
            self.last_depth_generation = None
            self.last_frame_status = None
            self.last_error = None  # Previous contract errors must not follow a new selection.
            self.matching_frames = 0
            self.unrelated_frames = 0
            self.connection_started_monotonic = None
            self.last_matching_monotonic = None
            self.generation += 1
            self.status = 'candidate_selected' if key else 'no_candidate'

    def snapshot(self):
        age = time.time() - self.received_at if self.received_at is not None else None
        feed_age = time.time() - self.feed_received_at if self.feed_received_at is not None else None
        # A market-close transition can occur between worker polling cycles.
        # Expose a separate fail-closed display gate; legacy raw observation
        # fields remain unchanged for diagnostics and existing clients.
        session_open = market_open()
        live = self.status == 'connected' and self.connection_started_monotonic is not None
        elapsed = max(0.0, time.monotonic() - (self.last_matching_monotonic if self.last_matching_monotonic is not None else self.connection_started_monotonic)) if live else None
        generation_matches = bool(self.last_depth is not None and self.last_depth_generation == self.generation and self.production_guard.subscribed and self.production_guard.generation == self.generation and self.production_guard.key == self.key)
        return {'depth_current_generation_matches': generation_matches,
                'websocket_receipt_at_utc': datetime.fromtimestamp(self.received_at, timezone.utc).isoformat() if generation_matches and self.received_at is not None else None,
                'websocket_receipt_age_seconds': round(age, 3) if generation_matches and age is not None else None,
                'recovery_build': 'R1-20261124-consolidated1',
                'recovery_count': self.recovery_count,
                'last_recovery_reason': self.last_recovery_reason,
                'instrument_key': self.key, 'subscription_mode': 'full' if self.key else None,
                'connection': self.status, 'connection_generation': self.generation,
                'feed_seen': feed_age is not None and 0 <= feed_age <= 10 and self.status == 'connected',
                'feed_age_seconds': round(feed_age, 2) if feed_age is not None else None,
                'depth_decoded': self.last_depth is not None and age is not None and 0 <= age <= 10 and self.status == 'connected',
                'observed_top_book': self.last_depth if age is not None and 0 <= age <= 10 and self.status == 'connected' else None,
                'market_session_open_at_snapshot': session_open,
                'depth_safe_to_display': bool(session_open and live and generation_matches and age is not None and 0 <= age <= 10),
                'exchange_bid_ask_timestamp_verified': False,
                'quote_verified': False, 'research_only': True, 'decision': 'NO_TRADE',
                'production_depth_guard': self.production_guard.snapshot(),
                'last_error_type': self.last_error,
                'last_frame_status': self.last_frame_status,
                'selected_contract_matching_frames': self.matching_frames,
                'unrelated_or_empty_frames': self.unrelated_frames,
                'seconds_since_selected_feed_or_connect': round(elapsed, 2) if elapsed is not None else None,
                'selected_feed_deadline_seconds_remaining': round(max(0.0, 30 - elapsed), 2) if elapsed is not None else None,
                'selected_feed_liveness_verified': bool(live and self.last_matching_monotonic is not None and elapsed is not None and elapsed <= 10)}

    def observe_frame(self, raw, *, expected_key, generation, now=None):
        """Consume one binary frame only for the current connection and contract.

        An unrelated instrument frame is not evidence that the selected book is
        stale; a malformed matching frame invalidates the previous book.  No
        observation authorizes a trade or verifies an exchange timestamp.
        """
        if (self.key != expected_key or self.generation != generation
                or self.status != 'connected'):
            return False
        if not isinstance(raw, bytes):
            self.last_frame_status = 'NON_BINARY_FRAME_IGNORED'
            return False
        try:
            matching = feed_contains_contract(raw, expected_key)
        except (ValueError, UnicodeError, OverflowError):
            self.last_frame_status = 'MALFORMED_PROTOBUF'
            self.received_at = None
            self.last_depth = None
            self.last_depth_generation = None
            self.production_guard.invalidate()
            return False
        if not matching:
            self.unrelated_frames += 1
            self.last_frame_status = 'UNRELATED_OR_EMPTY_FEED'
            return False
        observed = time.time() if now is None else now
        self.feed_received_at = observed
        self.matching_frames += 1
        self.last_matching_monotonic = time.monotonic()
        try:
            depth = decode_option_top_book(raw, expected_key)
        except (ValueError, UnicodeError, OverflowError):
            depth = None
        if depth is None:
            self.production_guard.invalidate()
            self.last_depth = None
            self.last_depth_generation = None
            self.received_at = None
            self.last_frame_status = 'MATCHING_FEED_DEPTH_UNDECODABLE'
            return True
        # Depth decoder's bid/ask are observations, never exchange-certified quotes.
        bid = depth.get('bid') if isinstance(depth, dict) else None
        ask = depth.get('ask') if isinstance(depth, dict) else None
        if not self.production_guard.observe(key=expected_key, generation=generation, bid=bid, ask=ask):
            self.last_depth = None
            self.last_depth_generation = None
            self.received_at = None
            self.last_frame_status = 'PRODUCTION_DEPTH_GUARD_REJECTED'
            return True
        self.last_depth = depth
        self.last_depth_generation = generation
        self.received_at = observed
        self.last_frame_status = 'MATCHING_FEED_DEPTH_DECODED_UNVERIFIED'
        return True

    async def run(self):
        backoff = 2
        while True:
            if not self.key or not market_open():
                self.production_guard.invalidate()
                self.status = 'market_closed' if self.key else 'no_candidate'
                self.feed_received_at = None
                self.received_at = None
                self.last_depth = None
                self.last_depth_generation = None
                await asyncio.sleep(2)
                continue
            token = os.getenv('UPSTOX_ACCESS_TOKEN', '').strip()
            if not token:
                self.production_guard.invalidate()
                self.status = 'token_missing'
                self.feed_received_at = None
                self.received_at = None
                self.last_depth = None
                self.last_depth_generation = None
                await asyncio.sleep(15)
                continue
            key = self.key
            self.generation += 1
            self.production_guard.invalidate()
            connection_generation = self.generation
            self.received_at = None
            self.feed_received_at = None
            self.last_depth = None
            self.last_depth_generation = None
            self.last_frame_status = None
            self.matching_frames = 0
            self.unrelated_frames = 0
            self.connection_started_monotonic = None
            self.last_matching_monotonic = None
            try:
                self.status = 'connecting'
                async with httpx.AsyncClient(timeout=15) as client:
                    response = await client.get('https://api.upstox.com/v3/feed/market-data-feed/authorize',
                        headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
                    response.raise_for_status()
                    uri = response.json()['data']['authorized_redirect_uri']
                if not isinstance(uri, str) or not uri.startswith('wss://'):
                    raise ValueError('Invalid WebSocket authorization URL')
                # Candidate may change while broker authorization is in flight.
                # Never subscribe an obsolete key after the selection generation changes.
                if self.key != key or self.generation != connection_generation:
                    continue
                async with websockets.connect(uri, open_timeout=15, ping_interval=20,
                        ping_timeout=20, max_size=2_000_000) as ws:
                    if self.key != key or self.generation != connection_generation:
                        continue
                    await ws.send(json.dumps({'guid': str(uuid.uuid4()), 'method': 'sub',
                        'data': {'mode': 'full', 'instrumentKeys': [key]}}).encode())
                    if self.key != key or self.generation != connection_generation:
                        continue
                    if not self.production_guard.subscribe(key, connection_generation):
                        raise ValueError('Production depth guard refused subscription identity')
                    self.status = 'connected'
                    self.connection_started_monotonic = time.monotonic()
                    self.last_error = None
                    backoff = 2
                    last_matching_monotonic = self.connection_started_monotonic
                    while self.key == key and self.generation == connection_generation and market_open():
                        # Receive activity from OTHER contracts must not keep a dead
                        # selected-contract subscription alive indefinitely.
                        # Use monotonic time, not the wall clock, for liveness.
                        elapsed = max(0.0, time.monotonic() - last_matching_monotonic)
                        if elapsed >= 30:
                            self.last_error = 'SelectedContractFeedTimeout'
                            self.last_frame_status = 'SELECTED_CONTRACT_FEED_TIMEOUT'
                            self._clear_connection('SelectedContractFeedTimeout')
                            break
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=min(10, max(0.001, 30 - elapsed)))
                        except asyncio.TimeoutError:
                            if self.key != key or self.generation != connection_generation:
                                break
                            self._clear_connection('WebSocketReceiveTimeout')
                            self.production_guard.invalidate()
                            self.received_at = None
                            self.last_depth = None
                            self.last_depth_generation = None
                            self.feed_received_at = None
                            self.last_frame_status = 'WEBSOCKET_RECEIVE_TIMEOUT'
                            # The guard was invalidated; never keep reading on
                            # this connection without a fresh subscription identity.
                            self.last_error = 'WebSocketReceiveTimeout'
                            break  # Re-authorize and reconnect immediately.
                        # Unrelated frames or malformed payloads are not liveness
                        # evidence for the selected option contract.  Do not reset
                        # the timeout budget unless its own feed is observed.
                        if self.key != key or self.generation != connection_generation:
                            break
                        if not market_open():
                            self._clear_connection('MarketClosed')
                            break
                        matched = self.observe_frame(raw, expected_key=key, generation=connection_generation)
                        if not self.production_guard.snapshot()['subscribed']:
                            # A malformed matching frame invalidates the guard.
                            # Do not remain connected with an invalidated guard.
                            self.last_error = 'DepthGuardInvalidated'
                            self._clear_connection('DepthGuardInvalidated')
                            break
                        if matched:
                            last_matching_monotonic = self.last_matching_monotonic
            except asyncio.CancelledError:
                if self.key == key and self.generation == connection_generation:
                    self._clear_connection('WorkerCancelled')
                raise
            except Exception as exc:
                if self.key == key and self.generation == connection_generation:
                    self.last_error = type(exc).__name__
            # An obsolete worker must not clear the new selection diagnostics.
            if self.key != key or self.generation != connection_generation:
                continue
            self.production_guard.invalidate()
            self.received_at = None
            self.feed_received_at = None
            self.last_depth = None
            self.last_depth_generation = None
            self.connection_started_monotonic = None
            self.last_matching_monotonic = None
            # A newer selection owns the status; the obsolete socket must not overwrite it.
            if self.key == key and self.generation == connection_generation:
                self.status = 'disconnected'
            self.last_frame_status = None
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)

    async def start(self):
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self.run())

    async def stop(self):
        if self.task:
            self._clear_connection('WorkerStopped')
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
            self.task = None

option_subscription = OptionSubscription()
