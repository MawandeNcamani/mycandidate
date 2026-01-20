"""
Unit tests for the /api/v1/wards/<ward_id>/candidates endpoint
"""
import pytest
from sqlalchemy import text
from app import app, db


def test_get_wards_candidates_endpoint(client):
    """
    Test the GET /api/v1/wards/<ward_id>/candidates endpoint.
    
    This test:
    1. Creates a minimal candidates table with ward-related fields
    2. Inserts test candidate data
    3. Calls the API endpoint
    4. Validates the response format and filtering
    """
    with app.app_context():
        # Create candidates table with ward-related schema
        create_table_query = text("""
            CREATE TABLE IF NOT EXISTS candidates (
                candidate_type TEXT,
                locator TEXT,
                ward_id TEXT,
                ward_name TEXT,
                party TEXT,
                orderno TEXT,
                surname TEXT,
                name TEXT,
                gender TEXT,
                race TEXT
            )
        """)
        db.session.execute(create_table_query)
        db.session.commit()
        
        # Insert test data
        test_candidates = [
            {
                'candidate_type': 'ward',
                'locator': '{ward_id,ward_name}',
                'ward_id': '12345',
                'ward_name': 'Ward 1 - Central',
                'party': 'Democratic Alliance',
                'orderno': '1',
                'surname': 'Smith',
                'name': 'John',
                'gender': 'Male',
                'race': 'White'
            },
            {
                'candidate_type': 'ward',
                'locator': '{ward_id,ward_name}',
                'ward_id': '12345',
                'ward_name': 'Ward 1 - Central',
                'party': 'African National Congress',
                'orderno': '2',
                'surname': 'Mthembu',
                'name': 'Thabo',
                'gender': 'Male',
                'race': 'Black'
            },
            {
                'candidate_type': 'ward',
                'locator': '{ward_id,ward_name}',
                'ward_id': '67890',
                'ward_name': 'Ward 2 - North',
                'party': 'Economic Freedom Fighters',
                'orderno': '1',
                'surname': 'Dlamini',
                'name': 'Zanele',
                'gender': 'Female',
                'race': 'Black'
            }
        ]
        
        for candidate in test_candidates:
            insert_query = text("""
                INSERT INTO candidates (
                    candidate_type, locator, ward_id, ward_name, party,
                    orderno, surname, name, gender, race
                ) VALUES (
                    :candidate_type, :locator, :ward_id, :ward_name, :party,
                    :orderno, :surname, :name, :gender, :race
                )
            """)
            db.session.execute(insert_query, candidate)
        
        db.session.commit()
        
        # Test 1: Get candidates for ward_id "12345"
        response = client.get('/api/v1/wards/12345/candidates')
        assert response.status_code == 200
        
        data = response.get_json()
        assert isinstance(data, list)
        assert len(data) == 2  # Should return 2 candidates for ward 12345
        
        # Verify all returned candidates belong to ward 12345
        for candidate in data:
            assert candidate['ward_id'] == '12345'
            assert 'party' in candidate
            assert 'surname' in candidate
        
        # Verify specific candidates are present
        parties = [c['party'] for c in data]
        assert 'Democratic Alliance' in parties
        assert 'African National Congress' in parties
        
        # Test 2: Get candidates for ward_id "67890"
        response = client.get('/api/v1/wards/67890/candidates')
        assert response.status_code == 200
        
        data = response.get_json()
        assert isinstance(data, list)
        assert len(data) == 1  # Should return 1 candidate for ward 67890
        assert data[0]['ward_id'] == '67890'
        assert data[0]['party'] == 'Economic Freedom Fighters'
        
        # Test 3: Get candidates for non-existent ward
        response = client.get('/api/v1/wards/99999/candidates')
        assert response.status_code == 200
        
        data = response.get_json()
        assert isinstance(data, list)
        assert len(data) == 0  # Should return empty array


def test_health_check_endpoint(client):
    """
    Test the GET /healthz endpoint.
    """
    response = client.get('/healthz')
    assert response.status_code == 200
    
    data = response.get_json()
    assert data['status'] == 'healthy'
    assert data['service'] == 'mycandidate-api'


def test_get_wards_candidates_with_multiple_candidate_types(client):
    """
    Test that the endpoint correctly handles multiple candidate types
    with different locator configurations.
    """
    with app.app_context():
        # Create table
        create_table_query = text("""
            CREATE TABLE IF NOT EXISTS candidates (
                candidate_type TEXT,
                locator TEXT,
                ward_id TEXT,
                ward_code TEXT,
                party TEXT,
                surname TEXT
            )
        """)
        db.session.execute(create_table_query)
        db.session.commit()
        
        # Insert candidates with different locator formats
        test_data = [
            {
                'candidate_type': 'municipal',
                'locator': '{ward_id}',
                'ward_id': 'ABC123',
                'ward_code': None,
                'party': 'Party A',
                'surname': 'Candidate1'
            },
            {
                'candidate_type': 'provincial',
                'locator': '{ward_code,ward_id}',
                'ward_id': 'ABC123',
                'ward_code': 'WC-01',
                'party': 'Party B',
                'surname': 'Candidate2'
            }
        ]
        
        for candidate in test_data:
            insert_query = text("""
                INSERT INTO candidates (
                    candidate_type, locator, ward_id, ward_code, party, surname
                ) VALUES (
                    :candidate_type, :locator, :ward_id, :ward_code, :party, :surname
                )
            """)
            db.session.execute(insert_query, candidate)
        
        db.session.commit()
        
        # Test endpoint returns candidates from both types
        response = client.get('/api/v1/wards/ABC123/candidates')
        assert response.status_code == 200
        
        data = response.get_json()
        assert isinstance(data, list)
        assert len(data) == 2  # Should return candidates from both types
        
        # Verify both candidate types are represented
        candidate_types = [c['candidate_type'] for c in data]
        assert 'municipal' in candidate_types
        assert 'provincial' in candidate_types
