"""Deployment contract tests for NST v0.3.10.1."""
from fastapi.testclient import TestClient
from main import app


def test_openapi_version_matches_health():
    with TestClient(app) as client:
        health = client.get('/health')
        spec = client.get('/openapi.json')
        assert health.status_code == 200
        assert spec.status_code == 200
        assert health.json()['version'] == spec.json()['info']['version'] == '0.3.10.10'


def test_cache_route_is_registered_and_read_only():
    with TestClient(app) as client:
        response = client.get('/api/upstox-cache-status')
        assert response.status_code == 200
        data = response.json()
        for field in ('cache_hits','upstream_requests','singleflight_joins','cooldown_blocks',
                      'fresh_entries','inflight_requests','cooldown_remaining_seconds',
                      'mode','research_only','signal_enabled'):
            assert field in data
        assert data['research_only'] is True
        assert data['signal_enabled'] is False
        spec = client.get('/openapi.json').json()
        assert '/api/upstox-cache-status' in spec['paths']
        assert 'get' in spec['paths']['/api/upstox-cache-status']


def test_diagnostics_do_not_fetch_upstream():
    from upstox import cache_diagnostics
    before = cache_diagnostics()['upstream_requests']
    with TestClient(app) as client:
        client.get('/api/upstox-cache-status')
    after = cache_diagnostics()['upstream_requests']
    assert before == after


def test_health_has_route_contract():
    with TestClient(app) as client:
        data = client.get('/health').json()
        assert data['diagnostics_route_registered'] is True
        assert data['openapi_version_matches'] is True
        assert data['automatic_trading'] is False
