from fastapi import APIRouter,HTTPException
from .common import conn,rows
router=APIRouter(tags=['peers'])
@router.get('/peers')
def peer_groups():
 c=conn(); x=rows(c.execute('SELECT peer_group_name,COUNT(*) company_count FROM peer_groups GROUP BY peer_group_name ORDER BY peer_group_name')); c.close(); return x
@router.get('/peers/{group}')
def peer_group(group:str):
 c=conn(); x=rows(c.execute('SELECT p.peer_group_name,p.company_id,p.is_benchmark,c.company_name FROM peer_groups p JOIN companies c ON c.id=p.company_id WHERE lower(p.peer_group_name)=lower(?)',(group,))); c.close()
 if not x: raise HTTPException(404,'Peer group not found')
 return x
