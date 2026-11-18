# NST v0.4.0-dev1 — Supabase history persistence foundation

This is an **intermediate build**, not the complete v0.4.0 manual signal engine.

1. Run `NST_SUPABASE_SETUP.sql` in the **existing** Supabase project. This creates only `public.nst_historical_candles`.
2. On Render set `NST_SUPABASE_URL` to the Supabase project URL and `NST_SUPABASE_SERVICE_ROLE_KEY` to its **secret service-role key**. Do not commit keys or paste them in chat. Redeploy.
3. Call `POST /api/supabase-history/sync` in FastAPI docs. It fetches, validates, writes, and reads back four previously validated sessions. A `READBACK_VERIFIED` result is not a restart durability guarantee.
4. Leave the existing SQLite endpoint unchanged; it may still return NOT_CONFIGURED on Render Free.

**Security:** Supabase service-role key is a powerful secret; keep it in Render environment variables only. RLS enabled; no public table policy. Existing BTC tables untouched. No automated trades, no signal activation.

**Limitations:** No live Supabase integration test performed. No full manual signal engine in this build. Historical calendar check is a gate, not independent session certification. If the existing Supabase project belongs to a separate application, confirm access controls before sharing its service-role key with NST.
