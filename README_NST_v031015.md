# NST v0.3.10.15 — Verified NSE F&O Holiday Gate

NSE circular NSE/FAOP/71777 (12 Dec 2025) explicitly lists **10 November 2026** as Diwali-Balipratipada trading holiday. Historical recovery now returns `VERIFIED_MARKET_HOLIDAY` for listed holidays without calling Upstox or demanding 375 bars. No synthetic data; no trading activation. Other weekdays are NOT automatically marked verified open. Weekends remain unverified because special Muhurat sessions can occur. The existing dashboard is unchanged.

Next: check real-session completeness on 2026-11-11, 12, 13, 16 using `/api/history-recovery-gate?trading_date=YYYY-MM-DD`; evaluate persistence and multi-day continuity separately. The holiday gate does not itself certify continuity.
