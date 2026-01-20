# DevOps Improvements for MyCandidate

This document outlines recommended DevOps improvements for the MyCandidate codebase to enhance security, reliability, maintainability, and operational excellence.

## Security Improvements

### 1. Remove Hardcoded Security Bypasses

**Current Issue**: 
```python
# In main/app.py line 28
app.config['WTF_CSRF_ENABLED'] = False
```

**Recommendation**:
- Remove this line or make it environment-specific
- Enable CSRF protection in production:
```python
app.config['WTF_CSRF_ENABLED'] = os.environ.get('WTF_CSRF_ENABLED', 'True').lower() == 'true'
```

### 2. Improve Secret Management

**Current Issue**: Default secret key in code
```python
# In main/app.py line 8
app.secret_key = os.environ.get('SECRET_KEY', 'SECRET_KEY')
```

**Recommendation**:
- Require SECRET_KEY as environment variable (fail if not set in production)
- Use AWS Secrets Manager or HashiCorp Vault for secret storage
- Implement secret rotation

```python
import secrets
import sys

secret_key = os.environ.get('SECRET_KEY')
if not secret_key:
    if app.config['ENV'] == 'production':
        app.logger.error('SECRET_KEY environment variable is required in production')
        sys.exit(1)
    else:
        app.logger.warning('Using generated secret key for development')
        secret_key = secrets.token_hex(32)

app.secret_key = secret_key
```

### 3. Implement Proper Redis TLS Verification

**Current Issue**: 
```python
# In main/redis.py line 7
redis_client = redis.StrictRedis.from_url(redis_url, ssl_cert_reqs=None)
```

**Recommendation**:
- Enable SSL certificate verification in production
- Use proper SSL context configuration

```python
import ssl

if app.config['ENV'] == 'production':
    ssl_context = ssl.create_default_context()
    redis_client = redis.StrictRedis.from_url(
        redis_url, 
        ssl=True,
        ssl_cert_reqs=ssl.CERT_REQUIRED,
        ssl_ca_certs=None  # Use system CA bundle
    )
else:
    redis_client = redis.StrictRedis.from_url(redis_url, ssl_cert_reqs=None)
```

### 4. SQL Injection Prevention

**Current Issue**: Dynamic SQL queries with string formatting
```python
# In main/decorators.py
retrieve_query = f"""SELECT * FROM candidates
        WHERE {code} = :form_id
        AND candidate_type = :candidate_type
    """
```

**Recommendation**:
- Validate `code` against a whitelist of allowed column names
- Use parameterized queries (already done, but validate inputs)

```python
ALLOWED_LOCATOR_FIELDS = ['ward_id', 'ward_code', 'ward_name', 'province_id', 'municipality_id']

def validate_locator_field(field_name):
    """Validate that field_name is in the allowed list"""
    if field_name not in ALLOWED_LOCATOR_FIELDS:
        raise ValueError(f"Invalid locator field: {field_name}")
    return field_name

# Usage
code = validate_locator_field(code)
retrieve_query = text(f"""
    SELECT * FROM candidates
    WHERE {code} = :form_id
    AND candidate_type = :candidate_type
""")
```

### 5. Add Rate Limiting

**Recommendation**: Implement rate limiting to prevent abuse

```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

@app.route('/api/v1/wards/<ward_id>/candidates')
@limiter.limit("100 per hour")
def get_wards_candidates(ward_id):
    # ... existing code
```

## Configuration Management

### 6. Implement 12-Factor App Configuration

**Current Issue**: Configuration mixed between code and config files

**Recommendation**:
- Use environment variables for all configuration
- Provide sensible defaults for development
- Fail fast if required production configs are missing

```python
# main/config/__init__.py
import os
from functools import lru_cache

@lru_cache()
def get_config():
    env = os.environ.get('FLASK_ENV', 'development')
    
    config = {
        'DEBUG': os.environ.get('DEBUG', 'False').lower() == 'true',
        'DATABASE_URL': os.environ.get('DATABASE_URL'),
        'REDIS_URL': os.environ.get('REDIS_URL'),
        'SECRET_KEY': os.environ.get('SECRET_KEY'),
        'LOG_LEVEL': os.environ.get('LOG_LEVEL', 'INFO'),
    }
    
    # Validate required configs in production
    if env == 'production':
        required = ['DATABASE_URL', 'REDIS_URL', 'SECRET_KEY']
        missing = [key for key in required if not config.get(key)]
        if missing:
            raise ValueError(f"Missing required config: {', '.join(missing)}")
    
    return config
```

### 7. Structured Logging

**Current Issue**: Basic logging configuration

**Recommendation**: Implement structured logging with JSON format

```python
import logging
import json
from pythonjsonlogger import jsonlogger

def setup_logging():
    log_level = os.environ.get('LOG_LEVEL', 'INFO')
    
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level))
    
    handler = logging.StreamHandler()
    formatter = jsonlogger.JsonFormatter(
        '%(asctime)s %(name)s %(levelname)s %(message)s'
    )
    handler.setFormatter(formatter)
    root_logger.addHandler(handler)
    
    return root_logger

logger = setup_logging()
```

## Database Improvements

### 8. Connection Pooling

**Recommendation**: Configure SQLAlchemy connection pooling properly

```python
# In main/app.py
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_size': 10,
    'pool_recycle': 3600,
    'pool_pre_ping': True,
    'max_overflow': 20,
    'connect_args': {
        'connect_timeout': 10,
        'application_name': 'mycandidate'
    }
}
```

### 9. Database Migration Strategy

**Current Issue**: Migrations run manually

**Recommendation**:
- Automate migrations in CI/CD pipeline
- Add migration validation step
- Implement rollback procedures

```yaml
# In CI/CD pipeline
- name: Run database migrations
  run: |
    alembic upgrade head
    alembic check  # Validate migration state
```

### 10. Read Replica Support

**Recommendation**: Configure read replicas for read-heavy queries

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Primary (write) database
write_engine = create_engine(DATABASE_URL)

# Read replica
read_replica_url = os.environ.get('DATABASE_READ_REPLICA_URL', DATABASE_URL)
read_engine = create_engine(read_replica_url)

# Use read replica for read-only queries
def get_read_session():
    return sessionmaker(bind=read_engine)()

def get_write_session():
    return sessionmaker(bind=write_engine)()
```

## Application Improvements

### 11. Health Check Enhancements

**Recommendation**: Add more comprehensive health checks

```python
@app.route('/healthz', methods=['GET'])
def health_check():
    """Enhanced health check with dependency checks"""
    checks = {
        'status': 'healthy',
        'service': 'mycandidate-api',
        'checks': {}
    }
    
    # Database check
    try:
        db.session.execute(text('SELECT 1'))
        checks['checks']['database'] = 'healthy'
    except Exception as e:
        checks['checks']['database'] = f'unhealthy: {str(e)}'
        checks['status'] = 'unhealthy'
    
    # Redis check
    try:
        redis_client.ping()
        checks['checks']['redis'] = 'healthy'
    except Exception as e:
        checks['checks']['redis'] = f'unhealthy: {str(e)}'
        checks['status'] = 'degraded'  # Redis failure is not critical
    
    status_code = 200 if checks['status'] == 'healthy' else 503
    return jsonify(checks), status_code
```

### 12. API Versioning

**Recommendation**: Implement proper API versioning strategy

```python
# Use Flask Blueprint for API versioning
from flask import Blueprint

api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')

@api_v1.route('/wards/<ward_id>/candidates', methods=['GET'])
def get_wards_candidates(ward_id):
    # ... existing code

app.register_blueprint(api_v1)
```

### 13. Request ID Tracking

**Recommendation**: Add request ID for tracing

```python
import uuid
from flask import g, request

@app.before_request
def before_request():
    g.request_id = request.headers.get('X-Request-ID', str(uuid.uuid4()))

@app.after_request
def after_request(response):
    response.headers['X-Request-ID'] = g.request_id
    return response
```

## Monitoring and Observability

### 14. Application Metrics

**Recommendation**: Expose Prometheus metrics

```python
from prometheus_client import Counter, Histogram, generate_latest

REQUEST_COUNT = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint', 'status'])
REQUEST_LATENCY = Histogram('http_request_duration_seconds', 'HTTP request latency')

@app.route('/metrics')
def metrics():
    return generate_latest(), 200, {'Content-Type': 'text/plain'}

@app.before_request
def before_request():
    g.start_time = time.time()

@app.after_request
def after_request(response):
    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=request.endpoint,
        status=response.status_code
    ).inc()
    REQUEST_LATENCY.observe(time.time() - g.start_time)
    return response
```

### 15. Distributed Tracing

**Recommendation**: Implement distributed tracing with OpenTelemetry

```python
from opentelemetry import trace
from opentelemetry.instrumentation.flask import FlaskInstrumentor

FlaskInstrumentor().instrument_app(app)
```

## Caching Improvements

### 16. Cache Invalidation Strategy

**Recommendation**: Implement proper cache invalidation

```python
def invalidate_ward_cache(ward_id):
    """Invalidate cache for specific ward"""
    cache_keys = [
        f'ward_candidates:{ward_id}',
        'cached_candidates'  # Global cache
    ]
    for key in cache_keys:
        redis_client.delete(key)

# Call after data updates
def update_candidate_data(ward_id, data):
    # Update database
    # ...
    # Invalidate cache
    invalidate_ward_cache(ward_id)
```

### 17. Cache Warming

**Recommendation**: Implement cache warming for popular wards

```python
def warm_cache_for_popular_wards():
    """Pre-load cache for frequently accessed wards"""
    popular_wards = get_popular_wards()  # From analytics
    for ward_id in popular_wards:
        get_cached_data_or_fetch(ward_id, db, 'ward')
```

## Error Handling

### 18. Centralized Error Handling

**Recommendation**: Implement consistent error responses

```python
from flask import jsonify

class APIError(Exception):
    def __init__(self, message, status_code=400):
        self.message = message
        self.status_code = status_code

@app.errorhandler(APIError)
def handle_api_error(error):
    return jsonify({'error': error.message}), error.status_code

@app.errorhandler(404)
def handle_not_found(error):
    return jsonify({'error': 'Resource not found'}), 404

@app.errorhandler(500)
def handle_internal_error(error):
    app.logger.error(f'Internal error: {str(error)}')
    return jsonify({'error': 'Internal server error'}), 500
```

## Performance Improvements

### 19. Database Query Optimization

**Recommendation**: Add database indexes

```python
# In Alembic migration
def upgrade():
    op.create_index('idx_candidates_ward_id', 'candidates', ['ward_id'])
    op.create_index('idx_candidates_type', 'candidates', ['candidate_type'])
    op.create_index('idx_candidates_locator', 'candidates', ['locator'])
```

### 20. Async Task Processing

**Recommendation**: Use Celery for background tasks

```python
from celery import Celery

celery = Celery('mycandidate', broker=REDIS_URL)

@celery.task
def warm_cache_async(ward_id):
    get_cached_data_or_fetch(ward_id, db, 'ward')
```

## Documentation

### 21. API Documentation with OpenAPI/Swagger

**Recommendation**: Add OpenAPI/Swagger documentation

```python
from flask_swagger_ui import get_swaggerui_blueprint

SWAGGER_URL = '/api/docs'
API_URL = '/api/swagger.json'

swaggerui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL,
    API_URL,
    config={'app_name': "MyCandidate API"}
)

app.register_blueprint(swaggerui_blueprint, url_prefix=SWAGGER_URL)
```

## Testing Improvements

### 22. Integration Tests

**Recommendation**: Add integration tests with test containers

```python
import pytest
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

@pytest.fixture(scope='session')
def postgres_container():
    with PostgresContainer('postgres:12') as postgres:
        yield postgres

@pytest.fixture(scope='session')
def redis_container():
    with RedisContainer('redis:7') as redis:
        yield redis
```

### 23. Load Testing

**Recommendation**: Add load testing with Locust or k6

```python
# locustfile.py
from locust import HttpUser, task, between

class MyCandidateUser(HttpUser):
    wait_time = between(1, 3)
    
    @task
    def get_wards_candidates(self):
        self.client.get('/api/v1/wards/12345/candidates')
```

## Summary

These improvements focus on:

1. **Security**: Remove hardcoded secrets, enable CSRF, implement rate limiting
2. **Reliability**: Better error handling, health checks, connection pooling
3. **Observability**: Structured logging, metrics, distributed tracing
4. **Performance**: Database optimization, caching strategies, async processing
5. **Maintainability**: Better configuration management, API versioning, documentation

Priority should be given to security improvements (#1-5) and configuration management (#6) before deploying to production.
