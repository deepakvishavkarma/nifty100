import time
from fastapi import APIRouter
from .common import conn
router=APIRouter(tags=['health'])
@router.get('/health')
def health():
    c=conn(); c.execute('SELECT 1'); c.close(); return {'status':'ok','database':'connected'}
@router.get('/tables')
def tables():
    c=conn(); out=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]; c.close(); return {'tables':out}
