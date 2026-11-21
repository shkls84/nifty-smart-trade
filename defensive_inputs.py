"""Strict, fail-closed validation for NST diagnostic payloads."""
from datetime import datetime, timezone, date
from math import isfinite

def number(v):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and isfinite(v)

def validate(mtf, rows, expiry, now):
    errors=[]
    if not isinstance(mtf,dict): errors.append('INVALID_MTF_PAYLOAD')
    if not isinstance(rows,list): errors.append('INVALID_OPTION_CHAIN_PAYLOAD')
    if not isinstance(expiry,(str,date)) or isinstance(expiry,datetime): errors.append('INVALID_EXPIRY_TYPE')
    if now is not None and (not isinstance(now,datetime) or now.tzinfo is None): errors.append('INVALID_NOW_TIMESTAMP')
    if isinstance(mtf,dict):
        frames=mtf.get('timeframes',{})
        if not isinstance(frames,dict): errors.append('INVALID_TIMEFRAMES_PAYLOAD')
        else:
            for k in ('5','15'):
                frame=frames.get(k,{})
                if not isinstance(frame,dict) or not number(frame.get('complete_count',0)) or frame.get('complete_count',0)<0:
                    errors.append('INVALID_CANDLE_COUNT_'+k)
        if not isinstance(mtf.get('quality',{}),dict): errors.append('INVALID_QUALITY_PAYLOAD')
    if isinstance(rows,list):
        for row in rows:
            if not isinstance(row,dict): errors.append('INVALID_OPTION_ROW');break
            for k in ('strike_price','underlying_spot_price'):
                if k in row and not number(row[k]):errors.append('INVALID_'+k.upper());break
    return errors
