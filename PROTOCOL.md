# RecheckMesh protocol · draft 0.1

The [0.2 experience profile](EXPERIENCE.md) adds environments and evidence provenance in a separate stream. This 0.1 specification remains available for existing clients.

**Catalog profile** · [White paper](WHITEPAPER.md) · [Events](trace.json) · [Test vectors](vectors.json)

This document defines a small, deterministic profile that a second implementer can reproduce. Its single stream is `catalog`. A target is the exact tuple `(stream, method, revision, scope)`. A consumer checks that tuple immediately before a contemplated use. It must never silently substitute a different scope or revision.

The terms **must**, **should** and **may** describe required, recommended and optional behavior for this draft. Network federation, identity verification, remote writes, timestamps, payments and consensus remain outside this profile.

## 1. Query contract

Given a cursor, connection state and target, return one JSON object. For example, run `python3 replay.py --at 8 --revision v1 --scope sku`.

```json
{"stream":"catalog","cursor":8,"method":"import","revision":"v1","scope":"sku","status":"BLOCK","reason":"stopped"}
```

The cursor is the number of contiguous events applied from the beginning. Use the first matching row, in order.

| Condition | Status | Reason |
|---|---|---|
| Disconnected, incomplete, invalid sync or no successful sync yet | HOLD | stale |
| The target depends on a withdrawn rule | BLOCK | revoked |
| No exact target | HOLD | unknown |
| Registered, awaiting review | HOLD | pending |
| Reproduced failure, awaiting a reviewer decision | HOLD | counterexample |
| Reviewer confirmed the stop | BLOCK | stopped |
| Reviewer approved the target | ALLOW | approved |

**HOLD** requires fresh evidence or review. **BLOCK** rejects this exact application. Neither permits automatic use. **ALLOW** says the version passed the profile's checks at this cursor. The caller must still check local permissions, inputs and outputs. The cursor identifies the history to inspect when explaining a decision.

## 2. Event format

Each event is a JSON object. The common fields are `stream` (the string `catalog`), `seq` (positive integer starting at 1), `id` (unique nonempty ASCII string), `kind` and `actor`. References use earlier event IDs within this stream. Field names, scope and revision strings are case sensitive. Senders must use unique JSON keys and the field types below.

| Kind | Actor in fixture | Additional required fields |
|---|---|---|
| `knowledge` | `source` | `scope`, `rule` |
| `method` | `author` | `method`, `revision`, `requires` mapping each scope to a knowledge ID. v2 adds `parent` and `fix` |
| `use` | `client-a` | `method`, `revision`, `scope`, `input` |
| `feedback` | `client-a` | `use` ID, typed `expected` and `actual` values |
| `decision` | `reviewer` | `action` = `approve`, target fields and `samples` array, or `action` = `stop`, target fields and `feedback` ID |
| `decision` | `source` | `action` = `revoke`, `knowledge` ID |

The actor labels allow deterministic role checks in this example. They carry no authentication. Unknown event kinds, unknown actions, wrong roles, broken references or invalid transitions must fail synchronization. Additional descriptive fields have no effect on transitions and remain part of the event for duplicate checks. New semantics require a separate negotiated profile.

### Catalog rules

- `sku` uses `preserve_text`. Inputs are strings of 1–64 ASCII letters or digits. The expected result is the original string. When all characters are digits, `import/v1` removes leading zeros, leaving one zero for an all-zero input. Other strings pass unchanged. `import/v2` preserves the string.
- `quantity` uses `integer`. Inputs are strings of 1–15 ASCII digits. The expected result and the v1 output are the base-10 integer. JSON booleans are invalid as integer outcomes. v2 has no quantity scope.
- These functions are built in. A reader must never evaluate submitted code, commands or instructions. The trace contains only synthetic observations.

## 3. Applying a record

1. **Knowledge.** Register an allowed scope and its matching rule. Revocation names a registered knowledge ID. It permanently blocks dependent targets in this profile, including a previously stopped revision.
2. **Method.** Register `import/v1` for both scopes, with one active matching knowledge ID per scope. Each target begins pending. Reject redefinition. Register `import/v2` only for `sku`, with the same rule ID, `parent` equal to `v1`, and `fix` equal to the feedback ID cited by the reviewer who stopped v1 for that scope.
3. **Approval.** Approve only a pending target with an active rule. The reviewer must retest every supplied sample. The sample list must include `["12345","A102"]` for codes or `["07","12"]` for quantities. For v2 also require the actual failing input and `"00007"`. Reject if any output differs from the expected value. Approval changes only that exact target.
4. **Use.** At the preceding position the target must be approved with its rule active. Save the exact target and input. Merely fetching a record has no effect.
5. **Feedback.** Resolve the referenced use. Recompute both expected and actual results, checking types and values. Reject inconsistent reports. A matching result leaves the current state unchanged. The first reproducible failure of an approved target puts that target on hold and records its feedback ID. Repeat reports cannot restore approval or multiply the impact.
6. **Stop.** A reviewer must reference the recorded failure, match the target, check that it is awaiting review and reproduce the failure again. The decision blocks only this target. A change to another revision cannot clear the stop.

The catalog has no reinstatement action or implicit promotion. A production design will need separate rules for disputed findings, expiry, reviewer rotation and recovery after a mistaken withdrawal.

## 4. Replication

Start with cursor and highest accepted head equal to zero, and freshness false. `head` is the last available sequence reported by the trusted fixture server.

1. Invalidate freshness on disconnection and before each synchronization. Reject a head below any previously accepted head, including one observed during partial synchronization.
2. Accept a new event only if its sequence equals cursor + 1 and does not exceed the supplied head. An identical previously applied ID and JSON object is an idempotent redelivery. Ignore object key order, preserve array order and value types. Reject conflicting IDs, a different event at an old sequence, or gaps.
3. Apply and retain each valid record in order. On failure keep the valid prefix, leave the replica stale and report the error. Never skip a bad record to reach a later approval.
4. A successful synchronization is fresh only when cursor equals head. Before acting on a queued plan, synchronize again and query the exact target. Without a successful refresh, hold the action.

The example tracks connectivity explicitly. No background listener or time-based freshness guarantee exists. A returned result describes only the checked snapshot. Concurrent publication and execution are an open problem.

### Read-only HTTP binding

`python3 network.py --serve` prints a loopback URL and serves the complete trace. Send a GET request to the printed port with the following path.

```http
GET /v0/streams/catalog/events?after=10 HTTP/1.1
```

```json
{"stream":"catalog","head":11,"events":[{"stream":"catalog","seq":11,"id":"e11","kind":"decision","actor":"source","action":"revoke","knowledge":"e1"}]}
```

The single `after` value is 1–18 decimal digits, with zero requesting the whole stream. HTTP 200 supplies exactly the suffix from `after + 1` through `head`, inclusive. An up-to-date reader receives an empty array. A malformed cursor returns 400, a missing path 404 and a cursor beyond the server head 409. Non-GET requests cannot modify the log.

The HTTP reader must reject duplicate JSON keys, a wrong stream or an incomplete sequence range before passing a snapshot to the replica. Such a rejected envelope cannot advance the highest accepted head. Once the envelope passes these checks, the replica applies section 4, including preserving its accepted head on an invalid event. Timeout, malformed response or unsuccessful status leaves a client on hold.

## 5. Independent implementation challenge

Read [trace.json](trace.json). Each [vector](vectors.json) has the layout `[cursor, connected, revision, scope, expectedStatus, expectedReason]`. Start a fresh replica, apply exactly that prefix with the same head, disconnect if requested, then query `import`. Compare all seven response fields. In particular, the same cursor and revision can give different results for different scopes.

Also try a missed update, duplicate delivery, changed event with a reused ID and a decreasing head. State which tests you ran and attach the smallest mismatching pair of input and output. Passing these vectors demonstrates agreement on the published cases only.
