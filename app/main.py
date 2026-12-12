import os, sqlite3, json, time, hmac, hashlib, secrets, threading
from contextlib import contextmanager, asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
import jwt
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from app.models import Models
from app.knowledge import retrieve, evaluate

ROOT=Path(__file__).resolve().parents[1]
DB=os.getenv('UTILITY_DB','data/utility.db')
SECRET=os.getenv('UTILITY_SECRET','')
DEMO=os.getenv('UTILITY_DEMO','0')=='1'
PASSWORD=os.getenv('UTILITY_PASSWORD','')
if DEMO and not SECRET: SECRET=secrets.token_hex(32)
if DEMO and not PASSWORD: PASSWORD='local-demo-only'
USERS={'operator':('operator','north'),'approver':('approver','north'),'auditor':('auditor','north'),'south-operator':('operator','south')}
security=HTTPBearer(auto_error=False)
lock=threading.Lock(); attempts={}
def now():return datetime.now(timezone.utc).isoformat()
@contextmanager
def db():
    con=sqlite3.connect(DB,timeout=15); con.row_factory=sqlite3.Row
    try:
        with con:yield con
    finally:con.close()
def init():
    if len(SECRET)<32 or len(PASSWORD)<12:raise RuntimeError('Set UTILITY_SECRET (32+ chars) and UTILITY_PASSWORD (12+ chars).')
    if not DEMO:raise RuntimeError('This distribution is synthetic-only. Set UTILITY_DEMO=1. External identity and production controls are not enabled.')
    Path(DB).parent.mkdir(parents=True,exist_ok=True)
    with db() as c:
        c.executescript('''PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY,tenant TEXT,name TEXT,temperature REAL,vibration REAL,age REAL,load REAL);
        CREATE TABLE IF NOT EXISTS incidents(id TEXT PRIMARY KEY,tenant TEXT,asset TEXT,customers INTEGER,status TEXT,summary TEXT);
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,tenant TEXT,asset TEXT,requester TEXT,status TEXT,reason TEXT,approver TEXT,created TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT,tenant TEXT,actor TEXT,action TEXT,detail TEXT,at TEXT);
        CREATE TABLE IF NOT EXISTS observations(id INTEGER PRIMARY KEY AUTOINCREMENT,tenant TEXT,latency REAL,cost REAL,abstained INTEGER,at TEXT);
        CREATE TABLE IF NOT EXISTS registry(version TEXT PRIMARY KEY,metrics TEXT,created TEXT);''')
        for tenant in ['north','south']:
            for i in range(1,13):
                c.execute('INSERT OR IGNORE INTO assets VALUES(?,?,?,?,?,?,?)',(f'{tenant}-A{i:02}',tenant,['Transformer','Pump','Switchgear'][i%3]+f' {i}',35+i*5,.6+i*.65,3+i*2,30+i*5))
            for i in range(1,4):c.execute('INSERT OR IGNORE INTO incidents VALUES(?,?,?,?,?,?)',(f'{tenant}-I{i}',tenant,f'{tenant}-A{i:02}',i*120,'open' if i<3 else 'resolved','Synthetic equipment interruption; no field control.'))
        c.execute('INSERT OR IGNORE INTO registry VALUES(?,?,?)',(models.version,json.dumps({'asset':models.asset_metrics,'forecast':models.forecast_metrics}),now()))
models=None
@asynccontextmanager
async def lifespan(app):
    global models
    models=Models();init();yield
app=FastAPI(title='AISX UtilityIQ',version='1.0.0',lifespan=lifespan)
class Login(BaseModel):
    model_config=ConfigDict(extra='forbid')
    username:str=Field(max_length=40);password:str=Field(max_length=256)
class Question(BaseModel):
    model_config=ConfigDict(extra='forbid')
    question:str=Field(min_length=3,max_length=1000)
class Proposal(BaseModel):
    model_config=ConfigDict(extra='forbid')
    asset_id:str=Field(min_length=1,max_length=80)
class Decision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    approve:bool

def audit(c,u,action,detail):
    c.execute('INSERT INTO audit(tenant,actor,action,detail,at) VALUES(?,?,?,?,?)',(u['tenant'],u['sub'],action,json.dumps(detail),now()))
def identity(creds:HTTPAuthorizationCredentials=Depends(security)):
    if not creds:raise HTTPException(401,'Authentication required',headers={'WWW-Authenticate':'Bearer'})
    try:
        u=jwt.decode(creds.credentials,SECRET,algorithms=['HS256'],issuer='utilityiq-local',audience='utilityiq',options={'require':['exp','iat','sub','iss','aud']})
        role,tenant=USERS[u['sub']];return {'sub':u['sub'],'role':role,'tenant':tenant}
    except (jwt.PyJWTError,KeyError):raise HTTPException(401,'Invalid token')
def role(u,*roles):
    if u['role'] not in roles:raise HTTPException(403,'Role not authorized')
def rows(c,q,args=()):return [dict(r) for r in c.execute(q,args)]
def assets(c,u):return rows(c,'SELECT id,name,temperature,vibration,age,load FROM assets WHERE tenant=?',(u['tenant'],))
@app.middleware('http')
async def headers(request,call_next):
    response=await call_next(request);response.headers['X-Content-Type-Options']='nosniff';response.headers['Referrer-Policy']='no-referrer';response.headers['X-Frame-Options']='DENY';response.headers['Cache-Control']='no-store';return response
@app.get('/health')
def health():return {'status':'ok','mode':'synthetic-demo'}
@app.post('/api/login')
def login(data:Login):
    # bounded, process-local throttle for the local demo; use a distributed limiter in production.
    with lock:
        key=data.username if data.username in USERS else 'unknown'; t=time.monotonic(); recent=[a for a in attempts.get(key,[]) if t-a<60]
        if len(recent)>=10:raise HTTPException(429,'Try again later')
        attempts[key]=recent+[t]
    if data.username not in USERS or not hmac.compare_digest(data.password,PASSWORD):raise HTTPException(401,'Invalid credentials')
    role_,tenant=USERS[data.username]; u={'sub':data.username,'role':role_,'tenant':tenant}
    with db() as c:audit(c,u,'login',{})
    t=int(time.time());return {'access_token':jwt.encode({'sub':data.username,'iat':t,'exp':t+1800,'iss':'utilityiq-local','aud':'utilityiq'},SECRET,algorithm='HS256'),'role':role_,'tenant':tenant}
@app.get('/api/assets')
def get_assets(u=Depends(identity)):
    with db() as c:return sorted(models.risk(assets(c,u)),key=lambda x:x['risk'],reverse=True)
@app.get('/api/forecast')
def forecast(hours:int=Query(24,ge=1,le=168),u=Depends(identity)):return {'data':models.forecast(hours),'scope':'synthetic historical scenario, not current grid forecast','interval':'empirical holdout residual band, not calibrated future guarantee'}
@app.get('/api/outages')
def outages(u=Depends(identity)):
    with db() as c:
        data=rows(c,'SELECT id,asset,customers,status,summary FROM incidents WHERE tenant=?',(u['tenant'],));return {'incidents':data,'open_customers_sum':sum(x['customers'] for x in data if x['status']=='open'),'note':'synthetic counts; may overlap in real systems'}
@app.post('/api/knowledge')
def knowledge(q:Question,u=Depends(identity)):
    t=time.perf_counter();result=retrieve(q.question); latency=(time.perf_counter()-t)*1000
    with db() as c:
        c.execute('INSERT INTO observations(tenant,latency,cost,abstained,at) VALUES(?,?,?,?,?)',(u['tenant'],latency,0,int(result['abstained']),now()));audit(c,u,'knowledge_query',{'source_ids':[x['id'] for x in result['sources']]})
    return dict(result,latency_ms=round(latency,3))
@app.post('/api/orders',status_code=201)
def propose(p:Proposal,u=Depends(identity)):
    role(u,'operator')
    with db() as c:
        data=rows(c,'SELECT id,name,temperature,vibration,age,load FROM assets WHERE tenant=? AND id=?',(u['tenant'],p.asset_id))
        if not data:raise HTTPException(404,'Asset not found')
        risk=models.risk(data)[0]; reason=f"Synthetic risk {risk['risk']:.1%}; recommend qualified review of temperature and vibration trends. No field action authorized."; oid=secrets.token_hex(12)
        c.execute('INSERT INTO orders VALUES(?,?,?,?,?,?,?,?)',(oid,u['tenant'],p.asset_id,u['sub'],'pending',reason,None,now()));audit(c,u,'proposal',{'order':oid,'asset':p.asset_id});return {'id':oid,'status':'pending','reason':reason}
@app.get('/api/orders')
def orders(u=Depends(identity)):
    with db() as c:return rows(c,'SELECT * FROM orders WHERE tenant=? ORDER BY created DESC',(u['tenant'],))
@app.post('/api/orders/{oid}/decision')
def decide(oid:str,d:Decision,u=Depends(identity)):
    role(u,'approver')
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); order=c.execute('SELECT * FROM orders WHERE id=? AND tenant=?',(oid,u['tenant'])).fetchone()
        if not order:raise HTTPException(404,'Order not found')
        if order['requester']==u['sub']:raise HTTPException(403,'Independent approval required')
        if order['status']!='pending':raise HTTPException(409,'Decision already recorded')
        status='approved_simulation' if d.approve else 'rejected';c.execute('UPDATE orders SET status=?,approver=? WHERE id=?',(status,u['sub'],oid));audit(c,u,'decision',{'order':oid,'status':status});return {'id':oid,'status':status,'external_execution':False}
@app.get('/api/evaluation')
def evaluation(u=Depends(identity)):
    with db() as c:
        r=c.execute('SELECT COUNT(*) n, AVG(latency) avg_ms, SUM(cost) cost_usd, SUM(abstained) abstentions FROM observations WHERE tenant=?',(u['tenant'],)).fetchone()
        return {'asset':models.asset_metrics,'forecast':models.forecast_metrics,'retrieval':evaluate(),'observed_queries':dict(r),'scope':'synthetic holdout and local query measurements'}
@app.get('/api/models')
def registry(u=Depends(identity)):
    with db() as c:return {'active_version':models.version,'versions':rows(c,'SELECT * FROM registry'),'drift':models.drift(assets(c,u)),'note':'immutable demo version; no production promotion or rollback'}
@app.get('/api/audit')
def get_audit(u=Depends(identity)):
    role(u,'auditor')
    with db() as c:return rows(c,'SELECT * FROM audit WHERE tenant=? ORDER BY id DESC LIMIT 200',(u['tenant'],))
app.mount('/',StaticFiles(directory=str(ROOT/'web'),html=True),name='web')
