# NST integrated4 — dashboard consistency candidate

- Main Trade Signal panel and Automatic Trade Plan now share the same `/api/auto-trade-plan` observation response.
- Candidate CE/PE, strike and expiry are explicitly labelled observational; **NO TRADE** remains active.
- Entry, stop-loss and all targets are always blank unless a separately certified trade engine is implemented and tested. This release does NOT enable trading.
- Both panels clear on network or safety contract failures.
- Frontend section version labels updated; API and health version aligned.
- Live broker quote timestamp provenance, durable history, and end-to-end signal certification are still outstanding. The historical audit is NOT automatically elevated into a signal authorization.
