from fastapi import APIRouter
from .common import conn, rows
router=APIRouter(tags=['screener'])
@router.get('/screener')
def screen(min_roe:float|None=None,max_de:float|None=None,min_opm:float|None=None,min_fcf:float|None=None,limit:int=100):
 c=conn(); q='''WITH latest AS (SELECT company_id,MAX(year) y FROM financial_ratios GROUP BY company_id) SELECT c.id,c.company_name,r.* FROM latest l JOIN financial_ratios r ON r.company_id=l.company_id AND r.year=l.y JOIN companies c ON c.id=r.company_id WHERE 1=1'''; a=[]
 for val,col,op in [(min_roe,'r.return_on_equity_pct','>='),(max_de,'r.debt_to_equity','<='),(min_opm,'r.operating_profit_margin_pct','>='),(min_fcf,'r.free_cash_flow_cr','>=')]:
  if val is not None: q+=f' AND {col}{op}?'; a.append(val)
 q+=' ORDER BY r.return_on_equity_pct DESC LIMIT ?'; a.append(max(1,min(limit,500)))
 out=rows(c.execute(q,a)); c.close(); return out
@router.get('/screener/metrics')
def metrics(): return {'filters':['min_roe','max_de','min_opm','min_fcf'],'presets':['Quality Compounder','Value Pick','Growth Accelerator','Dividend Champion','Debt-Free Blue Chip','Turnaround Watch']}
