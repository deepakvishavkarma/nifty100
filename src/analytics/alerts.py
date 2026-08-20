"""Rule-based financial deterioration alerts and watchlist generation."""
from pathlib import Path
import sqlite3
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]; DB=ROOT/'data'/'nifty100.db'; OUT=ROOT/'output'
def build_alerts(db_path=DB, output_path=None):
    output_path=Path(output_path or OUT/'financial_alerts.csv')
    con=sqlite3.connect(db_path)
    r=pd.read_sql_query('SELECT * FROM financial_ratios ORDER BY company_id,year',con); con.close()
    alerts=[]
    for cid,g in r.groupby('company_id'):
        g=g.sort_values('year').dropna(how='all')
        if len(g)<2: continue
        cur,prev=g.iloc[-1],g.iloc[-2]
        checks=[('ROE deterioration',cur.return_on_equity_pct < prev.return_on_equity_pct*0.8,'high'),('Leverage increase',pd.notna(cur.debt_to_equity) and pd.notna(prev.debt_to_equity) and cur.debt_to_equity>prev.debt_to_equity*1.25,'medium'),('Negative free cash flow',pd.notna(cur.free_cash_flow_cr) and cur.free_cash_flow_cr<0,'medium'),('Weak interest coverage',pd.notna(cur.interest_coverage) and cur.interest_coverage<2,'high')]
        for name,hit,severity in checks:
            if hit: alerts.append({'company_id':cid,'year':cur.year,'alert':name,'severity':severity})
    output_path.parent.mkdir(parents=True,exist_ok=True); pd.DataFrame(alerts,columns=['company_id','year','alert','severity']).to_csv(output_path,index=False)
    return output_path
if __name__=='__main__': print(build_alerts())
