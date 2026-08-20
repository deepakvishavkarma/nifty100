from fastapi import APIRouter,HTTPException
from .common import conn,rows
router=APIRouter(tags=['valuation'])
@router.get('/valuation')
def valuation(limit:int=100):
 c=conn(); x=rows(c.execute('SELECT m.*,c.company_name FROM market_cap m JOIN companies c ON c.id=m.company_id ORDER BY m.year DESC LIMIT ?',(max(1,min(limit,500)),))); c.close(); return x
@router.get('/valuation/{ticker}')
def valuation_company(ticker:str):
 c=conn(); x=rows(c.execute('SELECT * FROM market_cap WHERE company_id=? ORDER BY year DESC',(ticker.upper(),))); c.close()
 if not x: raise HTTPException(404,'Valuation not found')
 return x
