# Market Leadership & Institutional Activity — shadow prototype

Status: **research-only, unregistered**. No production scoring, orders, alerts or
scheduled jobs are changed. The implementation is in
`backend/app/services/market_leadership_shadow.py`.

Inputs: chronologically sorted daily adjusted/consistent OHLCV bars, benchmark
bars aligned by trading session, and an as-of-dated symbol-to-industry map.
The caller must enforce as-of alignment, adjustment consistency, and record
provider, data timestamp, universe, and missing-data coverage.

Implemented: 21-day EMA, 50/200-day SMA, 63-session relative performance,
20-day accumulation/distribution proxy, 25-day simplified distribution-day
proxy, 50-day relative volume, prior 20-day high, group ranking, and
candidate follow-through flags for 1.25% and 1.5% thresholds.

Important limitations:
- Volume proxies **cannot establish institutional intent**.
- The distribution proxy is **not** the official IBD method.
- Relative performance is **not** the proprietary IBD RS 1–99 rating.
- Follow-through flags are not market confirmations; a separately audited
  rally-attempt state machine and invalidation rules are required.
- Industry ranking is equal-weight over available symbols and may be
  affected by universe coverage, survivorship and classifications.
- No current-fundamental backfill into historical dates.

Next integration gates: inspect existing market exposure and scanner
contracts; add a point-in-time adapter and persistence; compare candidate
FTD thresholds on pre-registered out-of-sample data; require >=60 sessions
of shadow collection and review data coverage and false positives before
any promotion. Keep existing CAN SLIM V1 and V2 validation unchanged.
