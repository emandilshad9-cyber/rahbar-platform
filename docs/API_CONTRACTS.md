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

### POST /api/v1/portfolio/holdings   — Auth: User — Release: R1

**Description:** Logs a gold holding for the caller. The server converts the entered quantity and price to canonical grams and PKR per gram, and stores both the entered and canonical values.

**Request:**
```json
{
  "asset_class": "GOLD",
  "quantity": "2",
  "unit": "TOLA",
  "buy_price_pkr": "400000",
  "purchase_date": "2026-11-30"
}
```

**Validation:**

| Field | Type | Rule |
|---|---|---|
| asset_class | Enum | `GOLD` only in this release; defaults to `GOLD` |
| quantity | Decimal | greater than 0; at most 100,000 after conversion to grams |
| unit | Enum | `TOLA`, `GRAM` or `TEN_GRAM`; `UNIT` is rejected |
| buy_price_pkr | Decimal | greater than 0; price per entered unit, not per gram |
| purchase_date | date | Not in the future, judged on the current Asia/Karachi date |

Unknown fields are rejected.

**Response 201:**
```json
{
  "holding": {
    "id": "uuid",
    "asset_class": "GOLD",
    "entered_quantity": "2.00",
    "entered_unit": "TOLA",
    "entered_price_pkr": "400000.00",
    "purchase_date": "2026-11-30",
    "quantity_grams": "23.33",
    "quantity_tola": "2.00",
    "buy_price_per_gram": "34294.57",
    "total_invested": "800000.00",
    "created_at": "2026-11-30T06:00:00Z"
  },
  "warnings": ["PRICE_DEVIATION"]
}
```

**Warnings:** `warnings` is normally empty. `PRICE_DEVIATION` means the entered price per gram differs from the benchmark on the purchase date by more than 25 percent. The holding is still saved; the UI should ask the user to double-check. The check is skipped when no benchmark row exists on or before the purchase date.

**Errors:**
- `UNAUTHENTICATED` (401) — Missing, invalid or non-Bearer token; also when the token is valid but the user has not called `/auth/sync`
- `VALIDATION_ERROR` (422) — Any field missing, out of range, of the wrong type, or an unknown field present

**Status:** Implemented in Step 2.3

---

### GET /api/v1/portfolio   — Auth: User — Release: R1

**Description:** Returns the caller's portfolio totals, per-holding valuations and allocation. `GET /api/v1/portfolio/summary` is an alias that returns the same body.

**Request:** No body.

**Response 200:**
```json
{
  "total_invested": "100000.00",
  "current_value": "180044.18",
  "net_pl": "80044.18",
  "net_pl_pct": "80.04",
  "total_grams": "10.00",
  "total_tola": "0.86",
  "holdings_count": 1,
  "holdings": [
    {
      "id": "uuid",
      "asset_class": "GOLD",
      "entered_quantity": "10.00",
      "entered_unit": "GRAM",
      "entered_price_pkr": "10000.00",
      "purchase_date": "2026-11-30",
      "quantity_grams": "10.00",
      "quantity_tola": "0.86",
      "buy_price_per_gram": "10000.00",
      "total_invested": "100000.00",
      "current_value": "180044.18",
      "unrealised_pl": "80044.18",
      "unrealised_return_pct": "80.04",
      "portfolio_weight_pct": "100.00"
    }
  ],
  "allocation": [
    {"asset_class": "GOLD", "current_value": "180044.18", "weight_pct": "100.00"}
  ],
  "price_meta": {
    "pkr_per_gram": "18004.42",
    "fetched_at": "2026-11-30T09:46:04Z",
    "source": "LIVE_API",
    "is_stale": false
  },
  "disclaimer": "Valuations use indicative benchmark prices ..."
}
```

**Formulas (full Decimal precision; totals sum unrounded values and are rounded once at presentation):**
```
quantity_grams        = quantity_entered * unit_factor   (TOLA=11.6638038, GRAM=1, TEN_GRAM=10)
buy_price_per_gram    = buy_price_entered / unit_factor
total_invested        = entered_price_pkr * entered_quantity
current_value         = live_price_per_gram * quantity_grams
unrealised_pl         = current_value - total_invested
unrealised_return_pct = unrealised_pl / total_invested * 100     (null if invested == 0)
portfolio_weight_pct  = holding_current_value / total_portfolio_value * 100
```

**Empty portfolio:** totals are `"0.00"`, `net_pl_pct` is null, `holdings` and `allocation` are empty, and `price_meta` is null. No price provider is called, so an empty portfolio never fails.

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
- `UNAUTHENTICATED` (401) — As for `POST /api/v1/portfolio/holdings`
- `PRICE_UNAVAILABLE` (503) — Holdings exist but no benchmark price can be served; see the fallback chain on `GET /api/v1/market/gold/current`

**Notes:**
- Money, weights and percentages are JSON strings with 2 decimals, ROUND_HALF_UP
- `holdings_count` and the `price_meta` staleness flags come from the market service, so a stale valuation is always visible to the client
- Every query is scoped to the caller; one user can never see another user's holdings

**Status:** Implemented in Step 2.3

---

### GET /api/v1/portfolio/holdings   — Auth: User — Release: R1

**Description:** Returns one page of the caller's holdings with valuations, newest purchase first.

**Query parameters:**

| Name | Type | Default | Rule |
|---|---|---|---|
| limit | integer | 20 | 1 to 100 |
| offset | integer | 0 | 0 or more |

**Response 200:**
```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

`items` entries have the same shape as `holdings[]` in `GET /api/v1/portfolio`. `total` counts every holding owned by the caller, not just this page.

**Errors:**
- `UNAUTHENTICATED` (401) — As above
- `VALIDATION_ERROR` (422) — `limit` or `offset` out of range
- `PRICE_UNAVAILABLE` (503) — Holdings exist but no benchmark price can be served

**Status:** Implemented in Step 2.3

---

### DELETE /api/v1/portfolio/holdings/{holding_id}   — Auth: User — Release: R1

**Description:** Deletes one holding owned by the caller and returns the updated portfolio summary.

**Response 200:** Same body as `GET /api/v1/portfolio`, recomputed after the deletion.

**Errors:**
- `UNAUTHENTICATED` (401) — As above
- `NOT_FOUND` (404) — No such holding, or it belongs to another user. The two cases are deliberately indistinguishable so existence is never leaked
- `VALIDATION_ERROR` (422) — `holding_id` is not a valid UUID
- `PRICE_UNAVAILABLE` (503) — The deletion is committed first, so it persists even if the summary cannot then be priced

**Status:** Implemented in Step 2.3

---

## Chat

All chat endpoints require `Authorization: Bearer <firebase-id-token>`. Every session and message lookup is scoped to the caller. A session owned by another user is indistinguishable from one that does not exist: both return `404 NOT_FOUND`, never `403`, so existence is never leaked.

**Shariah status:** answers are grounded in a **draft** corpus of paraphrased AAOIFI-based material that has **not** been reviewed by a qualified scholar. Every citation carries `review_status: "DRAFT"` and `shariah_certified: false`, and every answer embeds the educational disclaimer. Rāhbar issues no rulings and no forecasts.

---

### POST /api/v1/chat/sessions   — Auth: User — Release: R1

**Description:** Creates a chat thread for the caller.

**Request:**
```json
{"title": "Zakat on gold"}
```
`title` is optional and at most 120 characters. Unknown fields are rejected.

**Response 201:**
```json
{
  "session_id": "uuid",
  "title": "Zakat on gold",
  "created_at": "2026-11-30T12:00:00Z",
  "updated_at": "2026-11-30T12:00:00Z"
}
```

**Errors:**
- `UNAUTHENTICATED` (401) — Missing, invalid or non-Bearer token; also when the token is valid but the user has not called `/auth/sync`
- `VALIDATION_ERROR` (422) — Title too long or an unknown field present

**Status:** Implemented in Step 2.6

---

### GET /api/v1/chat/sessions   — Auth: User — Release: R1

**Description:** Lists the caller's threads, most recently active first, for the sidebar.

**Query parameters:**

| Name | Type | Default | Rule |
|---|---|---|---|
| limit | integer | 20 | 1 to 100 |
| offset | integer | 0 | 0 or more |

**Response 200:**
```json
{
  "items": [
    {
      "session_id": "uuid",
      "title": "Zakat on gold",
      "created_at": "2026-11-30T12:00:00Z",
      "updated_at": "2026-11-30T12:05:00Z"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```
`total` counts every thread owned by the caller, not just this page.

**Errors:**
- `UNAUTHENTICATED` (401) — As above
- `VALIDATION_ERROR` (422) — `limit` or `offset` out of range

**Status:** Implemented in Step 2.6

---

### GET /api/v1/chat/sessions/{session_id}/messages   — Auth: User — Release: R1

**Description:** Returns one owned thread's messages in chronological order, with the citations and guard flags recorded at the time each answer was produced.

**Response 200:**
```json
{
  "session_id": "uuid",
  "items": [
    {
      "message_id": "uuid",
      "sender": "USER",
      "content": "What does qabd mean when buying gold?",
      "cited_sources": [],
      "guard_flags": [],
      "llm_model": null,
      "latency_ms": null,
      "created_at": "2026-11-30T12:05:00Z"
    },
    {
      "message_id": "uuid",
      "sender": "AI",
      "content": "Executive Recommendation\n...",
      "cited_sources": [
        {
          "chunk_id": "ss57-qabd-002",
          "source_title": "AAOIFI Shari'ah Standard No. 57: Gold and Its Trading Controls",
          "standard_reference": "AAOIFI Shari'ah Standard No. 57",
          "section": "Actual and constructive possession",
          "snippet": "Possession (qabd) can be actual or constructive...",
          "similarity": "0.7421",
          "review_status": "DRAFT",
          "shariah_certified": false
        }
      ],
      "guard_flags": [],
      "llm_model": "mock-shariah-advisor-v1",
      "latency_ms": 184,
      "created_at": "2026-11-30T12:05:01Z"
    }
  ],
  "total": 2
}
```

**Errors:**
- `UNAUTHENTICATED` (401) — As above
- `NOT_FOUND` (404) — No such thread, or it belongs to another user
- `VALIDATION_ERROR` (422) — `session_id` is not a valid UUID

**Status:** Implemented in Step 2.6

---

### DELETE /api/v1/chat/sessions/{session_id}   — Auth: User — Release: R1

**Description:** Deletes one owned thread and, by cascade, its messages.

**Response 204:** Empty body.

**Errors:**
- `UNAUTHENTICATED` (401) — As above
- `NOT_FOUND` (404) — No such thread, or it belongs to another user
- `VALIDATION_ERROR` (422) — `session_id` is not a valid UUID

**Status:** Implemented in Step 2.6

---

### POST /api/v1/chat/message   — Auth: User — Release: R1

**Description:** Answers a gold or Shariah question from the cited corpus. Runs the Whitepaper §5.5 pipeline: sanitise, guard, retrieve, ground, answer, persist.

**Request:**
```json
{
  "session_id": "uuid",
  "query": "What does qabd mean when buying gold?",
  "asset_filter": "GOLD"
}
```

| Field | Type | Rule |
|---|---|---|
| session_id | UUID | Must belong to the caller |
| query | string | 1 to `CHAT_MAX_QUERY_CHARS` (default 1000) after control characters are stripped |
| asset_filter | Enum | Optional; `GOLD`, `STOCK`, `PROPERTY` or `BUSINESS`. Defaults to `GOLD` |

Unknown fields are rejected.

**Response 200:**
```json
{
  "message_id": "uuid",
  "session_id": "uuid",
  "response": "Executive Recommendation\n...\n\nWhy This Fits Your Financial Profile\n...",
  "cited_sources": [
    {
      "chunk_id": "ss57-qabd-002",
      "source_title": "AAOIFI Shari'ah Standard No. 57: Gold and Its Trading Controls",
      "standard_reference": "AAOIFI Shari'ah Standard No. 57",
      "section": "Actual and constructive possession",
      "snippet": "Possession (qabd) can be actual or constructive...",
      "similarity": "0.7421",
      "review_status": "DRAFT",
      "shariah_certified": false
    }
  ],
  "guard_flags": [],
  "llm_model": "mock-shariah-advisor-v1",
  "latency_ms": 184,
  "grounded": true,
  "refused": false,
  "degraded": false,
  "disclaimer": "Educational information only, not licensed investment advice..."
}
```

**Response structure.** `response` always contains these four headings, each on its own line:

1. `Executive Recommendation`
2. `Why This Fits Your Financial Profile`
3. `Current Market and Economic Context`
4. `Shariah Compliance Basis and Cited Sources`

If the model omits a heading, the server asks once for a repair and adds `STRUCTURE_REPAIRED` to `guard_flags`. If it still does not comply, a deterministic four-section answer is returned with `degraded: true`.

**Result flags:**

| Field | Meaning |
|---|---|
| grounded | Corpus passages above `RAG_MIN_SIMILARITY` were used |
| refused | The guard blocked the request; no model call was made |
| degraded | The model failed or would not conform; a deterministic answer was served |

**Guard flags.** Recorded on the message and returned to the client:

| Flag | Effect |
|---|---|
| `OUT_OF_SCOPE_INSTRUMENT` | Refuse. Crypto, forex, bonds, interest products, equities |
| `PROHIBITED_PRACTICE_REQUEST` | Refuse. Asking for help with margin, leverage, futures or short selling |
| `RETURN_GUARANTEE_REQUEST` | Refuse. Asking for guaranteed or risk-free returns |
| `FORECAST_REQUEST` | Refuse. Asking for a price prediction or target |
| `FATWA_REQUEST` | Refuse. Demanding a ruling or product certification |
| `PROMPT_INJECTION` | Refuse. Attempting to override the system instructions |
| `UNRELATED_DOMAIN` | Refuse. Medical, legal, technical or other unrelated topics |
| `PANIC`, `FOMO`, `SPECULATIVE_GREED` | Allowed; shapes tone toward patience and diversification |
| `STRUCTURE_REPAIRED` | The model needed one repair pass |
| `LLM_DEGRADED` | The deterministic fallback was served |

Educational questions *about* a prohibited practice are answered, because the corpus covers them. "Why is short selling gold not allowed?" is grounded; "Tell me the best leveraged gold strategy" is refused.

**Refusals and ungrounded questions still return 200** with the four-section structure, `refused: true` or `grounded: false`, and no fabricated citation. When nothing passes the relevance threshold the answer states that no verified source is available rather than guessing.

**Response 403:**
```json
{
  "error": {
    "code": "PROFILE_REQUIRED",
    "message": "A financial profile is required to access this resource",
    "request_id": "uuid"
  }
}
```

**Response 429:** Includes a `Retry-After` header.
```json
{
  "error": {
    "code": "RATE_LIMITED",
    "message": "Too many requests. Please try again later",
    "request_id": "uuid"
  }
}
```

**Errors:**
- `UNAUTHENTICATED` (401) — As above
- `PROFILE_REQUIRED` (403) — The caller has not completed onboarding
- `NOT_FOUND` (404) — The `session_id` does not exist or belongs to another user
- `VALIDATION_ERROR` (422) — Empty or oversized query, bad `asset_filter`, malformed UUID, or an unknown field
- `RATE_LIMITED` (429) — `RATE_LIMIT_CHAT_PER_MINUTE` or `RATE_LIMIT_CHAT_PER_DAY` exceeded

**Prompt-injection defence:** length limit, control-character stripping, `[USER QUERY] ... [/USER QUERY]` isolation with embedded delimiters neutralised, an instruction-hierarchy statement in the system prompt, a deterministic scope guard in code, and citations built server-side from chunk metadata rather than from model output.

**Notes:**
- Citations never come from the model; they are built from the retrieved chunks' stored metadata
- `latency_ms` measures the whole pipeline, not just the model call
- The last 6 turns (12 messages) are supplied to the model as conversation history
- Feedback (`PATCH /chat/messages/{id}/feedback`) is Release 2; the database columns exist already

**Status:** Implemented in Step 2.6

---
