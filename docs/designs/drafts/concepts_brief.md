# pyuappi — asynchronous access to Uappi brands

* **Author** Renan-Lira
* **Date** 2026-12-16

## Overview

A new Uappi token immediately revokes the previous one. Two tasks that each respond to an expired token by signing in can invalidate each other's work. This risk also applies when an old deployment and its replacement overlap.

`pyuappi` will be a private, reusable Python library packaged with `uv`. Each project supplies its own credentials and shares one asynchronous client across tasks. The first release lets callers fetch a page of brands or look up one brand by ID or code. The client handles authentication and request limits in memory.

## Analysis

The working contract comes from the [Uappi v2 API reference](https://developers.uappi.com.br/docs/uappi/api/v2). Each client uses a configurable HTTPS store base URL, a valid `User-Agent` and `App-Token: wapstore`. Protected calls send `Authorization: Bearer <token>`.

| Operation | Request | Requests per minute |
| --- | --- | ---: |
| Sign in | `POST /v2/auth` with `apiKey` and `secretKey`. Expect HTTP 201 and a token valid for 30 minutes. | 30 |
| List a page | `GET /v2/brands` with required `offset` and `limit`. The maximum limit is 100. | 120 |
| Look up a brand | `GET /v2/brands/{idMarca}` with `identificador` set to `id` or `codigo`. | 60 |

### One renewal for concurrent failures

Suppose two tasks use token A. The first receives a 401 and obtains B. The second then receives a delayed 401 for A. Issuing C would revoke B. Instead, the client records which token version each attempt used. If that version has changed, the task uses B for its single replay. Otherwise, one task starts renewal and the others await the same result. The same coordination applies at first sign-in.

Only token changes need coordination. Independent reads can proceed concurrently. A failed renewal should reach all waiting tasks, and cancelling one waiter should leave the others able to finish. A second 401 ends the call with an authentication error.

### Predictable waits under load

Use three shared request budgets, one per table row. All offsets draw from the listing budget. Every ID and code draws from the same lookup budget. Count each attempt, including replays. GET responses may omit rate headers, so local limits must work on their own.

A 429 should pause the affected operation for all tasks sharing the client. Honor a usable server delay or apply a bounded fallback when it is absent. Space out the waiting tasks as they resume. A listing pause can delay a page that might have succeeded, but it leaves lookups free to proceed.

Give each page or lookup a single deadline covering queueing, authentication, requests and recovery. A 429 must never reset the 401 replay allowance, and a 401 must never restart the clock. If the required delay exceeds the remaining time, return a rate-limit error promptly. This can end a recoverable call early, but lets callers plan around a known maximum wait.

### Where coordination ends

Separate processes cannot see each other's token changes or request counts. Use one active client per credential set and drain it before a replacement starts. On rollback, stop the replacement before signing in again. A restart clears local counters while recent requests may still count at Uappi. Start at a measured pace and keep 429 handling active from the first call.

## Goals vs. Non-Goals

**In scope**

- Share one async client across tasks within a project and keep credentials isolated between projects.
- Expose explicit page requests and distinguish ID from code even when a code looks numeric, such as `0012`.
- Coordinate renewal, limit requests per operation, and distinguish authentication failure from exhausted rate-limit waits.

**Outside the first release**

- Synchronous calls, brand changes and other Uappi resources.
- Redis, persistent token storage, cross-process coordination or guarantees about quotas consumed by other clients.

## Alternatives Weighed

| Alternative | Why set it aside |
| --- | --- |
| Let each task sign in independently | Concurrent renewals revoke usable tokens and consume the sign-in quota. |
| Serialize every request | This prevents independent reads from proceeding while one route waits. Coordinating renewal alone keeps the critical section small. |
| Derive limits solely from response headers or complete URLs | GET headers may be absent. A separate counter for each page or brand would multiply the available quota. |
| Coordinate deployments through Redis | This could support shared credentials across workers, but would introduce external infrastructure beyond the agreed scope. |
| Retry 401 and 429 in independent loops | Alternating responses could multiply attempts and extend the wait beyond the caller's limit. |

## Key Decisions & Staging for Next Steps

The agreed boundaries are async-only access, project-owned credentials, one replay after a 401, bounded 429 waits and local limits. The token version check, shared pauses and single deadline are proposals for review.

1. **Review the proposed defaults.** Allow 90 seconds per call, configurable by the caller. Permit one retry after a 429 across the whole call, including sign-in. Use a valid Retry-After delay when available, otherwise wait 60 seconds. Keep the shared pause even if one caller runs out of time. Return the documented page with `marcas` and `info`, leaving callers to check `info.next` and request further pages explicitly. Raise a specific error for an HTTP 404 on lookup. Verify missing-brand responses in the pilot.
2. **Test the failure cases first.** Use a simulated clock and responses. Verify that simultaneous and delayed 401s cause one renewal, cancellation leaves other waiters running, and alternating 401s and 429s cannot extend the deadline. Check that different IDs and codes share one allowance even without headers.
3. **Pilot in one project.** Exercise pagination, numeric codes and a deployment handover. Record operation, attempt, status, renewal outcome and time spent waiting locally or after a 429. Keep credentials, tokens, full URLs and brand identifiers out of diagnostics. Use the results to tune defaults before a second project adopts the library.
