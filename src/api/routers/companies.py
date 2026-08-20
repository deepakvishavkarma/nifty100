from fastapi import APIRouter, HTTPException
from .common import conn, rows, one
router=APIRouter(tags=['companies'])
@router.get('/companies')
def list_companies(sector:str|None=None):
 c=conn(); q='SELECT c.id,c.company_name,s.broad_sector FROM companies c LEFT JOIN sectors s ON c.id=s.company_id'; args=[]
 if sector: q+=' WHERE lower(s.broad_sector)=lower(?)'; args=[sector]
 q+=' ORDER BY c.company_name'; out=rows(c.execute(q,args)); c.close(); return out
@router.get('/companies/{ticker}')
def company(ticker:str):
 c=conn(); t=ticker.upper(); x=one(c.execute('SELECT c.*,s.broad_sector,s.sub_sector FROM companies c LEFT JOIN sectors s ON c.id=s.company_id WHERE c.id=?',(t,)))
 if not x: c.close(); raise HTTPException(404,'Company not found')
 x['latest_ratios']=one(c.execute('SELECT * FROM financial_ratios WHERE company_id=? ORDER BY year DESC LIMIT 1',(t,)))
 c.close(); return x
@router.get('/companies/{ticker}/history')
def history(ticker:str):
 c=conn(); t=ticker.upper(); data=rows(c.execute('SELECT year,sales,operating_profit,net_profit,eps FROM profitandloss WHERE company_id=? ORDER BY year',(t,)))
 c.close()
 if not data: raise HTTPException(404,'Company history not found')
 return data
