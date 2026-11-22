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
- `PROFILE_EXISTS` (409) — Profile already created, use PUT to update
- `RATE_LIMITED` (429) — Too many requests, includes `Retry-After` header
- `PRICE_UNAVAILABLE` (503) — No gold price data available (seed DB first)
- `INTERNAL_ERROR` (500) — Server error, details logged internally

---

## Endpoint Index

| Method | Path | Auth | Release | Status |
|--------|------|------|---------|--------|
| GET | /health | Public | R1 | Not implemented |
| GET | /health/ready | Public | R1 | Not implemented |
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

### GET /health   — Auth: Public — Release: R1

**Description:** Liveness probe for orchestrator health checks.

**Request:** None

**Response 200:**
```json
{"status": "ok"}
```

**Errors:** None (always 200)

**Status:** Not implemented

---

### GET /health/ready   — Auth: Public — Release: R1

**Description:** Readiness probe checking database and vector store connectivity.

**Request:** None

**Response 200:**
```json
{"status": "ready", "database": "connected", "vector_store": "connected"}
```

**Response 503:**
```json
{"status": "not_ready", "database": "connected", "vector_store": "unavailable"}
```

**Errors:**
- 503 if any dependency is unavailable

**Status:** Not implemented

---

*(Additional endpoint contracts will be documented in their respective implementation steps)*
