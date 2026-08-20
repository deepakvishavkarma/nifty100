from fastapi import APIRouter,HTTPException
from .common import conn,rows
router=APIRouter(tags=['sectors'])
@router.get('/sectors')
def sectors():
 c=conn(); x=rows(c.execute('SELECT broad_sector,COUNT(*) company_count FROM sectors GROUP BY broad_sector ORDER BY company_count DESC')); c.close(); return x
@router.get('/sectors/{sector}/companies')
def sector_companies(sector:str):
 c=conn(); x=rows(c.execute('SELECT c.id,c.company_name FROM sectors s JOIN companies c ON c.id=s.company_id WHERE lower(s.broad_sector)=lower(?) ORDER BY c.company_name',(sector,))); c.close()
 if not x: raise HTTPException(404,'Sector not found')
 return x
