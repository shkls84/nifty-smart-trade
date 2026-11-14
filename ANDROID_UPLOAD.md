# Android GitHub upload

GitHub does not automatically unpack ZIP archives into repository files.

1. Download the ZIP from ChatGPT.
2. Open Android Files (or Files by Google) > Downloads > ZIP > Extract.
3. Open Chrome > https://github.com/shkls84/nifty-smart-trade
4. In Chrome menu (three dots), enable Desktop site if needed.
5. Open repository > Add file > Upload files (may be in a dropdown or overflow menu).
6. Upload **the extracted files and folders**, not the ZIP itself. Keep `backend/` and `tests/` directory structure. If your browser cannot upload folders, use GitHub web editor (press `.` on repository page on desktop mode) and create files there, or use a computer for folder upload.
7. Since README.md and .gitignore already exist, do not upload duplicates blindly. Use GitHub editor to replace their contents if prompted, or keep the existing files and upload only new files. The existing .gitignore should exclude `.env`.
8. Commit changes to main. Verify `backend/main.py`, `backend/indicators.py`, `backend/upstox.py`, `tests/test_indicators.py`, `requirements.txt` exist.
9. Do not upload any real API token, `.env`, or screenshots containing secrets.

If GitHub mobile upload does not support folders, tell ChatGPT which screen is visible; we can switch to GitHub web editor or a GitHub-connected workflow.
