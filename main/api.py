"""
REST API endpoints for MyCandidate application
"""
from flask import jsonify, request
from sqlalchemy import text
from .app import app, db
from .decorators import get_candidates


@app.route('/healthz', methods=['GET'])
def health_check():
    """
    Health check endpoint for container orchestration and load balancers.
    Returns 200 OK if the application is running.
    """
    try:
        # Basic health check - verify database connectivity
        db.session.execute(text('SELECT 1'))
        return jsonify({
            'status': 'healthy',
            'service': 'mycandidate-api'
        }), 200
    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e)
        }), 503


@app.route('/api/v1/wards/<ward_id>/candidates', methods=['GET'])
def get_wards_candidates(ward_id):
    """
    Get all candidates standing for election in a specified ward.
    
    This endpoint dynamically discovers ward-related fields from the candidates
    table's locator metadata and queries candidates accordingly.
    
    Args:
        ward_id (str): The ward identifier to filter candidates by
        
    Returns:
        JSON array of candidate records matching the ward_id.
        Returns empty array [] if no candidates found (200 status).
        
    Example Response:
        [
            {
                "candidate_type": "ward",
                "ward_id": "12345",
                "ward_name": "Ward 1",
                "party": "Party Name",
                "orderno": "1",
                "surname": "Doe",
                "name": "John",
                ...
            },
            ...
        ]
    """
    try:
        # Get all distinct candidate types and their locator fields
        distinct_types_query = text("""
            SELECT DISTINCT candidate_type, locator FROM candidates
        """)
        distinct_types_result = db.session.execute(distinct_types_query)
        
        all_candidates = []
        
        # Iterate through each candidate type to find ward-related fields
        for row in distinct_types_result:
            candidate_type = row[0]
            locator_str = row[1]
            
            if not locator_str:
                continue
                
            # Parse locator string (format: "{field1,field2,...}")
            locator_fields = locator_str.strip("{}").split(',')
            
            # Find ward-related field (case-insensitive match)
            ward_field = None
            for field in locator_fields:
                field_clean = field.strip().lower()
                if 'ward' in field_clean:
                    ward_field = field.strip()
                    break
            
            # If ward field found, query candidates for this ward_id
            if ward_field:
                retrieve_query = text(f"""
                    SELECT * FROM candidates
                    WHERE {ward_field} = :ward_id
                    AND candidate_type = :candidate_type
                """)
                params = {'ward_id': ward_id, 'candidate_type': candidate_type}
                result = db.session.execute(retrieve_query, params)
                
                # Convert rows to dictionaries
                column_names = result.keys()
                for row in result:
                    row_dict = dict(zip(column_names, row))
                    all_candidates.append(row_dict)
        
        # Return JSON array (empty if no matches)
        return jsonify(all_candidates), 200
        
    except Exception as e:
        # Log error in production (using app.logger)
        app.logger.error(f"Error fetching candidates for ward {ward_id}: {str(e)}")
        return jsonify({
            'error': 'Internal server error',
            'message': 'Failed to retrieve candidates'
        }), 500
