# MyCandidate API Documentation

## Overview

This document describes the REST API endpoints available in the MyCandidate application.

## Base URL

All API endpoints are prefixed with `/api/v1/`.

## Endpoints

### Health Check

**GET** `/healthz`

Returns the health status of the application. Used by container orchestration systems and load balancers for health checks.

**Response:**

```json
{
  "status": "healthy",
  "service": "mycandidate-api"
}
```

**Status Codes:**
- `200 OK` - Application is healthy
- `503 Service Unavailable` - Application is unhealthy (database connectivity issues)

---

### Get Candidates by Ward

**GET** `/api/v1/wards/{ward_id}/candidates`

Returns a JSON array of all candidates standing for election in the specified ward.

**Path Parameters:**

| Parameter | Type | Description | Required |
|-----------|------|-------------|----------|
| `ward_id` | string | The ward identifier to filter candidates by | Yes |

**How It Works:**

The endpoint dynamically discovers ward-related fields from the `candidates` table's `locator` metadata. The `locator` field contains a comma-separated list of field names (e.g., `{ward_id,ward_name}`). The endpoint:

1. Queries all distinct `candidate_type` and `locator` combinations
2. Identifies fields containing "ward" (case-insensitive) in the locator
3. Filters candidates where the ward field matches the provided `ward_id`
4. Returns all matching candidates across all candidate types

**Response:**

Returns a JSON array of candidate objects. Each candidate object contains all fields from the `candidates` table for that record.

**Sample Response:**

```json
[
  {
    "candidate_type": "ward",
    "ward_id": "12345",
    "ward_name": "Ward 1 - Central",
    "party": "Democratic Alliance",
    "orderno": "1",
    "surname": "Smith",
    "name": "John",
    "gender": "Male",
    "race": "White",
    "locator": "{ward_id,ward_name}"
  },
  {
    "candidate_type": "ward",
    "ward_id": "12345",
    "ward_name": "Ward 1 - Central",
    "party": "African National Congress",
    "orderno": "2",
    "surname": "Mthembu",
    "name": "Thabo",
    "gender": "Male",
    "race": "Black",
    "locator": "{ward_id,ward_name}"
  }
]
```

**Empty Response:**

If no candidates are found for the specified ward, an empty array is returned:

```json
[]
```

**Status Codes:**
- `200 OK` - Request successful (may return empty array if no candidates found)
- `500 Internal Server Error` - Server error occurred

**Error Response:**

```json
{
  "error": "Internal server error",
  "message": "Failed to retrieve candidates"
}
```

**Example Usage:**

```bash
# Get candidates for ward "12345"
curl http://localhost:5000/api/v1/wards/12345/candidates

# Get candidates for ward "Ward-01"
curl http://localhost:5000/api/v1/wards/Ward-01/candidates
```

**Notes:**

- The endpoint searches across all `candidate_type` values in the database
- Field names in the response depend on the schema defined in the source data
- Ward field matching is case-insensitive (e.g., "ward_id", "Ward_ID", "WARD_ID" all match)
- The endpoint returns candidates from all candidate types that have ward-related fields
