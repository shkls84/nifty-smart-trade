NST v0.3.9 — Dashboard Intelligence Integration

Changes:
- /api/intelligence-observation: research-only candle patterns, first-15m opening range, 5m/15m alignment and ATR-normalized move-phase observation.
- Dashboard Market Intelligence tiles refreshed every 30 seconds with closed-candle observations. Existing layout and trade safety unchanged.
- VWAP remains unavailable because NIFTY index candle volume is zero. Futures volume is not connected; options remain diagnostics only.
- Never emits CE/PE, trade entries, targets or SL. NO_TRADE remains mandatory.

Limitations:
- Source is intraday REST 1m, not independent cross-vendor reconciliation.
- Previous-session high/low is null if no previous-session candles in the intraday source.
- Move phase is a heuristic observation, not validated predictive classification.
- Existing missing 10 Nov history and disabled durable persistence remain unresolved.

Deployment: Extract ZIP and upload CONTENTS of nifty-smart-trade-main folder to GitHub repository root, replacing same-named files. Check /health and /api/intelligence-observation.
