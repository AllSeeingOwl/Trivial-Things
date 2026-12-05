import pytest
from where_in_the_world_app import app as flask_app, question_in_region, REGIONS_BY_ID, normalise_place
import where_in_the_world_app as app_module

MOCK = [
    {"id": "1", "prompt": "Adele", "place": "UK", "lat": 51.6, "lng": -0.07},
    {"id": "2", "prompt": "Eiffel", "place": "France", "lat": 48.86, "lng": 2.29},
    {"id": "3", "prompt": "Liberty", "place": "The U.S.A.", "lat": 40.69, "lng": -74.04},
    {"id": "4", "prompt": "Table Mountain", "place": "", "lat": -33.96, "lng": 18.40},
]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(app_module, 'QUESTIONS', MOCK)
    flask_app.config['TESTING'] = True
    with flask_app.test_client() as c:
        yield c


def test_normalise_place():
    assert normalise_place(' The U.S.A. ') == 'usa'
    assert normalise_place('United  Kingdom') == 'united kingdom'


def test_country_places_belong_to_country_and_continent():
    uk_q = MOCK[0]
    assert question_in_region(uk_q, REGIONS_BY_ID['uk'])
    assert question_in_region(uk_q, REGIONS_BY_ID['europe'])
    assert question_in_region(uk_q, REGIONS_BY_ID['world'])
    assert not question_in_region(uk_q, REGIONS_BY_ID['usa'])
    # France is in Europe but not in the UK, even though it's close by.
    assert not question_in_region(MOCK[1], REGIONS_BY_ID['uk'])
    assert question_in_region(MOCK[2], REGIONS_BY_ID['usa'])
    assert question_in_region(MOCK[2], REGIONS_BY_ID['north-america'])


def test_unknown_place_falls_back_to_coordinates():
    assert question_in_region(MOCK[3], REGIONS_BY_ID['africa'])
    assert not question_in_region(MOCK[3], REGIONS_BY_ID['europe'])


def test_questions_filtered_by_region(client):
    data = client.get('/api/questions?count=10&region=europe').get_json()
    assert sorted(q['id'] for q in data) == ['1', '2']
    data = client.get('/api/questions?count=10&region=uk').get_json()
    assert [q['id'] for q in data] == ['1']
    data = client.get('/api/questions?count=10').get_json()
    assert len(data) == 4


def test_unknown_region_rejected(client):
    assert client.get('/api/questions?region=mars').status_code == 400


def test_regions_endpoint_counts(client):
    counts = {r['id']: r['count'] for r in client.get('/api/regions').get_json()}
    assert counts['world'] == 4
    assert counts['europe'] == 2
    assert counts['asia'] == 0


def test_start_screen_lists_map_areas(client):
    html = client.get('/').get_data(as_text=True)
    assert 'id="region-select"' in html
    assert 'Europe (2 places)' in html
    # Areas with no questions can't be picked.
    assert 'disabled>Asia (0 places)' in html


def test_city_matches_by_coordinates_even_with_country_place():
    # Place column says "UK", but it's in Tottenham, so it counts for London too.
    assert question_in_region(MOCK[0], REGIONS_BY_ID['london'])
    assert question_in_region(MOCK[2], REGIONS_BY_ID['new-york'])
    assert not question_in_region(MOCK[1], REGIONS_BY_ID['london'])


def test_city_place_name_counts_for_city_country_and_continent():
    q = {"id": "9", "prompt": "Big Ben", "place": "London", "lat": 51.5007, "lng": -0.1246}
    assert question_in_region(q, REGIONS_BY_ID['london'])
    assert question_in_region(q, REGIONS_BY_ID['uk'])
    assert question_in_region(q, REGIONS_BY_ID['europe'])
    assert not question_in_region(q, REGIONS_BY_ID['paris'])


def test_cities_listed_in_their_own_group(client):
    html = client.get('/').get_data(as_text=True)
    assert '<optgroup label="Cities">' in html
    assert 'London (1 place)' in html
    assert client.get('/api/questions?region=london&count=5').get_json()[0]['id'] == '1'
