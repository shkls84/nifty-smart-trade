NST - SQLite Restart Persistence Probe (research only)
Changed files: main.py, storage_probe.py; new test_storage_probe.py.
Upload each to the GitHub repository root, preserving exact filenames.
After Render deploy:
1. GET https://nifty-smart-trade.onrender.com/api/paper/storage-probe/status
2. POST https://nifty-smart-trade.onrender.com/api/paper/storage-probe/arm
   (via /docs -> Try it out -> Execute; opening the POST URL in a browser is not enough)
3. Restart/redeploy the service (do not re-arm).
4. GET https://nifty-smart-trade.onrender.com/api/paper/storage-probe/status
If sqlite_restart_readback_verified=true, a different app process could read the prior SQLite record.
This does NOT independently establish persistent disk mount or durable backups.
Storage_durable intentionally remains false; NO_TRADE remains unchanged.
Do not use this as authorization for live or paper trading.
Set NST_PAPER_DB_PATH to an actually persistent mount only after validating Render configuration.
