from pathlib import Path
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from .common import ROOT,conn,rows
router=APIRouter(tags=['documents'])
@router.get('/documents/{ticker}')
def documents(ticker:str):
 c=conn(); x=rows(c.execute('SELECT year,annual_report FROM documents WHERE company_id=? ORDER BY year DESC',(ticker.upper(),))); c.close()
 if not x: raise HTTPException(404,'Documents not found')
 return x
@router.get('/reports/{ticker}/tearsheet')
def tearsheet(ticker:str):
 p=ROOT/'reports'/'tearsheets'/f'{ticker.upper()}_tearsheet.pdf'
 if not p.exists(): raise HTTPException(404,'Tearsheet not found')
 return FileResponse(p,media_type='application/pdf',filename=p.name)
