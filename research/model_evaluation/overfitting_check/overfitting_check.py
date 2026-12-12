"""Overfitting check of the released domain model (23 Nov 2026). Reads the released model and the original split
files in data/raw/ml_split_step67H/ (local only). Run from the repository root:  python research/model_evaluation/overfitting_check/overfitting_check.py
Writes results.json next to this script. Report: research/reports/MODEL_OVERFITTING_CHECK.md"""
import json, warnings, numpy as np, pandas as pd, joblib
warnings.filterwarnings('ignore')
from sklearn.base import clone
from sklearn.metrics import f1_score, hamming_loss
from sklearn.model_selection import KFold
D='data/raw/ml_split_step67H/'
labels=json.load(open(D+'domain_label_order.json'))
Xtr=pd.read_csv(D+'X_train.csv',keep_default_na=False); Xte=pd.read_csv(D+'X_test.csv',keep_default_na=False)
Ytr=pd.read_csv(D+'Y_train.csv')[labels].values; Yte=pd.read_csv(D+'Y_test.csv')[labels].values
ttr=Xtr.tender_title.astype(str).values; tte=Xte.tender_title.astype(str).values
p=joblib.load('backend/ml_models/tenderiq_domain_classification_pipeline.pkl')
out={}
def m(Y,P): return dict(micro=f1_score(Y,P,average='micro'),macro=f1_score(Y,P,average='macro'),hamming=hamming_loss(Y,P))
out['released']={'train':m(Ytr,p.predict(ttr)),'test':m(Yte,p.predict(tte))}
out['per_domain']={l:{'train':float(a),'test':float(b)} for l,a,b in zip(labels,f1_score(Ytr,p.predict(ttr),average=None),f1_score(Yte,p.predict(tte),average=None))}
# CV train vs val (same settings), on training split only
kf=KFold(5,shuffle=True,random_state=42); cv=[]
for tr,va in kf.split(ttr):
    q=clone(p).fit(ttr[tr],Ytr[tr]); cv.append((m(Ytr[tr],q.predict(ttr[tr]))['micro'],m(Ytr[va],q.predict(ttr[va]))['micro']))
out['cv']=cv
# learning curve (val = test split)
lc=[]; rng=np.random.RandomState(42); idx=rng.permutation(len(ttr))
for frac in [0.1,0.2,0.4,0.6,0.8,1.0]:
    sel=idx[:int(frac*len(ttr))]; q=clone(p).fit(ttr[sel],Ytr[sel])
    lc.append((frac,len(sel),m(Ytr[sel],q.predict(ttr[sel]))['micro'],m(Yte,q.predict(tte))['micro']))
out['learning_curve']=lc
# C validation curve with CV on train
vc=[]
for C in [0.01,0.03,0.1,0.3,1,3,10]:
    tr_s,va_s=[],[]
    for tr,va in kf.split(ttr):
        q=clone(p).set_params(classifier__estimator__C=C).fit(ttr[tr],Ytr[tr])
        tr_s.append(f1_score(Ytr[tr],q.predict(ttr[tr]),average='micro')); va_s.append(f1_score(Ytr[va],q.predict(ttr[va]),average='micro'))
    vc.append((C,float(np.mean(tr_s)),float(np.mean(va_s)),float(np.std(va_s))))
out['C_curve']=vc
# leakage: identical cleaned titles across train/test
import re
cl=lambda t: re.sub(r'\s+',' ',t.lower()).strip()
trs=set(map(cl,ttr)); dup=np.array([cl(t) in trs for t in tte])
out['dup_titles_in_test']=int(dup.sum())
Pt=p.predict(tte)
out['test_without_dups']=m(Yte[~dup],Pt[~dup]); out['test_only_dups']=m(Yte[dup],Pt[dup]) if dup.sum() else None
json.dump(out,open(__import__('os').path.join(__import__('os').path.dirname(__file__),'results.json'),'w'),indent=1,default=float)
print(json.dumps(out,indent=1,default=lambda x: round(float(x),4)))
