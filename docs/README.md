# MyCandidate Technical Test Documentation

This directory contains all documentation and deliverables for the DevOps technical test.

## Deliverables Overview

### 1. Containerization
- **Dockerfile**: Production-grade multi-stage Dockerfile with security best practices
- **docker-compose.yml**: Sample compose file with web, PostgreSQL, and Redis services
- **.dockerignore**: Optimized Docker build context

### 2. API Extension
- **API Endpoint**: `GET /api/v1/wards/<ward_id>/candidates`
  - Implementation: `main/api.py`
  - Documentation: `api.md`
  - Unit Tests: `tests/test_api_wards_candidates.py`
- **Health Check**: `GET /healthz` endpoint for container orchestration

### 3. AWS Architecture
- **Architecture Diagram**: `architecture-eks.drawio` (source) and `architecture-eks.png` (export)
- **Architecture Documentation**: `architecture.md`
  - EKS cluster design
  - Networking architecture
  - Security best practices
  - Scaling considerations
  - Instance sizing recommendations

### 4. CI/CD Pipeline
- **CI/CD Documentation**: `cicd.md`
  - GitHub Actions workflow
  - AWS ECR integration
  - EKS deployment strategy
  - OIDC authentication setup
  - Security scanning integration

### 5. Bonus: DevOps Improvements
- **Improvements Document**: `devops-improvements.md`
  - Security enhancements
  - Configuration management
  - Monitoring and observability
  - Performance optimizations

## Quick Start

### Running with Docker Compose

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f web

# Stop services
docker-compose down
```

### Testing the API

```bash
# Health check
curl http://localhost:5000/healthz

# Get candidates for a ward
curl http://localhost:5000/api/v1/wards/12345/candidates
```

### Running Tests

```bash
# Install dependencies
pip install -r requirements.txt

# Run tests
pytest tests/ -v

# Run specific API tests
pytest tests/test_api_wards_candidates.py -v
```

## Documentation Files

| File | Description |
|------|-------------|
| `api.md` | Complete API documentation with examples |
| `architecture.md` | AWS EKS architecture design and rationale |
| `cicd.md` | CI/CD pipeline implementation guide |
| `devops-improvements.md` | Recommended improvements for the codebase |
| `DIAGRAM_INSTRUCTIONS.md` | Instructions for exporting the architecture diagram |

## Architecture Diagram

To view and export the architecture diagram:

1. Open `architecture-eks.drawio` in [draw.io](https://app.diagrams.net/)
2. Follow instructions in `DIAGRAM_INSTRUCTIONS.md` to export as PNG
3. The diagram shows the complete EKS architecture with networking, security, and scaling components

## Key Features

### Security
- Non-root container user
- Multi-stage Docker builds
- Secrets management via environment variables
- Network isolation
- TLS/SSL encryption

### Scalability
- Horizontal Pod Autoscaling (HPA)
- Cluster autoscaling
- Database read replicas
- Redis caching strategy

### Reliability
- Multi-AZ deployment
- Health checks at multiple levels
- Automatic failover
- Rolling updates

### Observability
- Structured logging
- Health check endpoints
- Metrics collection
- Distributed tracing support

## Next Steps

1. **Review Architecture**: Read `architecture.md` for detailed design decisions
2. **Set Up CI/CD**: Follow `cicd.md` to implement the deployment pipeline
3. **Apply Improvements**: Review `devops-improvements.md` for production readiness
4. **Export Diagram**: Use `DIAGRAM_INSTRUCTIONS.md` to create the PNG diagram

## Contact

For questions or clarifications, please contact: wasim@opencitieslab.org
