import os,tempfile
os.environ['UTILITY_DEMO']='1';os.environ['UTILITY_PASSWORD']='test-password-long';os.environ['UTILITY_SECRET']='a'*64
os.environ['UTILITY_DB']=tempfile.mktemp(suffix='.db')
import pytest
from fastapi.testclient import TestClient
from app.main import app
@pytest.fixture(scope='module')
def client():
    with TestClient(app) as c:yield c

tokens={}
def auth(c,user='operator'):
    if user in tokens:return tokens[user]
    r=c.post('/api/login',json={'username':user,'password':'test-password-long'});assert r.status_code==200;tokens[user]={'Authorization':'Bearer '+r.json()['access_token']};return tokens[user]
def test_health(client):assert client.get('/health').json()['mode']=='synthetic-demo'
def test_no_auth(client):assert client.get('/api/assets').status_code==401
def test_invalid_token(client):assert client.get('/api/assets',headers={'Authorization':'Bearer bad'}).status_code==401
def test_bad_password(client):assert client.post('/api/login',json={'username':'operator','password':'wrong'}).status_code==401
def test_assets(client):
    data=client.get('/api/assets',headers=auth(client)).json();assert len(data)==12;assert all(0<=x['risk']<=1 for x in data)
def test_forecast(client):
    data=client.get('/api/forecast?hours=48',headers=auth(client)).json()['data'];assert len(data)==48;assert all(x['lower']<=x['mw']<=x['upper'] for x in data)
def test_bad_horizon(client):assert client.get('/api/forecast?hours=999',headers=auth(client)).status_code==422
def test_knowledge(client):
    r=client.post('/api/knowledge',headers=auth(client),json={'question':'transformer temperature vibration'}).json();assert r['sources'][0]['id']=='M-101'
def test_abstain(client):assert client.post('/api/knowledge',headers=auth(client),json={'question':'zzzzzzzzzzz'}).json()['abstained']
def test_outage(client):assert client.get('/api/outages',headers=auth(client)).json()['open_customers_sum']==360
def test_approval_and_isolation(client):
    a=auth(client);b=auth(client,'approver');s=auth(client,'south-operator');r=client.post('/api/orders',headers=a,json={'asset_id':'north-A01'});assert r.status_code==201;oid=r.json()['id'];path='/api/orders/'+oid+'/decision';assert client.post(path,headers=a,json={'approve':True}).status_code==403;assert client.post('/api/orders',headers=s,json={'asset_id':'north-A01'}).status_code==404;assert not any(x['id']==oid for x in client.get('/api/orders',headers=s).json());assert client.post(path,headers=b,json={'approve':True}).json()['external_execution'] is False;assert client.post(path,headers=b,json={'approve':True}).status_code==409

def test_audit(client):
    assert client.get('/api/audit',headers=auth(client,'south-operator')).status_code==403;assert len(client.get('/api/audit',headers=auth(client,'auditor')).json())>0

def test_metrics(client):
    a=auth(client,'auditor');r=client.get('/api/evaluation',headers=a).json();assert r['retrieval']['recall_at_3']==1;assert r['asset']['holdout_rows']==600;assert client.get('/api/models',headers=a).json()['active_version']=='synthetic-v1'

def test_expired_and_wrong_audience(client):
    import jwt,time
    base={'sub':'operator','iat':int(time.time())-100,'exp':int(time.time())+100,'iss':'utilityiq-local','aud':'utilityiq'}
    for changes in [{'exp':int(time.time())-1},{'aud':'other'},{'iss':'other'}]:
        t=jwt.encode({**base,**changes},'a'*64,algorithm='HS256');assert client.get('/api/assets',headers={'Authorization':'Bearer '+t}).status_code==401

def test_untrusted_argument(client):
    a=auth(client);assert client.post('/api/orders',headers=a,json={'asset_id':'north-A01','tenant':'south'}).status_code==422
    assert client.post('/api/orders',headers=a,json={'asset_id':"' OR 1=1 --"}).status_code==404

def test_wrong_role(client):assert client.post('/api/orders',headers=auth(client,'auditor'),json={'asset_id':'north-A01'}).status_code==403
