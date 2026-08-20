from pathlib import Path
from fastapi import APIRouter,HTTPException
from .common import ROOT,conn,rows
router=APIRouter(tags=['portfolio'])
@router.get('/portfolio/summary')
def summary():
 p=ROOT/'output'/'portfolio_stats.csv'
 if p.exists(): return {'file':str(p.relative_to(ROOT)),'available':True}
 c=conn(); n=c.execute('SELECT COUNT(*) FROM companies').fetchone()[0]; c.close(); return {'companies':n,'available':False}
@router.get('/portfolio/clusters')
def clusters():
 p=ROOT/'output'/'cluster_labels.csv'
 if not p.exists(): raise HTTPException(404,'Cluster output not found')
 import pandas as pd
 return pd.read_csv(p).to_dict(orient='records')
