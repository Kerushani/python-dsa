# Shelf API Reference (v1)

Base URL: `http://localhost:8081`. All requests and responses are JSON.

## Errors

Non-2xx responses look like:

```json
{ "error": { "code": "not_found", "message": "Unknown book bk-99" } }
```

| Status | `code`                                    | Meaning / what to do                                   |
|--------|-------------------------------------------|--------------------------------------------------------|
| 400    | `invalid_request`, `invalid_json`         | Your request is malformed. Don't retry.                |
| 401    | `unauthorized`, `invalid_token`, `token_expired`, `invalid_credentials` | Log in again and retry once (not for bad credentials). |
| 404    | `not_found`                               | Doesn't exist. Don't retry.                            |
| 409    | `no_copies`                               | Nothing left to lend. Don't retry.                     |
| 422    | `validation_error`, `idempotency_mismatch`| Fix the body. Don't retry.                             |
| 429    | `rate_limited`                            | Wait `Retry-After` seconds (header), then retry.       |
| 503    | `unavailable`                             | Transient. Retry with exponential backoff.             |
| 504    | `gateway_timeout`                         | Transient, **but a write may have happened**. See Loans. |

## Public endpoints (no auth)

### `GET /ping`
```json
{ "ok": true, "service": "shelf" }
```

### `GET /echo`, `POST /echo`
Echoes back what the server received, so you can see where your data ended up:
```json
{ "method": "POST", "query": { "q": "hello" }, "json": { "n": 1 }, "headers": { "x-trace": "abc", ... } }
```
Header names come back lowercased.

### `GET /v1/public/books/{book_id}`
A single book (shape below), or `404 not_found`.

## Authentication

### `POST /v1/login`
```json
// request
{ "username": "reader", "password": "open-sesame" }
// 200
{ "access_token": "sh_abc...", "token_type": "Bearer", "expires_in": 30 }
```
Send it on every `/v1/...` request (except the public ones and login): `Authorization: Bearer sh_abc...`.
An expired token gets `401 token_expired`.

### `GET /v1/me`
```json
{ "username": "reader" }
```

## Books

```json
{ "id": "bk-01", "title": "The Glass Orchard", "author": "Mara Venn", "genre": "fantasy", "year": 2019, "rating": 4.6 }
```

### `GET /v1/books`
Query: `genre` (optional: `fantasy` | `scifi` | `mystery` | `history`), `limit`, `cursor`.
**Paginated**: at most 4 per page.
```json
{ "data": [ ...books ], "next_cursor": "b2Zmc2V0PTQ" }   // next_cursor is null on the last page
```
Cursors are opaque: pass back exactly what you were given.

### `GET /v1/books/{book_id}`
One book, or `404`.

### `GET /v1/books/{book_id}/availability`
```json
{ "data": [
  { "branch": "central",  "copies_available": 0, "transfer_days": 0 },
  { "branch": "eastside", "copies_available": 1, "transfer_days": 1 },
  { "branch": "harbour",  "copies_available": 2, "transfer_days": 4 }
] }
```
`transfer_days` is how long it takes that branch to send the book to the reader.

### `GET /v1/recommendations?book_id=bk-01`
`{ "data": ["bk-02", "bk-03", "bk-04"] }`. The engine is flaky: expect `503`s.

### `GET /v1/search?q=glass`
Books whose title contains `q` (case-insensitive): `{ "data": [ ...books ] }`.
Rate limit: **2 requests per second**, then `429` with `Retry-After`.

### `GET /v1/outage`
Always returns `503`. Useful for checking that your retries give up.

## Loans

```json
{ "id": "ln_1a2b3c4d", "book_id": "bk-01", "member": "sam", "status": "active" }
```

### `POST /v1/loans`
Headers: `Idempotency-Key` (optional, strongly recommended; any unique string such as a UUID).
Body: `{ "book_id": "bk-01", "member": "sam" }`. Returns `201` with the loan.
Errors: `404` unknown book, `409 no_copies`, `422 validation_error`.

If you resend an `Idempotency-Key` the server has already seen **with the same body**, you get the original
loan back (`200`) instead of a new one. Same key with a different body: `422 idempotency_mismatch`.

A `504` here means the loan **may already exist**. Retrying with the same key is safe. Retrying without one
can lend the same person two copies.

### `GET /v1/loans?member=sam`
`{ "data": [ ...loans ] }`. Not paginated. `member` is optional.

### `DELETE /v1/loans/{loan_id}`
Returns the book: `status` becomes `"returned"`. Returns the loan.

## Assistant

### `POST /v1/assistant`
```json
// request
{ "prompt": "Summarise book bk-01. Respond only with JSON ..." }
// 200
{ "id": "cmpl_9f8e7d6c", "output": "<model text>" }
```
Include the book id in the prompt. The model tries to answer with:
```json
{ "book_id": "bk-01", "summary": "…", "tags": ["fantasy", "fiction"] }
```
The output may be wrapped in a markdown fence or prose, cut off, or about the wrong book.
**Always parse and validate.** A `200` doesn't mean the output is usable.
