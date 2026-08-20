from fastapi.testclient import TestClient
from src.api.main import app
client = TestClient(app)
def test_health_200():
    r=client.get('/api/v1/health')
    assert r.status_code==200
    assert r.json()['status']=='ok'
