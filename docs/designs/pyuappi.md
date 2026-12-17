# pyuappi — asynchronous access to Uappi brands

**Author** Renan-Lira  
**Status** Approved  
**Date** 2026-12-16

> This design records the first release plan. See the [current architecture](../../README.md#estrutura-do-projeto) for the implemented layout and the [products guide](../products.md) for subsequent endpoints.

## Overview

Company projects will install one private Python package managed with uv. Each project supplies its store's HTTPS API URL and its own API key and secret. Tasks share an asynchronous client so that developers can request brands without writing authentication, throttling or retry logic in each project.

## The Problem

The [Uappi v2 reference](https://developers.uappi.com.br/docs/uappi/api/v2) gives a token a 30-minute lifetime. Issuing another token immediately revokes it. If several tasks respond to the same expiry by signing in separately, they can invalidate each other's requests. A delayed 401 can even invalidate a replacement token if the client signs in again.

Each endpoint also has its own quota. Looking up two different brands consumes the same allowance. Counting calls separately by brand would exceed that allowance. Waiting indefinitely for capacity would leave callers unable to predict when their jobs will finish.

## Goals

- Fetch one page at a time with explicit offset and limit, up to 100 brands. Preserve the returned `marcas` and `info` fields. Support lookup by ID or code while preserving leading zeros in codes.
- Sign in once on concurrent first use. When several tasks receive a 401 for the same token, obtain at most one replacement. Replay each affected read once with the current token. Report a second 401 as an authentication error.
- Keep independent limits of 30 sign-ins, 120 page requests and 60 lookups per minute per client. Count retries even when responses omit rate headers.
- On a 429, pause only the affected operation across tasks. Respect a valid `Retry-After` or wait 60 seconds. Allow one retry after a 429 per call, including authentication.
- Apply one configurable deadline of 90 seconds by default across queueing, authentication and all attempts. Report a rate-limit error immediately if the required wait cannot fit. Keep the pause in effect for other callers.
- Distinguish a lookup returning HTTP 404 from authentication or quota failures. Keep keys and tokens out of diagnostics.

## Non-Goals

This release excludes synchronous calls, changes to brands, other resource categories and automatic traversal of all pages. It uses no Redis or persistent token storage. Separate clients and processes cannot coordinate in memory. Projects that reuse credentials across workers or overlapping deployments can still revoke each other's tokens or exceed a shared quota.

## Open Questions

Confirm how the target store responds to an unknown brand during the pilot. The specific missing-brand error applies to HTTP 404. Other responses need evidence before they can be treated as a missing brand.

## Technical Plan

### Public interface and request flow

The application creates one asynchronous client per store and credential pair, shares it across concurrent tasks and closes it when those tasks finish. The client owns its credentials, connection lifetime, token and three rate limits. No state is shared across projects.

```text
Application tasks
    |
    +-- List one page ---------+
    +-- Look up by ID or code -+
                               |
                     Validate input and start one deadline
                               |
                     Obtain the current token
                         |             |
                         |             +-- If needed, join one sign-in
                         |                  Auth limit -> POST /v2/auth
                         |                  HTTP 201 -> publish token
                         v
                     Wait for list or lookup capacity
                               |
                     Check token again before sending
                               |
                     Send GET and inspect response
                         |-- 401 -> check token version and replay once
                         |-- 429 -> pause operation and retry once
                         +-- Return result or raise an error
```

Every retry passes through the applicable rate limit. Both recovery paths use the original deadline. Sign-in has its own rate limit and never calls the protected request path.

| Asynchronous operation | Input and request | Result |
| --- | --- | --- |
| List one page | Nonnegative `offset` and `limit` from 1 to 100 on `GET /v2/brands` | Return `marcas` and `info`. The caller checks `info.next` before requesting another page. |
| Look up by ID | `GET /v2/brands/{idMarca}` with `identificador=id` | Return one brand. |
| Look up by code | The same route with `identificador=codigo` and the code encoded as one path segment | Return one brand. A code such as `0012` retains its zeros. |

Build routes relative to the configured HTTPS API root, preserving its path prefix. For example, a root ending in `/api/` produces `/api/v2/brands`. Never forward credentials to a URL taken from pagination data. Include a valid User-Agent and `App-Token: wapstore` on each request. Send `apiKey` and `secretKey` in the JSON sign-in body only. Add the bearer token only to protected requests.

### Concurrent authentication

The client tracks a token version and any sign-in already in progress. Each protected attempt remembers the version it sent. On a 401, the client checks that version before changing shared state. A delayed failure for version A cannot invalidate version B. If A is still current, mark it unusable and let one task start sign-in. Other callers join the same attempt. The check and the decision to start or join must happen together.

Publish a new version only after a 201 with a usable token. On failure, release all waiters with the outcome and clear the pending attempt so a later call can try again. A cancelled or timed-out waiter stops waiting without cancelling sign-in for others. A 401 from sign-in ends authentication immediately. A second protected 401 ends that call even if another renewal is underway.

### Quotas and recovery

| Shared operation | Requests per minute | Minimum spacing between starts |
| --- | ---: | ---: |
| Sign-in | 30 | 2 seconds |
| List, across all offsets | 120 | 0.5 seconds |
| Lookup, across all IDs and codes | 60 | 1 second |

Use elapsed time to space request starts. This sacrifices short bursts to keep traffic steady even when GET responses omit quota headers. Tasks recheck availability when they wake. Only one can claim the next start for an operation. No task holds exclusive access while waiting for a response. A slow lookup therefore leaves other requests free to start when due.

On a 429, extend the affected operation's pause using a valid `Retry-After` or the 60-second fallback. A later response cannot shorten an existing pause. Apply the pause even when the caller has no retries left. A sign-in pause affects callers that need a new token. A list pause leaves lookups available.

Each call tracks one authentication replay and one 429 retry across all its attempts. A shared sign-in reports a 429 to its waiters so each can check its own allowance and remaining time before joining the next attempt. For example, a call that retries sign-in after a 429 and then receives a 429 on listing must stop. It still records the listing pause for other callers.

### Errors and verification

The 90-second default deadline covers queueing, sign-in, network traffic and recovery. When a quota delay exceeds the time left, report a rate-limit error immediately. Distinguish elapsed deadlines, authentication errors, lookup 404s, permission failures, invalid responses and transport failures. Preserve the operation, HTTP status and request ID when available. Exclude credentials, tokens, request bodies and full URLs from errors. A 403 does not trigger renewal.

The new package under `src/pyuappi/` will contain the client, brand operations, authentication coordination, request scheduling and public errors. The project starts without Python source files. Add package metadata in `pyproject.toml`, dependency resolution in `uv.lock`, usage examples in `README.md` and tests under `tests/`.

Use simulated time and controlled responses to verify simultaneous first calls, delayed 401s, cancelled waiters, failed renewals, shared quotas without headers, independent route pauses and alternating 401 and 429 responses. Verify that a short deadline cannot cancel another caller's sign-in or clear a shared pause.

## Alternatives Considered

| Alternative | Benefit | Reason for rejection |
| --- | --- | --- |
| Let each task sign in independently | Each task manages its own credentials and needs no shared state. | Rejected by author: Uappi revokes the previous token on every successful sign-in. Two tasks recovering from the same 401 could repeatedly invalidate each other's tokens and exhaust the 30 sign-ins per minute. |
| Run every request one at a time | A single queue makes request ordering easy to follow. | Rejected by author: a listing paused for 60 seconds could hold up a lookup with available capacity. Separate schedules let independent operations proceed. |
| Use only quota headers or count each full URL separately | Headers can reflect server-side changes. Full URLs are easy to use as counter keys. | Rejected by author: GET responses may omit quota headers. Changing an offset, ID or code changes the URL while consuming the same endpoint quota. |
| Share tokens and counters through Redis | Workers on separate hosts could coordinate renewals and request timing. | Rejected by author: the first release must work entirely in memory. Redis adds a service to deploy and monitor. Revisit this if multiple workers must use one credential pair concurrently. |
| Handle 401 and 429 in separate retry loops | Each handler can be written and tested in isolation. | Rejected by author: one handler could restart the other's allowance. A 429 during sign-in followed by a 429 on a brand request would then cause two waits. One deadline and one allowance per failure type bound the whole call. |

## Detailed Implementation

The selected HTTP client is HTTPX. This design requires Python 3.11 or newer for absolute deadlines with `asyncio.timeout_at`. The interface returns dictionaries so callers retain Uappi's field names and any additional fields the store supplies.

### Files and responsibilities

All paths below are new files relative to the project root. The existing brief and this draft remain design records. No existing source files need to change.

1. `pyproject.toml` — Define the private package `pyuappi`, its Python minimum, HTTPX as the only direct runtime dependency and `uv_build` as the build backend. Use the standard source layout. Keep the package installable from a private Git tag without publishing to a public index.
2. `uv.lock` — Generate with uv to reproduce the development and test environment. Consumer projects resolve their own dependencies using the package metadata.
3. `.gitignore` — Exclude virtual environments, build output, caches and local credentials. Keep the lockfile tracked.
4. `src/pyuappi/__init__.py` — Export `UappiClient` and the public exception classes so applications need no internal imports.
5. `src/pyuappi/client.py` — Accept keyword arguments `base_url`, `api_key`, `secret_key` and `timeout` in seconds, defaulting to 90. Require a finite positive timeout, nonempty credentials and an HTTPS root without embedded credentials, query or fragment. Normalize the trailing slash. Own one HTTPX AsyncClient per instance, disable redirects and attach the bearer header to individual protected attempts. Support an async context manager and idempotent `aclose()`. On close, stop outstanding authentication, close connections and reject new calls. Expose `client.brands`. Keep the absolute deadline and both retry counts local to each call. Translate HTTPX failures without leaking request details. Let caller cancellation propagate.
6. `src/pyuappi/_auth.py` — Store the current token, version and a strong reference to the pending sign-in task. Protect the decision to start or join that task. Release the lock before network I/O. Shield the task from individual waiter cancellations. Bound sign-in by the client timeout and each wait by its caller's remaining time. Register a sign-in 429 pause once before waking waiters. Clear completed tasks on success or failure. Reject missing or empty tokens. Invalidate only the version that failed, including on a final 401.
7. `src/pyuappi/_limits.py` — Track the next permitted start and pause expiry per operation using a monotonic clock. Recheck both under a per-operation lock before dispatch. Sleep outside the lock. Accept Retry-After as seconds or an HTTP date, convert it to a duration, and use 60 seconds for unusable values. Keep the later pause when responses overlap. Allow tests to substitute the clock and sleep function.
8. `src/pyuappi/brands.py` — Provide async methods `client.brands.list(offset=0, limit=100)`, `client.brands.get_by_id(brand_id)` and `client.brands.get_by_code(code)`. Always send both pagination parameters. Reject invalid ranges before authentication. Preserve codes as strings and reject empty or relative path segments. Validate that a page contains a list under `marcas` and an object under `info`. Return a single object for lookups. Never follow pagination links automatically.
9. `src/pyuappi/errors.py` — Define `UappiError` with subclasses `AuthenticationError`, `RateLimitError`, `BrandNotFoundError`, `PermissionDeniedError`, `RequestTimeoutError`, `TransportError`, `InvalidResponseError` and `APIError`. Include operation, status and request ID when available, plus remaining delay for rate limits. Use `ValueError` for invalid inputs. Reserve the missing-brand error for lookup 404s. Return other HTTP failures without automatic retries.
10. `tests/helpers.py` — Build an HTTPX MockTransport with scripted responses, a simulated clock and synchronization events. Record attempt times and counts using dummy credentials. Keep all tests offline.
11. `tests/test_auth.py` — Coordinate simultaneous first calls and delayed 401s. Assert one initial sign-in and one renewal per failed version. Exercise a cancelled waiter, failed sign-in, invalid token response, second 401 and closure with pending authentication.
12. `tests/test_limits.py` — Verify all three intervals across changing parameters, missing headers, overlapping pauses, both Retry-After formats and fallback. Test 429 during sign-in followed by 429 on a read, alternating 401 and 429, and a pause longer than the remaining deadline. Check that a paused listing leaves lookups available.
13. `tests/test_brands.py` — Verify request paths, headers, pagination boundaries, code `0012`, path encoding, response shapes and lookup 404. Ensure invalid input sends no request and no response link changes the destination.
14. `tests/test_client.py` — Verify isolation between two clients, HTTPS validation, shutdown, deadline expiry during network I/O, 403 without renewal, malformed JSON, transport failures and redaction of secrets from displayed exceptions.
15. `README.md` — Document private Git installation with uv, configuration from environment variables, one shared client per event loop, explicit paging, lookups, exception handling and shutdown. Explain that each process starts with empty counters and that signing in elsewhere can revoke a token.

### Verification before release

- Run `uv sync --locked` and `uv run python -m unittest discover -s tests` on Python 3.11 and the development interpreter. Require all offline tests to pass without live credentials or minute-long sleeps.
- Run `uv build`. Install the resulting wheel in an empty environment outside the checkout. Check the public imports and exercise a mocked lookup to catch missing package files.
- With a designated sandbox and separate credentials, compare a real page, a known code and an unknown brand against the documented responses. Record status and request ID where available. Do not deliberately exhaust the store's quota. Report this check separately when sandbox access is unavailable.

*Drafted with EGM*
