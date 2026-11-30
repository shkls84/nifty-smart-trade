import pytest
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from main import app

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('NST_PAPER_DB_PATH', str(tmp_path / 'paper.sqlite3'))
    with TestClient(app) as c:
        yield c

def entry():
    now = datetime.now(timezone.utc) - timedelta(hours=1)
    return {'option_type':'CE','strike':25300,'expiry':(now.date()+timedelta(days=3)).isoformat(),
            'entry_price':100,'stop_loss':94,'target1':110,'target2':120,'target3':130,
            'quantity':65,'quote_time':now.isoformat(),'quote_source':'manual_test_quote'}

def test_status_empty(client):
    r=client.get('/api/paper/status')
    assert r.status_code==200 and r.json()['automatic_trading'] is False

def test_create_mark_close_performance(client):
    r=client.post('/api/paper/trades',json=entry())
    assert r.status_code==201, r.text
    trade_id=r.json()['id']
    t=(datetime.now(timezone.utc)-timedelta(minutes=10)).isoformat()
    m=client.post(f'/api/paper/trades/{trade_id}/marks',json={'premium':115,'observed_at':t,'source':'manual_test_quote'})
    assert m.status_code==200 and m.json()['unrealized_pnl']==975
    c=client.post(f'/api/paper/trades/{trade_id}/close',json={'premium':110,'observed_at':t,'source':'manual_test_quote'})
    assert c.status_code==200 and c.json()['paper_pnl']==650
    assert client.get('/api/paper/performance').json()['win_rate']==1.0
    assert client.post(f'/api/paper/trades/{trade_id}/close',json={'premium':110,'observed_at':t,'source':'manual_test_quote'}).status_code==409

def test_bad_stop_and_targets_rejected(client):
    x=entry();x['stop_loss']=80
    assert client.post('/api/paper/trades',json=x).status_code==422
    x=entry();x['target2']=105
    assert client.post('/api/paper/trades',json=x).status_code==422

def test_missing_trade(client):
    assert client.post('/api/paper/trades/not-a-trade/marks',json={'premium':110,'observed_at':datetime.now(timezone.utc).isoformat(),'source':'manual_test_quote'}).status_code==404

def test_health_and_paper_routes(client):
    assert client.get('/health').status_code==200
    assert client.get('/health').json()['version']==client.get('/openapi.json').json()['info']['version']
    assert '/api/paper/trades' in client.get('/openapi.json').json()['paths']


def test_daily_limit_rejects_second_entry(client):
    assert client.post("/api/paper/trades",json=entry()).status_code==201
    r=client.post("/api/paper/trades",json=entry())
    assert r.status_code==409
    assert r.json()["detail"]=="PAPER_LIMIT_REACHED"
    assert len(client.get("/api/paper/trades").json()["trades"])==1


def test_timeline_and_close_chronology(client):
    trade_id=client.post('/api/paper/trades',json=entry()).json()['id']
    now=datetime.now(timezone.utc)
    mark={'premium':115,'observed_at':(now-timedelta(minutes=5)).isoformat(),'source':'manual_test_quote'}
    assert client.post(f'/api/paper/trades/{trade_id}/marks',json=mark).status_code==200
    earlier=dict(mark,observed_at=(now-timedelta(minutes=10)).isoformat())
    assert client.post(f'/api/paper/trades/{trade_id}/close',json=earlier).status_code==422
    timeline=client.get(f'/api/paper/trades/{trade_id}/timeline').json()
    assert timeline['trade']['status']=='OPEN' and len(timeline['marks'])==1
    assert timeline['quote_verified'] is False
    assert client.post(f'/api/paper/trades/{trade_id}/close',json=mark).status_code==200
    assert client.get(f'/api/paper/trades/{trade_id}/timeline').json()['trade']['status']=='CLOSED'
    assert client.get('/api/paper/trades/missing/timeline').status_code==404

@pytest.mark.parametrize('sl',[95,92])
def test_risk_boundary(client,sl):
    x=entry(); x['stop_loss']=sl
    assert client.post('/api/paper/trades',json=x).status_code==201

def test_expired_contract_rejected_even_with_old_quote(client):
    x=entry(); old=datetime.now(timezone.utc)-timedelta(days=3)
    x.update(quote_time=old.isoformat(),expiry=old.date().isoformat())
    assert client.post('/api/paper/trades',json=x).status_code==422

def test_nonfinite_entry_rejected(client):
    x=entry(); x['target3']='Infinity'
    assert client.post('/api/paper/trades',json=x).status_code==422


def test_cost_scenario(client):
    trade_id=client.post('/api/paper/trades',json=entry()).json()['id']
    t=(datetime.now(timezone.utc)-timedelta(minutes=10)).isoformat()
    assert client.post(f'/api/paper/trades/{trade_id}/close',json={'premium':110,'observed_at':t,'source':'manual_test_quote'}).status_code==200
    r=client.get('/api/paper/performance/cost-scenario?cost_per_trade=100').json()
    assert r['net_scenario_pnl']==550 and r['actual_costs_verified'] is False
    assert client.get('/api/paper/performance/cost-scenario?cost_per_trade=-1').status_code==422
