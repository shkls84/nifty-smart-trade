"""Upstox V3 LTPC websocket bridge. Read-only; never places orders.

Decodes only the protobuf fields needed for NIFTY LTPC. The official V3
schema is the source of field numbers; unknown fields are safely skipped.
"""
import asyncio
import json
import logging
import os
import time
import uuid
from contextlib import suppress
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import httpx
import websockets
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

log = logging.getLogger(__name__)
router = APIRouter()
IST = ZoneInfo('Asia/Kolkata')
KEY = 'NSE_INDEX|Nifty 50'


def _varint(b, p):
    n = 0
    for shift in range(0, 70, 7):
        if p >= len(b): raise ValueError('Truncated protobuf varint')
        x = b[p]; p += 1; n |= (x & 127) << shift
        if not x & 128: return n, p
    raise ValueError('Invalid protobuf varint')


def _fields(b):
    p = 0
    while p < len(b):
        tag, p = _varint(b, p); field, wire = tag >> 3, tag & 7
        if field == 0: raise ValueError('Invalid protobuf field')
        if wire == 0: value, p = _varint(b, p)
        elif wire == 1:
            if p + 8 > len(b): raise ValueError('Truncated fixed64')
            value = b[p:p+8]; p += 8
        elif wire == 2:
            length, p = _varint(b, p)
            if length > len(b) - p: raise ValueError('Truncated message')
            value = b[p:p+length]; p += length
        elif wire == 5:
            if p + 4 > len(b): raise ValueError('Truncated fixed32')
            value = b[p:p+4]; p += 4
        else: raise ValueError('Unsupported protobuf wire type')
        yield field, wire, value


def decode_ltpc(payload, instrument):
    """FeedResponse.feeds=2 map<string,Feed>; Feed.ltpc=1 or fullFeed=2."""
    import struct
    def get_ltpc(buf):
        values = {}
        for field, wire, value in _fields(buf):
            if field == 1 and wire == 1: values['ltp'] = struct.unpack('<d', value)[0]
            if field == 2 and wire == 0: values['ltt_ms'] = value
        return values if values.get('ltp', 0) > 0 else None
    for field, wire, entry in _fields(payload):
        if field != 2 or wire != 2: continue
        key = None; feed = None
        for f, w, val in _fields(entry):
            if f == 1 and w == 2: key = val.decode('utf-8')
            elif f == 2 and w == 2: feed = val
        if key != instrument or feed is None: continue
        for f, w, val in _fields(feed):
            if w != 2: continue
            if f == 1:
                result = get_ltpc(val)
                if result: return result
            elif f == 2:  # FullFeed.indexFF=2 -> IndexFullFeed.ltpc=1
                for f2, w2, full in _fields(val):
                    if f2 in (1, 2) and w2 == 2:
                        for f3, w3, inner in _fields(full):
                            if f3 == 1 and w3 == 2:
                                result = get_ltpc(inner)
                                if result: return result
    return None


def market_open():
    from readiness_r1 import regular_session_open
    return regular_session_open(datetime.now(IST))


class Stream:
    def __init__(self):
        self.status = 'waiting'
        self.last_tick = None
        self.last_received = 0.0
        self.last_error = None
        self.clients = set()
        self.task = None

    def snapshot(self):
        age = round(time.time() - self.last_received, 1) if self.last_received else None
        live = self.status == 'connected' and market_open() and age is not None and age <= 10
        return {'type': 'stream_status', 'connection': self.status if market_open() else 'market_closed', 'live': live,
                'age_seconds': age, 'last_tick': self.last_tick if live else None,
                'research_only': True, 'decision': 'NO_TRADE'}

    async def broadcast(self, data):
        for client in list(self.clients):
            try: await asyncio.wait_for(client.send_json(data), timeout=2)
            except Exception: self.clients.discard(client)

    async def run(self):
        backoff = 2
        while True:
            if not market_open():
                self.status = 'market_closed'
                await asyncio.sleep(15)
                continue
            token = os.getenv('UPSTOX_ACCESS_TOKEN', '').strip()
            if not token:
                self.status = 'token_missing'
                await asyncio.sleep(20)
                continue
            try:
                self.status = 'connecting'
                async with httpx.AsyncClient(timeout=15) as client:
                    resp = await client.get('https://api.upstox.com/v3/feed/market-data-feed/authorize',
                                            headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
                    resp.raise_for_status()
                    uri = resp.json()['data']['authorized_redirect_uri']
                if not uri.startswith('wss://'): raise ValueError('Invalid WebSocket authorization URL')
                async with websockets.connect(uri, open_timeout=15, ping_interval=20, ping_timeout=20,
                                              max_size=2_000_000) as ws:
                    key = os.getenv('NIFTY_INSTRUMENT_KEY', KEY)
                    request = {'guid': str(uuid.uuid4()), 'method': 'sub',
                               'data': {'mode': 'ltpc', 'instrumentKeys': [key]}}
                    await ws.send(json.dumps(request).encode('utf-8'))
                    self.status = 'connected'; self.last_error = None; backoff = 2
                    await self.broadcast(self.snapshot())
                    async for raw in ws:
                        if not market_open(): break
                        if not isinstance(raw, bytes): continue
                        tick = decode_ltpc(raw, key)
                        if not tick: continue
                        ltt = tick.get('ltt_ms')
                        # A connection can send an old snapshot. Never label it live.
                        if not isinstance(ltt, int) or abs(time.time() - ltt/1000) > 15: continue
                        self.last_received = time.time()
                        self.last_tick = {'type': 'tick', 'instrument_key': key, 'ltp': tick['ltp'],
                                          'market_time_ms': ltt, 'received_at_utc': datetime.now(timezone.utc).isoformat(),
                                          'research_only': True, 'decision': 'NO_TRADE'}
                        from tick_candles import ingest
                        ingest(self.last_tick)
                        await self.broadcast(self.last_tick)
            except asyncio.CancelledError: raise
            except Exception as exc:
                self.last_error = type(exc).__name__
                log.warning('Upstox market feed disconnected: %s', self.last_error)
            self.status = 'disconnected'
            await self.broadcast(self.snapshot())
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)

stream = Stream()

@router.get('/api/stream-status')
async def stream_status():
    return stream.snapshot()

@router.websocket('/ws/live')
async def browser_stream(ws: WebSocket):
    await ws.accept()
    stream.clients.add(ws)
    try:
        await ws.send_json(stream.snapshot())
        while True:
            # Heartbeat for stale-data detection, even when no ticks arrive.
            await asyncio.sleep(3)
            await ws.send_json(stream.snapshot())
    except (WebSocketDisconnect, RuntimeError, OSError):
        pass
    finally:
        stream.clients.discard(ws)

async def start_stream():
    if stream.task is None or stream.task.done(): stream.task = asyncio.create_task(stream.run())

async def stop_stream():
    if stream.task:
        stream.task.cancel()
        with suppress(asyncio.CancelledError): await stream.task
        stream.task = None
