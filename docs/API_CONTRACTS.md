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
| POST | /auth/sync | User | R1 | Implemented in Step 1.4 |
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

### POST /api/v1/auth/sync   — Auth: User — Release: R1

**Description:** Sync Firebase user with backend database. Creates user if new, updates email/name if existing. Returns user info and profile status.

**Request:**
No body. Token is provided in `Authorization` header.

**Headers:**
```
Authorization: Bearer <firebase-id-token>
```

**Response 200:**
```json
{
  "user_id": "uuid",
  "email": "user@example.com",
  "role": "USER",
  "has_profile": false
}
```

**Response 401:**
```json
{
  "error": {
    "code": "UNAUTHENTICATED",
    "message": "Authentication is required",
    "request_id": "uuid"
  }
}
```
Includes `WWW-Authenticate: Bearer` header.

**Response 503:**
```json
{
  "error": {
    "code": "SERVICE_UNAVAILABLE",
    "message": "The service is temporarily unavailable",
    "request_id": "uuid"
  }
}
```
Returned when Firebase public key fetch fails.

**Errors:**
- `UNAUTHENTICATED` (401) — Missing, invalid, expired, or malformed token; also returned if token scheme is not Bearer
- `SERVICE_UNAVAILABLE` (503) — Cannot verify token due to network/provider error

**Notes:**
- This is the only endpoint that creates users
- Role is always USER on creation; ADMIN is assigned manually in PostgreSQL
- email and full_name are updated on each sync if changed in Firebase
- role is never modified by sync
- has_profile indicates whether user has completed financial onboarding
- Response never contains auth_uid (internal field)

**Protected Endpoint Notes (applies to all User/Admin endpoints):**
- Missing `Authorization` header → 401 UNAUTHENTICATED
- Scheme other than "Bearer" (case-insensitive) → 401 UNAUTHENTICATED
- Empty or invalid token → 401 UNAUTHENTICATED
- Valid token but user not synced → 401 UNAUTHENTICATED (must call /auth/sync first)
- User lacks required role → 403 FORBIDDEN

**Status:** Implemented in Step 1.4

---

*(Additional endpoint contracts will be documented in their respective implementation steps)*

## Profile

### GET /api/v1/profile   — Auth: User — Release: R1

**Description:** Returns the authenticated user's saved financial profile plus computed metrics. A user can only ever read their own profile; the owner is taken from the verified token, never from the request.

**Request:** No body.

**Headers:**
```
Authorization: Bearer <firebase-id-token>
```

**Response 200:**
```json
{
  "monthly_income": "200000.00",
  "monthly_expenses": "100000.00",
  "dependents": 2,
  "existing_savings": "500000.00",
  "risk_tolerance": "MODERATE",
  "horizon": "LONG_TERM",
  "investable_surplus": "100000.00",
  "recommended_emergency_reserve": "400000.00",
  "emergency_ratio": "1.25",
  "liquidity_priority": false,
  "updated_at": "2026-11-30T12:00:00Z"
}
```

**Response 404:**
```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "The requested resource was not found",
    "request_id": "uuid"
  }
}
```

**Errors:**
- `UNAUTHENTICATED` (401) — Missing, invalid or non-Bearer token; also when the token is valid but the user has not called `/auth/sync`
- `NOT_FOUND` (404) — The user has not completed onboarding yet

**Status:** Implemented in Step 1.5

---

### PUT /api/v1/profile   — Auth: User — Release: R1

**Description:** Creates or fully replaces the authenticated user's financial profile and returns the saved profile with recomputed metrics. This is a full replacement: every field is required and partial updates are not supported.

**Request:**
```json
{
  "monthly_income": "200000",
  "monthly_expenses": "100000",
  "dependents": 2,
  "existing_savings": "500000",
  "risk_tolerance": "MODERATE",
  "horizon": "LONG_TERM"
}
```

**Validation:**

| Field | Type | Rule |
|---|---|---|
| monthly_income | Decimal PKR | greater than 0, at most 100,000,000 |
| monthly_expenses | Decimal PKR | 0 or more, at most 100,000,000; may exceed income |
| dependents | Integer | 0 to 20 |
| existing_savings | Decimal PKR | 0 or more, at most 10,000,000,000 |
| risk_tolerance | Enum | CONSERVATIVE, MODERATE, GROWTH |
| horizon | Enum | SHORT_TERM, MEDIUM_TERM, LONG_TERM |

Unknown fields are rejected. Money may be sent as a JSON string or number and is always returned as a string.

**Response 200:** Same body as `GET /api/v1/profile`. Returned both for the first save and for later replacements.

**Response 422:**
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request data is invalid or incomplete",
    "details": [
      {"field": "monthly_income", "issue": "Input should be greater than 0"}
    ],
    "request_id": "uuid"
  }
}
```

**Errors:**
- `UNAUTHENTICATED` (401) — As for `GET /api/v1/profile`
- `VALIDATION_ERROR` (422) — Any field missing, out of range, of the wrong type, or an unknown field present

**Computed metrics (exact Decimal; displayed rounded to 2 decimals, ROUND_HALF_UP):**
```
investable_surplus            = monthly_income - monthly_expenses
recommended_emergency_reserve = monthly_expenses * (3 + 0.5 * dependents)
emergency_ratio               = existing_savings / recommended_emergency_reserve
                                (null when recommended_emergency_reserve == 0)
liquidity_priority            = (investable_surplus <= 0)
                                OR (emergency_ratio is not null AND emergency_ratio < 1.0)
```

**Notes:**
- Money and ratios are JSON strings; `dependents` and `liquidity_priority` keep their native JSON types
- `liquidity_priority` is decided on the unrounded ratio, so a ratio that displays as `1.00` can still be `true`
- A negative `investable_surplus` is allowed and always sets `liquidity_priority`
- `POST /api/v1/profile` is not implemented in Step 1.5 and returns 405 METHOD_NOT_ALLOWED

**Status:** Implemented in Step 1.5

---

## Market

### GET /api/v1/market/gold/current   — Auth: User — Release: R1

**Description:** Returns the current indicative gold benchmark price in PKR with historical change analytics. Values are derived from the international USD spot price and the USD/PKR rate; they are not local dealer (sarafa) quotes. No forecasts or price targets are produced.

**Request:** No body.

**Headers:**
```
Authorization: Bearer <firebase-id-token>
```

**Response 200:**
```json
{
  "pkr_per_tola": "210000.00",
  "pkr_per_10g": "180044.18",
  "pkr_per_gram": "18004.42",
  "usd_per_oz": "2000.00",
  "usd_pkr": "280.00",
  "price_date": "2026-11-30",
  "fetched_at": "2026-11-30T09:46:04Z",
  "source": "LIVE_API",
  "is_stale": false,
  "changes": [
    {
      "window": "7D",
      "available": true,
      "reason": null,
      "from_date": "2026-11-23",
      "from_price": "17000.00",
      "to_price": "18004.42",
      "change_pct": "5.91"
    }
  ],
  "high_365d": "18500.00",
  "low_365d": "15000.00",
  "disclaimer": "Indicative benchmark values derived from international spot gold ..."
}
```

**Fields:**

| Field | Type | Notes |
|---|---|---|
| pkr_per_tola, pkr_per_10g, pkr_per_gram | string | PKR money, 2 decimals, ROUND_HALF_UP |
| usd_per_oz, usd_pkr | string or null | null when the serving row predates live capture (for example seeded history) |
| price_date | string | Date of the serving row (Asia/Karachi trading day) |
| fetched_at | string | ISO 8601 UTC timestamp of when the row was stored |
| source | string | `LIVE_API`, `CACHE` or `HISTORY_FALLBACK` |
| is_stale | boolean | true whenever the price did not come from a live fetch or a fresh cache entry |
| changes[] | array | One entry per window: `7D`, `30D`, `90D`, `180D`, `365D`, `SINCE_START` |
| high_365d, low_365d | string or null | Highest and lowest per-gram price in the last 365 days; null when no history |

**Change entry fields:** `window`, `available`, `reason`, `from_date`, `from_price`, `to_price`, `change_pct`. When `available` is false, every value is null and `reason` is one of `NO_HISTORY`, `HISTORY_TOO_SHORT` or `ZERO_BASE_PRICE`. The system never extrapolates.

**Fallback chain (the endpoint does not return 500 on provider failure):**
1. Stored snapshot for today inside `GOLD_PRICE_TTL_SECONDS` → `source: CACHE`, `is_stale: false`
2. Live gold and FX providers (10s timeout, up to 3 attempts, exponential backoff with jitter) → `source: LIVE_API`, `is_stale: false`, snapshot persisted
3. Stored snapshot for today past its TTL → `source: CACHE`, `is_stale: true`
4. Latest stored row of any date → `source: HISTORY_FALLBACK`, `is_stale: true`

**Response 503:**
```json
{
  "error": {
    "code": "PRICE_UNAVAILABLE",
    "message": "Price data is temporarily unavailable",
    "request_id": "uuid"
  }
}
```

**Errors:**
- `UNAUTHENTICATED` (401) — Missing, invalid or non-Bearer token; also when the token is valid but the user has not called `/auth/sync`
- `PRICE_UNAVAILABLE` (503) — Providers failed and the database holds no gold price at all (seed the history first)

**Data sources:**
- Gold spot: metals.dev `metals.gold`, USD per troy ounce
- USD/PKR: open.er-api.com `rates.PKR`, PKR per one USD, used without inversion
- Conversion: `pkr_per_gram = usd_per_oz * usd_pkr / 31.1034768`, `tola = * 11.6638038`, `10g = * 10`

**Status:** Implemented in Step 2.2

---

### GET /api/v1/market/gold/history   — Auth: User — Release: R1

**Description:** Returns the daily indicative benchmark price series for a range, oldest first, for charting.

**Query parameters:**

| Name | Values | Default | Notes |
|---|---|---|---|
| range | `1M`, `3M`, `6M`, `1Y`, `ALL` | `1M` | Any other value returns 422 |

**Response 200:**
```json
{
  "range": "1M",
  "start_date": "2026-11-01",
  "end_date": "2026-11-30",
  "count": 30,
  "points": [
    {"date": "2026-11-01", "pkr_per_tola": "205000.00", "pkr_per_10g": "175800.00"}
  ],
  "disclaimer": "Indicative benchmark values derived from international spot gold ..."
}
```

**Notes:**
- `points` is ascending by `date` and contains exactly `date`, `pkr_per_tola` and `pkr_per_10g`
- Per-tola and per-10-gram values are derived from the stored per-gram price
- `start_date`, `end_date` are null and `count` is 0 when no rows fall in the range
- Ranges are counted back from the current Asia/Karachi date

**Errors:**
- `UNAUTHENTICATED` (401) — As for `GET /api/v1/market/gold/current`
- `VALIDATION_ERROR` (422) — `range` is not one of the accepted values

**Status:** Implemented in Step 2.2

---

## Portfolio

## Chat
