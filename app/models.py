"""Reproducible synthetic models. No operational or grid-control connections."""
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, roc_auc_score, brier_score_loss
from xgboost import XGBClassifier
from datetime import datetime, timedelta, timezone

class Models:
    def __init__(self):
        rng=np.random.default_rng(42)
        n=3000
        x=np.column_stack([rng.uniform(20,110,n),rng.uniform(.1,12,n),rng.uniform(0,40,n),rng.uniform(0,100,n)])
        p=1/(1+np.exp(-(-8+.045*x[:,0]+.3*x[:,1]+.075*x[:,2]+.014*x[:,3])))
        y=rng.binomial(1,p)
        self.asset=XGBClassifier(n_estimators=65,max_depth=3,learning_rate=.1,n_jobs=1,random_state=42,eval_metric='logloss')
        self.asset.fit(x[:2400],y[:2400]); pred=self.asset.predict_proba(x[2400:])[:,1]
        self.asset_metrics={'roc_auc':round(float(roc_auc_score(y[2400:],pred)),4),'brier':round(float(brier_score_loss(y[2400:],pred)),4),'holdout_rows':600}
        self.baseline=x[:2400].mean(axis=0); self.scale=x[:2400].std(axis=0)
        # Calendar/temperature features; strictly chronological split, no future target leakage.
        t=np.arange(24*180); temp=24+7*np.sin(2*np.pi*t/(24*90))+3*np.sin(2*np.pi*t/24)
        demand=90+18*np.sin(2*np.pi*(t-7)/24)+.8*temp+8*(t//24%7<5)+rng.normal(0,3,len(t))
        f=self.features(t,temp); cut=24*150
        self.demand=HistGradientBoostingRegressor(max_iter=80,random_state=42).fit(f[:cut],demand[:cut]); yp=self.demand.predict(f[cut:])
        naive=demand[cut-24:-24]
        self.forecast_metrics={'mae_mw':round(float(mean_absolute_error(demand[cut:],yp)),3),'seasonal_naive_mae_mw':round(float(mean_absolute_error(demand[cut:],naive)),3),'holdout_hours':len(yp)}
        self.residual=float(np.quantile(np.abs(yp-demand[cut:]),.9)); self.version='synthetic-v1'; self.start=datetime(2026,1,1,tzinfo=timezone.utc)
    @staticmethod
    def features(t,temp):
        return np.column_stack([np.sin(2*np.pi*t/24),np.cos(2*np.pi*t/24),t//24%7,temp])
    def risk(self, rows):
        if not rows:return []
        x=np.array([[r[k] for k in ('temperature','vibration','age','load')] for r in rows]); p=self.asset.predict_proba(x)[:,1]
        return [dict(r,risk=round(float(v),4),priority='high' if v>=.65 else 'medium' if v>=.35 else 'low') for r,v in zip(rows,p)]
    def forecast(self,hours):
        t=np.arange(24*180,24*180+hours); temp=24+7*np.sin(2*np.pi*t/(24*90))+3*np.sin(2*np.pi*t/24); p=self.demand.predict(self.features(t,temp))
        return [{'timestamp':(self.start+timedelta(hours=int(i))).isoformat(),'mw':round(float(v),2),'lower':round(max(0,float(v)-self.residual),2),'upper':round(float(v)+self.residual,2)} for i,v in zip(t,p)]
    def drift(self,rows):
        if not rows:return {'status':'insufficient_data'}
        x=np.array([[r[k] for k in ('temperature','vibration','age','load')] for r in rows]); z=np.abs((x.mean(axis=0)-self.baseline)/self.scale)
        return {'method':'absolute standardized mean shift; screening only','sample_size':len(rows),'features':dict(zip(['temperature','vibration','age','load'],map(lambda v:round(float(v),3),z))),'status':'review' if max(z)>1 else 'normal'}
