from fastapi.testclient import TestClient
from app.main import app


def test_rejects_blank_and_invalid_inputs():
    with TestClient(app) as client:
        assert client.post('/api/events', json={'name':'   ','event_date':'2026-12-20'}).status_code == 400
        assert client.post('/api/items', json={
            'name':'Rice','category':'Dry','qty':-1,'min_qty':1,'expires_on':'2027-01-01'
        }).status_code == 422
        assert client.post('/api/items', json={
            'name':'Rice','category':'Dry','qty':2,'min_qty':1,'expires_on':'not-a-date'
        }).status_code == 400
