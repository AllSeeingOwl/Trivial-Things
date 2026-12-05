import pytest
from where_in_the_world_app import app as flask_app, haversine_distance, parse_coordinates
import where_in_the_world_app as app_module

@pytest.fixture
def client():
    flask_app.config['TESTING'] = True
    with flask_app.test_client() as client:
        yield client

def test_parse_coordinates():
    text = "///punctuate.gently.taster\n51.694548, -2.029684\n51°41.6729'N, 2°1.7810'W"
    lat, lng = parse_coordinates(text)
    assert lat == 51.694548
    assert lng == -2.029684

def test_haversine_distance():
    dist = haversine_distance(51.5074, -0.1278, 48.8566, 2.3522)
    assert 210 < dist < 220

def test_get_questions(client, monkeypatch):
    mock_questions = [
        {"id": "1", "prompt": "P1", "lat": 1.0, "lng": 2.0, "place": "L1"},
        {"id": "2", "prompt": "P2", "lat": 1.0, "lng": 2.0, "place": "L2"},
        {"id": "3", "prompt": "P3", "lat": 1.0, "lng": 2.0, "place": "L3"},
    ]
    monkeypatch.setattr(app_module, 'QUESTIONS', mock_questions)
    response = client.get('/api/questions?count=3')
    assert response.status_code == 200
    data = response.get_json()
    assert len(data) == 3
    for q in data:
        assert 'lat' not in q  # Cheating prevention
        assert 'id' in q
        assert 'prompt' in q

def test_index_accessibility(client):
    response = client.get('/')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert '</span>All apps</a>' in html
    assert '<span aria-hidden="true">← </span>' in html


def test_parse_location_details():
    text = ("///event.jacket.tribune\n51.605582, -0.068164\n51°36.3349'N, 0°4.0898'W\n"
            "51°36'20.0952\"N, 0°4'5.3904\"W")
    details = app_module.parse_location_details(text)
    assert details['what3words'] == 'event.jacket.tribune'
    assert details['dms'] == "51°36'20.0952\"N, 0°4'5.3904\"W"
    assert app_module.parse_location_details('51.6, -0.07') == {'what3words': '', 'dms': ''}


def test_score_reveals_answer_details(client, monkeypatch):
    target = {'id': '0', 'place': 'UK', 'prompt': 'Adele', 'lat': 51.6, 'lng': -0.07,
              'details': {'what3words': 'event.jacket.tribune', 'dms': "51°36'N, 0°4'W"}}
    monkeypatch.setattr(app_module, 'QUESTIONS_BY_ID', {'0': target})
    response = client.post('/api/score', json={'id': target['id'], 'lat': 0.0, 'lng': 0.0})
    data = response.get_json()
    assert data['prompt'] == target['prompt']
    assert data['what3words'] == target['details']['what3words']
    assert data['dms'] == target['details']['dms']
