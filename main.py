
"""NIFTY Smart Trade research API. No trade execution."""

import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from indicators import analyze
from upstox import get_json
from live_quotes import router as live_router
from upstox_stream import router as stream_router, start_stream, stop_stream
from tick_candles import router as tick_candle_router
from early_monitor import router as early_router
from candle_quality import router as quality_router
from mtf_engine import build_timeframes
from history_backfill import backfill


app = FastAPI(
    title="NIFTY Smart Trade",
    version="0.3.10.2",
)

app.include_router(live_router)
app.include_router(stream_router)
app.include_router(tick_candle_router)
app.include_router(early_router)
app.include_router(quality_router)


@app.on_event("startup")
async def on_startup():
    await start_stream()


@app.on_event("shutdown")
async def on_shutdown():
    await stop_stream()


KEY = "NSE_INDEX|Nifty 50"


@app.get("/", response_class=HTMLResponse)
def home():
    return (
        Path(__file__)
        .with_name("dashboard.html")
        .read_text(encoding="utf-8")
    )


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": "0.3.10.2",
        "project": "NIFTY Smart Trade",
        "mode": "research_only",
        "token_configured": bool(
            os.getenv("UPSTOX_ACCESS_TOKEN", "").strip()
        ),
        "automatic_trading": False,

        # FIX: Some router objects do not have a .path attribute.
        "diagnostics_route_registered": any(
            getattr(r, "path", None) == "/api/upstox-cache-status"
            for r in app.routes
        ),

        "openapi_version_matches": app.version == "0.3.10.2",
        "live_quote_mode": "WebSocket V3 bridge + REST fallback",
    }


@app.get("/api/upstox-cache-status")
def upstox_cache_status():
    from upstox import cache_diagnostics
    return cache_diagnostics()


@app.get("/api/instruments/config")
def instrument_config():
    return {
        "nifty_instrument_key": os.getenv(
            "NIFTY_INSTRUMENT_KEY", KEY
        )
    }


def parse_candles(data):
    result = []

    for x in data.get("data", {}).get("candles", []):
        if len(x) < 5:
            continue

        try:
            o, h, l, c = map(float, x[1:5])
        except (ValueError, TypeError):
            continue

        if (
            h < max(o, c)
            or l > min(o, c)
            or h <= 0
            or l <= 0
        ):
            continue

        result.append({
            "timestamp": x[0],
            "open": o,
            "high": h,
            "low": l,
            "close": c,
            "volume": x[5] if len(x) > 5 else None,
        })

    result.sort(key=lambda x: x["timestamp"])
    return result


def completed_candles(candles, interval):
    now = datetime.now(timezone.utc)
    result = []

    for candle in candles:
        try:
            ts = datetime.fromisoformat(
                candle["timestamp"].replace("Z", "+00:00")
            )

            if (
                ts.tzinfo
                and ts.astimezone(timezone.utc)
                + timedelta(minutes=interval) <= now
            ):
                result.append(candle)

        except (ValueError, TypeError, KeyError):
            continue

    return result


async def fetch_candles(interval, trading_date=None):
    if interval not in (1, 3, 5, 10, 15, 30):
        raise HTTPException(
            400, "Unsupported interval"
        )

    key = os.getenv("NIFTY_INSTRUMENT_KEY", KEY)
    encoded = quote(key, safe="")

    if trading_date:
        d = trading_date.isoformat()
        path = (
            f"/v3/historical-candle/{encoded}"
            f"/minutes/{interval}/{d}/{d}"
        )
    else:
        path = (
            f"/v3/historical-candle/intraday/"
            f"{encoded}/minutes/{interval}"
        )

    payload = await get_json(path)

    return {
        "instrument_key": key,
        "interval": interval,
        "trading_date": (
            str(trading_date) if trading_date else None
        ),
        "candles": parse_candles(payload),
        "source": (
            "historical" if trading_date else "intraday"
        ),
    }


@app.get("/api/candles")
async def candles(
    interval: int = Query(5),
    trading_date: date | None = None,
):
    return await fetch_candles(
        interval, trading_date
    )


@app.get("/api/analysis")
async def analysis(
    interval: int = Query(5),
    trading_date: date | None = None,
):
    payload = await fetch_candles(
        interval, trading_date
    )

    bars = completed_candles(
        payload["candles"], interval
    )

    return {
        "interval_minutes": interval,
        "source": payload["source"],
        "last_candle_time": (
            bars[-1]["timestamp"] if bars else None
        ),
        **analyze(bars),
    }


@app.get("/api/overview")
async def overview(
    trading_date: date | None = None,
):
    out = {}

    for interval in (5, 15):
        payload = await fetch_candles(
            interval, trading_date
        )

        bars = completed_candles(
            payload["candles"], interval
        )

        out[str(interval)] = {
            "candles": bars[-120:],
            "analysis": analyze(bars),
        }

    return {
        "mode": "research_only",
        "decision": "NO_TRADE",
        "trading_ready": False,
        "source": (
            "historical"
            if trading_date
            else "intraday"
        ),
        "trading_date": (
            str(trading_date) if trading_date else None
        ),
        "timeframes": out,
    }


@app.get("/api/mtf-observation")
async def mtf_observation():
    payload = await fetch_candles(1)
    result = build_timeframes(
        payload["candles"]
    )

    return {
        "instrument_key": payload["instrument_key"],
        **result,
    }


@app.get("/api/intelligence-observation")
async def intelligence_observation():
    from intelligence import inspect

    payload = await fetch_candles(1)
    result = inspect(payload["candles"])

    result["instrument_key"] = (
        payload["instrument_key"]
    )

    return result


@app.get("/api/mtf-summary")
async def mtf_summary():
    """
    Compact, read-only diagnostic.
    Does not authorize a trading signal.
    """
    payload = await fetch_candles(1)

    result = build_timeframes(
        payload["candles"]
    )

    return summarize_mtf(
        result,
        payload["instrument_key"],
    )


def summarize_mtf(result, instrument_key):
    summary = {}

    for period in ("1", "5", "15"):
        entry = result["timeframes"][period]
        bars = entry["candles"]

        last = (
            bars[-1]["timestamp"]
            if bars
            else None
        )

        # Freshness measured against the
        # latest closed candle's END.
        age = None

        if last:
            end = datetime.fromisoformat(
                last.replace("Z", "+00:00")
            )

            age = max(
                0,
                int(
                    (
                        datetime.now(timezone.utc) - end
                    ).total_seconds()
                    - int(period) * 60
                ),
            )

        summary[period] = {
            "complete_count": entry[
                "complete_count"
            ],
            "incomplete_groups_excluded": entry[
                "incomplete_groups_excluded"
            ],
            "last_closed": last,
            "age_seconds": age,
            "trend_observation": entry[
                "trend_observation"
            ],
            "analysis": entry["analysis"],
            "indicator_ready": {
                key: (
                    entry["analysis"].get(key)
                    is not None
                )
                for key in (
                    "ema9",
                    "ema21",
                    "ema50",
                    "rsi14",
                    "macd_line",
                    "macd_signal",
                    "macd_histogram",
                    "atr14",
                )
            },
        }

    return {
        "instrument_key": instrument_key,
        "timeframes": summary,
        "quality": result["quality"],
        "source": result["source"],
        "independently_reconciled": False,
        "persistence_enabled": False,
        "research_only": True,
        "decision": "NO_TRADE",
        "signal_enabled": False,
    }


@app.get("/api/history-readiness")
async def history_readiness(
    previous_sessions: int = Query(
        4, ge=1, le=5
    ),
):
    """
    Bounded historical backfill diagnostic.
    May require Upstox historical permissions.
    """
    result = await backfill(
        fetch_candles,
        previous=previous_sessions,
    )

    return {
        "instrument_key": result[
            "instrument_key"
        ],
        "sessions": result["sessions"],
        "history_sessions_complete": result[
            "history_sessions_complete"
        ],
        "history_sessions_requested": result[
            "history_sessions_requested"
        ],
        "verified_closed_dates_skipped": result[
            "verified_closed_dates_skipped"
        ],
        "backfill_complete": result[
            "backfill_complete"
        ],
        "timeframes": {
            period: {
                "complete_count": entry[
                    "complete_count"
                ],
                "last_closed": (
                    entry["candles"][-1]["timestamp"]
                    if entry["candles"]
                    else None
                ),
                "trend_observation": entry[
                    "trend_observation"
                ],
                "analysis": entry["analysis"],
                "indicator_ready": entry[
                    "indicator_ready"
                ],
            }
            for period, entry
            in result["timeframes"].items()
        },
        "quality": result["quality"],
        "persistence_enabled": result[
            "persistence_enabled"
        ],
        "persistence_mode": result[
            "persistence_mode"
        ],
        "persistence_durable": result[
            "persistence_durable"
        ],
        "independently_reconciled": False,
        "research_only": True,
        "decision": "NO_TRADE",
        "signal_enabled": False,
    }


@app.get("/api/option-chain")
async def option_chain(
    expiry_date: date,
):
    return await get_json(
        "/v2/option/chain",
        {
            "instrument_key": os.getenv(
                "NIFTY_INSTRUMENT_KEY", KEY
            ),
            "expiry_date": (
                expiry_date.isoformat()
            ),
        },
    )


def summarize_chain(rows):
    if not isinstance(rows, list):
        raise HTTPException(
            502,
            "Unexpected Upstox option-chain format",
        )

    if not rows:
        return {
            "contracts": 0,
            "spot": None,
            "atm_strike": None,
            "atm": [],
            "total_call_oi": 0,
            "total_put_oi": 0,
            "aggregate_pcr": None,
            "warnings": [
                "Empty option chain"
            ],
        }

    spot = next(
        (
            r.get("underlying_spot_price")
            for r in rows
            if (
                isinstance(r, dict)
                and isinstance(
                    r.get("underlying_spot_price"),
                    (int, float),
                )
                and r["underlying_spot_price"] > 0
            )
        ),
        None,
    )

    eligible = [
        r
        for r in rows
        if (
            isinstance(r, dict)
            and isinstance(
                r.get("strike_price"),
                (int, float),
            )
        )
    ]

    if not eligible:
        raise HTTPException(
            502,
            "No valid strikes in option chain",
        )

    nearest = (
        min(
            eligible,
            key=lambda r: abs(
                r["strike_price"] - spot
            ),
        )
        if spot is not None
        else None
    )

    near = (
        sorted(
            eligible,
            key=lambda r: abs(
                r["strike_price"] - spot
            ),
        )[:7]
        if spot is not None
        else []
    )

    def side(row, key):
        d = row.get(key) or {}
        md = d.get("market_data") or {}
        gr = d.get("option_greeks") or {}

        bid = md.get("bid_price")
        ask = md.get("ask_price")
        vol = md.get("volume")
        oi = md.get("oi")

        spread = (
            (ask - bid) / ((ask + bid) / 2) * 100
            if (
                isinstance(bid, (int, float))
                and isinstance(ask, (int, float))
                and ask > 0
                and bid > 0
                and ask >= bid
            )
            else None
        )

        flags = []

        if (
            not isinstance(bid, (int, float))
            or not isinstance(ask, (int, float))
            or bid <= 0
            or ask <= 0
            or ask < bid
        ):
            flags.append("INVALID_QUOTE")

        if (
            not isinstance(vol, (int, float))
            or vol <= 0
        ):
            flags.append("NO_VOLUME")

        if (
            spread is not None
            and spread > 3
        ):
            flags.append("WIDE_SPREAD")

        return {
            "bid": bid,
            "ask": ask,
            "ltp": md.get("ltp"),
            "volume": vol,
            "oi": oi,
            "iv": gr.get("iv"),
            "delta": gr.get("delta"),
            "spread_pct": (
                round(spread, 2)
                if spread is not None
                else None
            ),
            "flags": flags,
        }

    call_oi = sum(
        max(
            0,
            (
                (r.get("call_options") or {})
                .get("market_data", {})
                .get("oi") or 0
            ),
        )
        for r in eligible
    )

    put_oi = sum(
        max(
            0,
            (
                (r.get("put_options") or {})
                .get("market_data", {})
                .get("oi") or 0
            ),
        )
        for r in eligible
    )

    return {
        "contracts": len(eligible),
        "spot": spot,
        "atm_strike": (
            nearest["strike_price"]
            if nearest
            else None
        ),
        "atm": [
            {
                "strike": r["strike_price"],
                "call": side(r, "call_options"),
                "put": side(r, "put_options"),
            }
            for r in sorted(
                near,
                key=lambda x: x["strike_price"],
            )
        ],
        "total_call_oi": call_oi,
        "total_put_oi": put_oi,
        "aggregate_pcr": (
            round(put_oi / call_oi, 3)
            if call_oi > 0
            else None
        ),
        "warnings": [
            "Quotes may be stale outside trading hours",
            "Aggregate PCR is not a directional signal",
        ],
    }


@app.get("/api/option-diagnostics")
async def option_diagnostics(
    expiry_date: date,
):
    payload = await option_chain(
        expiry_date
    )

    return {
        "expiry_date": expiry_date.isoformat(),
        "mode": "research_only",
        "decision": "NO_TRADE",
        **summarize_chain(
            payload.get("data")
        ),
    }
