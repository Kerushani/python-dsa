# Wayfare API Reference (v1)

Base URL: `http://localhost:8080`
All requests and responses are JSON. Every response includes an `X-Request-Id` header.

## Errors

Non-2xx responses look like:

```json
{ "error": { "code": "rate_limited", "message": "Max 4 flight searches per second" } }
```

| Status | `code`                  | Meaning / what to do                                                  |
|--------|-------------------------|-----------------------------------------------------------------------|
| 400    | `invalid_request`, `invalid_json` | Your request is malformed. Don't retry.                    |
| 401    | `unauthorized`, `invalid_token`, `token_expired` | Get a new token and retry once.               |
| 404    | `not_found`             | Resource doesn't exist.                                               |
| 409    | `sold_out`              | Not enough seats. Don't retry the same request.                       |
| 422    | `validation_error`, `idempotency_mismatch` | Fix the body. Don't retry.                         |
| 429    | `rate_limited`          | Wait `Retry-After` seconds (header), then retry.                      |
| 503    | `unavailable`           | Transient. Retry with exponential backoff.                            |
| 504    | `gateway_timeout`       | Transient, **but the write may have succeeded**. See Idempotency.      |

## Authentication

Client credentials:

- `client_id`: `candidate`
- `client_secret`: `wayfare-s3cret`

### `POST /v1/auth/token`

```json
// request
{ "client_id": "candidate", "client_secret": "wayfare-s3cret" }
// 200
{ "access_token": "wf_abc...", "token_type": "Bearer", "expires_in": 30 }
```

Send it on every other request: `Authorization: Bearer wf_abc...`.
Tokens are short-lived (`expires_in` seconds). An expired token gets `401 token_expired`.

## Pagination

List endpoints are cursor-paginated.

| Query param | Default | Notes                                   |
|-------------|---------|-----------------------------------------|
| `limit`     | 5       | Max 5. Larger values are clamped.       |
| `cursor`    | none    | Opaque. Pass `next_cursor` from the previous page. |

```json
{ "data": [ ... ], "next_cursor": "a" }   // next_cursor is null on the last page
```

## Destinations

### `GET /v1/destinations`

Query: `region` (optional): `europe` | `asia` | `americas`. Paginated.

```json
{
  "id": "lisbon", "name": "Lisbon", "country": "Portugal", "region": "europe",
  "airport_code": "LIS", "rating": 4.7, "avg_daily_cost_usd": 140
}
```

### `GET /v1/destinations/{destination_id}/activities`

Paginated.

```json
{
  "id": "lisbon-act-1", "destination_id": "lisbon", "name": "Lisbon Walking tour",
  "category": "culture", "price_usd": 42, "duration_hours": 3, "rating": 4.6
}
```

## Flights

### `GET /v1/flights/search`

Query (all required): `origin`, `destination` (IATA airport codes, e.g. `YYZ`, `LIS`), `date` (`YYYY-MM-DD`).
Supported airports: every destination's `airport_code`, plus `YYZ` and `SFO`.

Rate limit: **4 requests per second**. The upstream provider is also flaky (`503`).

```json
{
  "data": [
    {
      "id": "FL-YYZ-LIS-20261201-1", "airline": "NorthJet", "origin": "YYZ", "destination": "LIS",
      "departure": "2026-12-01T18:30:00Z", "duration_minutes": 445,
      "stops": 1, "price_usd": 612, "seats_left": 4
    }
  ]
}
```

Not paginated.

## Bookings

### `POST /v1/bookings`

Headers: `Idempotency-Key` (optional, strongly recommended; any unique string, e.g. a UUID).

```json
// request
{ "flight_id": "FL-YYZ-LIS-20261201-1", "passengers": [{ "name": "Ana" }, { "name": "Ben" }] }
// 201
{ "id": "bk_1a2b3c4d5e", "flight_id": "FL-YYZ-LIS-20261201-1", "passengers": [...],
  "total_price_usd": 1224, "status": "confirmed" }
```

Errors: `404` unknown flight, `409 sold_out`, `422 validation_error`.

#### Idempotency

If you send an `Idempotency-Key` the server has already seen **with the same body**, it returns the
original booking (`200`) instead of creating a new one. Same key with a different body → `422 idempotency_mismatch`.

A `504` on this endpoint means the booking may or may not have been created. Retrying with the
**same** key is always safe. Retrying without one can double-book.

### `GET /v1/bookings`

All bookings: `{ "data": [ ...booking ] }`. Not paginated.

### `GET /v1/bookings/{id}`, `DELETE /v1/bookings/{id}`

`DELETE` cancels (status becomes `cancelled`, seats are released) and returns the booking.

## Assistant (LLM)

### `POST /v1/assistant/complete`

Free-text completion from Wayfare's trip-planning model.

```json
// request
{ "prompt": "Plan a 3-day trip to lisbon. Return JSON ..." }
// 200
{ "id": "cmpl_9f8e", "output": "<model text>", "usage": { "prompt_tokens": 12, "completion_tokens": 80 } }
```

When asked for an itinerary, the model tries to return JSON shaped like:

```json
{
  "destination_id": "lisbon",
  "days": [
    { "day": 1, "activity_ids": ["lisbon-act-1", "lisbon-act-2"], "notes": { "pace": "busy" } }
  ]
}
```

It's a language model: output may be wrapped in markdown fences or prose, may be cut off, and may
reference activities that don't exist. **Always parse and validate.** A `200` doesn't mean the output is usable.
