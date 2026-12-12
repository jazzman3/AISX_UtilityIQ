from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
DOCS=[('M-101','Transformer inspection','Inspect transformer temperature, vibration and load trends. Escalate abnormal readings to a qualified maintenance supervisor. Do not operate equipment from this assistant.'),('M-102','Outage triage','For an outage, verify incident records, affected customer count and crew status. Escalate public safety concerns to authorized emergency procedures.'),('M-103','Demand forecasting','Use hourly historical demand, calendar features and temperature forecasts. Compare forecasts against a seasonal naive baseline and review errors.'),('M-104','Work order approval','Maintenance recommendations require independent human approval. A qualified operator verifies asset identity and scope before entering a work order in the authorized system.'),('M-105','Data governance','Synthetic data is for demonstration only. Restrict access by role and tenant; retain audit events and avoid placing credentials in logs.')]
V=TfidfVectorizer(stop_words='english',ngram_range=(1,2)); MATRIX=V.fit_transform([d[1]+' '+d[2] for d in DOCS])
def retrieve(q):
    scores=cosine_similarity(V.transform([q]),MATRIX)[0]; idx=sorted(range(len(scores)),key=lambda i:scores[i],reverse=True)[:3]
    hits=[{'id':DOCS[i][0],'title':DOCS[i][1],'excerpt':DOCS[i][2],'score':round(float(scores[i]),4)} for i in idx if scores[i]>=.08]
    return {'answer':' '.join(h['excerpt'] for h in hits[:2]) if hits else 'Insufficient evidence in the synthetic manuals. Ask a qualified operator.','sources':hits,'method':'extractive TF-IDF retrieval; no external LLM','llm_cost_usd':0,'abstained':not hits}
def evaluate():
    cases=[('transformer temperature vibration','M-101'),('outage affected customers','M-102'),('hourly demand forecasting','M-103'),('human approval work order','M-104'),('credentials audit governance','M-105')]
    ranks=[next((i+1 for i,h in enumerate(retrieve(q)['sources']) if h['id']==a),0) for q,a in cases]
    return {'cases':len(cases),'recall_at_3':sum(r>0 for r in ranks)/len(ranks),'mrr':sum(1/r if r else 0 for r in ranks)/len(ranks),'scope':'hand-authored synthetic retrieval questions; not production accuracy'}
