
"""NIFTY Smart Trade Phase 1 - Research-only API.

Manual trading research. No automatic orders.
"""

import os
from datetime import date
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from indicators import analyze
from upstox import get_json


app = FastAPI(
    title="NIFTY Smart Trade",
    version="0.1.1",
    description="NIFTY options analysis - manual trading only"
)


@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta name="viewport"
              content="width=device-width, initial-scale=1">
        <title>NIFTY Smart Trade</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                background: #101820;
                color: white;
                padding: 25px;
                max-width: 750px;
                margin: auto;
            }
            h1 { color: #e5bb54; }
            .card {
                background: #1d2935;
                padding: 22px;
                border-radius: 12px;
                margin-top: 20px;
            }
            a { color: #e5bb54; }
        </style>
    </head>
    <body>
        <h1>NIFTY Smart Trade</h1>
        <div class="card">
            <h2>Phase 1 - v0.1.1</h2>
            <p>Advanced NIFTY analysis development</p>
            <p>Mode: Research Only</p>
            <p>No automatic order execution.</p>
            <p><a href="/health">Health Check</a></p>
            <p><a href="/docs">API Documentation</a></p>
        </div>
    </body>
    </html>
    """


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": "0.1.1",
        "project": "NIFTY Smart Trade",
        "mode": "research_only",
        "token_configured": bool(
            os.getenv("UPSTOX_ACCESS_TOKEN", "").strip()
        ),
        "automatic_trading": False
    }


@app.get("/api/instruments/config")
def instrument_config():
    return {
        "nifty_instrument_key": os.getenv(
            "NIFTY_INSTRUMENT_KEY",
            "NSE_INDEX|Nifty 50"
        ),
        "note": "Verify instrument key with Upstox."
    }


@app.get("/api/candles")
async def candles(
    unit: str = Query(
        "minutes",
        pattern="^(minutes|hours|days)$"
    ),
    interval: int = Query(5, ge=1, le=300)
):
    if unit == "minutes" and interval not in (
        1, 3, 5, 10, 15, 30
    ):
        raise HTTPException(
            status_code=400,
            detail="Unsupported minute interval"
        )

    if unit in ("hours", "days") and interval != 1:
        raise HTTPException(
            status_code=400,
            detail="Only interval 1 supported for this unit"
        )

    key = os.getenv(
        "NIFTY_INSTRUMENT_KEY",
        "NSE_INDEX|Nifty 50"
    )

    encoded_key = quote(key, safe="")

    path = (
        f"/v3/historical-candle/intraday/"
        f"{encoded_key}/{unit}/{interval}"
    )

    data = await get_json(path)

    raw = data.get("data", {}).get("candles", [])

    parsed = []

    for x in raw:
        if len(x) < 5:
            continue

        parsed.append({
            "timestamp": x[0],
            "open": x[1],
            "high": x[2],
            "low": x[3],
            "close": x[4],
            "volume": x[5] if len(x) > 5 else None
        })

    parsed.sort(key=lambda x: x["timestamp"])

    return {
        "instrument_key": key,
        "unit": unit,
        "interval": interval,
        "candles": parsed,
        "note": (
            "Latest candle may be incomplete. "
            "Do not assume it has closed."
        )
    }


@app.get("/api/analysis")
async def analysis(
    interval: int = Query(5, ge=1, le=15)
):
    if interval not in (5, 15):
        raise HTTPException(
            status_code=400,
            detail="Only 5m and 15m analysis supported"
        )

    payload = await candles(
        unit="minutes",
        interval=interval
    )

    # Conservative handling:
    # Exclude latest candle, which may still be forming.
    completed = payload["candles"][:-1]

    result = analyze(completed)

    return {
        "interval_minutes": interval,
        "mode": "research_only",
        "data_note": (
            "Latest candle excluded conservatively; "
            "a completed candle may also be omitted."
        ),
        **result
    }


@app.get("/api/option-chain")
async def option_chain(expiry_date: date):
    key = os.getenv(
        "NIFTY_INSTRUMENT_KEY",
        "NSE_INDEX|Nifty 50"
    )

    return await get_json(
        "/v2/option/chain",
        {
            "instrument_key": key,
            "expiry_date": expiry_date.isoformat()
        }
    )
