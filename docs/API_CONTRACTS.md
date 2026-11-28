# API Contract Specifications

**Base URL:** `/api/v1`  
**Content-Type:** `application/json`  
**Auth:** Bearer token in `Authorization` header (Firebase ID token) unless marked Public

---

## Standard Error Response Body

All non-2xx responses follow this structure:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable description",
    "details": [
      {"field": "field_name", "issue": "validation message"}
    ],
    "request_id": "uuid"
  }
}
```

**Error Codes:**
- `VALIDATION_ERROR` (422) — Request body validation failed
- `UNAUTHENTICATED` (401) — Missing or invalid token
- `FORBIDDEN` (403) — Valid token but insufficient permissions
- `PROFILE_REQUIRED` (403) — User must complete onboarding first
- `NOT_FOUND` (404) — Resource does not exist or user does not own it
- `METHOD_NOT_ALLOWED` (405) — HTTP method not allowed for this resource; includes `Allow` header
- `PAYLOAD_TOO_LARGE` (413) — Request body exceeds 1 MB limit
- `RATE_LIMITED` (429) — Too many requests, includes `Retry-After` header
- `INTERNAL_ERROR` (500) — Server error, details logged internally
- `PRICE_UNAVAILABLE` (503) — No gold price data available (seed DB first)
- `SERVICE_UNAVAILABLE` (503) — Service temporarily unavailable

---

## Endpoint Index

| Method | Path | Auth | Release | Status |
|--------|------|------|---------|--------|
| GET | /health | Public | R1 | Implemented in Step 1.2 |
| GET | /health/ready | Public | R1 | Implemented in Step 1.2 |
| POST | /auth/sync | User | R1 | Not implemented |
| GET | /profile | User | R1 | Not implemented |
| POST | /profile | User | R1 | Not implemented |
| PUT | /profile | User | R1 | Not implemented |
| GET | /market/gold/current | User | R1 | Not implemented |
| GET | /market/gold/history | User | R1 | Not implemented |
| POST | /portfolio/holdings | User | R1 | Not implemented |
| GET | /portfolio/holdings | User | R1 | Not implemented |
| GET | /portfolio/summary | User | R1 | Not implemented |
| DELETE | /portfolio/holdings/{id} | User | R1 | Not implemented |
| POST | /chat/sessions | User | R1 | Not implemented |
| GET | /chat/sessions | User | R1 | Not implemented |
| GET | /chat/sessions/{id}/messages | User | R1 | Not implemented |
| POST | /chat/message | User | R1 | Not implemented |
| DELETE | /chat/sessions/{id} | User | R1 | Not implemented |

---

## Contract Entry Template

```
### <METHOD> /api/v1/<path>   — Auth: <public|user|admin> — Release: R<n>

**Description:** <One sentence>

**Request:**
<JSON example or "No body">

**Response 200:**
<JSON example>

**Errors:**
- <code> (<status>) — <when>

**Notes:**
<Pagination, idempotency, rate limits, etc.>

**Status:** <Not implemented | Implemented in Step X.Y | Verified>
```

---

## Detailed Contracts

*(Contracts will be filled in as endpoints are implemented starting from Step 1.2)*

---

### GET /api/v1/health   — Auth: Public — Release: R1

**Description:** Basic health check without database access.

**Request:** None

**Response 200:**
```json
{"status": "ok"}
```

**Errors:** None (always 200)

**Status:** Implemented in Step 1.2

---

### GET /api/v1/health/ready   — Auth: Public — Release: R1

**Description:** Readiness check with pluggable component checks. Must respond within up to about 7 seconds when the database host resolves to two addresses (for example localhost: ::1 and 127.0.0.1, 3 s connect timeout each) even if components are unreachable.

**Request:** None

**Response 200:**
```json
{"status": "ok", "checks": {"database": "ok"}}
```

**Response 503:**
```json
{
  "error": {
    "code": "SERVICE_UNAVAILABLE",
    "message": "One or more components are not ready",
    "details": [
      {"field": "component", "issue": "database check failed"}
    ],
    "request_id": "uuid"
  }
}
```

**Errors:**
- `SERVICE_UNAVAILABLE` (503) if any component check fails or times out

**Notes:**
- Response time bounded to up to about 7 seconds when the database host resolves to two addresses (database connect timeout: 3s per address)
- Additional checks (vector store) will be registered in later steps
- Failed check names appear in details; no connection credentials are exposed

**Status:** Implemented in Step 1.2

---

*(Additional endpoint contracts will be documented in their respective implementation steps)*
