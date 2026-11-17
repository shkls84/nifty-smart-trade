# NST v0.3.10.19 — Historical persistence verification

- Existing GET `/api/multi-session-continuity` remains read-only.
- Set `NST_HISTORY_DB_PATH` to a SQLite file on a **persistent Render disk**, e.g. `/var/data/nst/history.sqlite3` **only if a disk is mounted at `/var/data`**.
- `POST /api/history-persistence/sync` fetches 11,12,13,16 Nov 2026, validates all three broker timeframes, persists only validated 1m bars, and checks immediate SQLite readback.
- The endpoint deliberately never claims durability after restart. Restart the service, then use GET `/api/multi-session-continuity` to verify persisted history remains accessible. On an ephemeral Render filesystem, restart/redeploy may erase the DB.
- POST is a write action; avoid calling it repeatedly unnecessarily. No trading signals or orders are enabled.
- `NO_TRADE` stays active even if readback succeeds. Market calendar and premium freshness checks remain separate gates.
