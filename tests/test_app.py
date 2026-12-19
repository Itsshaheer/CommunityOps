from fastapi.testclient import TestClient
from app.main import app


def test_core_workflows():
    with TestClient(app) as client:
        assert client.get('/health').json()['status'] == 'ok'
        overview = client.get('/api/overview').json()
        assert overview['metrics']['items'] >= 4
        event_id = overview['events'][0]['id']
        shift = client.post('/api/shifts', json={
            'event_id': event_id, 'role': 'Test role', 'time': '10-11 AM', 'person': ''
        })
        assert shift.status_code == 200
        shift_id = shift.json()['id']
        assert 'Test role' in client.get('/api/reports/weekly').json()['report']
        assert client.delete(f'/api/shifts/{shift_id}').status_code == 200
        item = client.post('/api/items', json={
            'name': 'Test item', 'category': 'Test', 'qty': 1,
            'min_qty': 4, 'expires_on': '2027-01-01'
        })
        assert item.status_code == 200
        item_id = item.json()['id']
        updated = client.patch(f'/api/items/{item_id}', json={
            'name': 'Updated item', 'category': 'Test', 'qty': 5,
            'min_qty': 4, 'expires_on': '2027-01-01'
        })
        assert updated.status_code == 200
        assert client.delete(f'/api/items/{item_id}').status_code == 200
        assert client.get('/').status_code == 200
