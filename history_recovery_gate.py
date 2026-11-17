"""Date-scoped history recovery evidence; read-only and fail closed."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from candle_quality import audit_candles
from history_reconciliation import compare_broker_timeframes

IST = ZoneInfo('Asia/Kolkata')

class SessionValidationError(ValueError):
    def __init__(self, stage, cause):
        self.stage = stage
        self.cause_type = type(cause).__name__
        super().__init__('SESSION_VALIDATION_FAILED')

def inspect_day(day: date, one, five, fifteen):
    """Require a complete 375-bar 1m session and broker-timeframe agreement."""
    try:
        audit = audit_candles(one, 1)
    except ValueError as exc:
        raise SessionValidationError('candle_quality_audit', exc) from exc
    bars = audit['bars']
    stamps = [x.get('timestamp') for x in bars]
    try:
        in_day = all(datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(IST).date() == day for s in stamps)
    except (ValueError, TypeError, AttributeError) as exc:
        raise SessionValidationError('timestamp_validation', exc) from exc
    complete = len(bars) == 375 and not audit['quality_flags'] and in_day and len(set(stamps)) == len(stamps)
    try:
        reconciliation = compare_broker_timeframes(one, five, fifteen) if complete else None
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        raise SessionValidationError('timeframe_reconciliation', exc) from exc
    match = bool(reconciliation and reconciliation['independently_reconciled'])
    flags = []
    if not one: flags.append('BROKER_RETURNED_NO_1M_CANDLES')
    if len(bars) != 375: flags.append('SESSION_1M_COUNT_NOT_375')
    if not in_day: flags.append('CANDLE_DATE_MISMATCH')
    if len(set(stamps)) != len(stamps): flags.append('DUPLICATE_1M_TIMESTAMPS')
    flags += list(audit['quality_flags'])
    if complete and not match: flags.append('BROKER_TIMEFRAME_RECONCILIATION_FAILED')
    return {'trading_date':day.isoformat(), 'status':'RECOVERED_AND_RECONCILED' if complete and match else 'ACTION_REQUIRED',
            'one_minute_count':len(bars),'one_minute_complete':complete,
            'broker_timeframes_reconciled':match,'reconciliation':reconciliation,
            'quality_flags':list(dict.fromkeys(flags)), 'market_calendar_verified':False,
            'history_persisted':False,'signal_ready':False,'decision':'NO_TRADE',
            'research_only':True,'automatic_trading':False}
