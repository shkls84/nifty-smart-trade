from fastapi import HTTPException
from main import _safe_broker_error

def test_upstream_status_safe():
    result = _safe_broker_error(HTTPException(502, {'code':'UPSTREAM_ERROR', 'upstream_http_status':401, 'token':'secret'}))
    assert result == {'error_type':'HTTPException','http_status':502,'broker_error_code':'UPSTREAM_ERROR','upstream_http_status':401}
    assert 'secret' not in str(result)

def test_no_exception_message_leak():
    result = _safe_broker_error(HTTPException(503, 'UPSTOX_ACCESS_TOKEN not configured on server'))
    assert result['broker_error_code'] == 'BROKER_REQUEST_UNAVAILABLE'
    assert 'TOKEN' not in str(result)

def test_retry_after_bounded():
    result = _safe_broker_error(HTTPException(503, {'code':'UPSTREAM_COOLDOWN','retry_after_seconds':55}))
    assert result['retry_after_seconds'] == 55
