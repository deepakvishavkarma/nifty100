from fastapi.testclient import TestClient
from src.api.main import app
client = TestClient(app)
def test_companies_available():
    r=client.get('/api/v1/companies')
    assert r.status_code==200
    assert len(r.json())==92
def test_invalid_ticker_404():
    r=client.get('/api/v1/companies/INVALID')
    assert r.status_code==404
def test_screener_filter():
    r=client.get('/api/v1/screener?min_roe=15')
    assert r.status_code==200
    assert all((x.get('return_on_equity_pct') is None or x['return_on_equity_pct']>=15) for x in r.json())
