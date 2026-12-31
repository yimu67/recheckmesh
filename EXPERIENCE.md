# RecheckMesh experience profile · Draft 0.2

[Event trace](experience_trace.json) · [Decision vectors](experience_vectors.json) · [Reference client](experience.py) · [HTTP demo](experience_network.py)

Four reports describe the same failure. How many separate trials do they represent? Which operators ran them? Can a reviewer stop the affected procedure while leaving it available in another environment?

This profile answers those questions for one synthetic catalog. A client replays the ordered stream `experience-02` and checks an exact **method, revision, scope and environment** before use. The profile has its own event schema and stream. It shares replication rules with the [0.1 catalog profile](PROTOCOL.md#4-replication).

## 1. Inspect a decision

Use Python 3.10 or later with the standard library. These commands inspect the first failure, the evidence available before review and two decisions immediately after review.

```sh
python3 experience.py --at 22 --input 00123
python3 experience.py --at 27 --input 00123
python3 experience.py --at 28
python3 experience.py --at 28 --environment clean
```

The second command returns this snapshot.

```json
{
  "stream": "experience-02",
  "cursor": 27,
  "method": "import",
  "revision": "v1",
  "scope": "sku",
  "environment": "legacy",
  "status": "HOLD",
  "reason": "counterexample",
  "basis": "e22",
  "evidence": {
    "input": "00123",
    "outcome": "fail",
    "report_count": 4,
    "first_reports": ["e22", "e25", "e27"],
    "unreported": 0,
    "operators": ["A", "B"]
  }
}
```

The fourth report completes the evidence pair. The target stays on hold until the reviewer issues `e28`. At cursor 28, `legacy` blocks the faulty import while `clean` still allows it.

The default query uses `import`, `v1`, `sku`, `legacy` at cursor 28. Use `--revision`, `--scope`, `--environment` and `--at` to change the query. With `--trace FILE`, the default cursor is the end of that JSON array. `--offline` simulates disconnection after replay.

## 2. Event contract

A trace is a JSON array. Each object must contain exactly the common fields and the fields for its kind. Reject duplicate keys, extra or missing fields, unknown kinds, unauthorized actors, broken references and invalid transitions. Names and values are case sensitive.

The five common fields are `stream` equal to `experience-02`, `seq` a positive integer starting at 1, `id` a unique nonempty ASCII string, `kind` and `actor`. A reference must resolve to an earlier event of the required kind in this stream. All values are strings except `seq`, the two arrays below and integer outcomes for quantities.

| Kind | Actor | Additional fields |
|---|---|---|
| `knowledge` | `source` | `scope`, `rule` |
| `register` | `author` | `method`, `revision`, `scope`, `environment`, `knowledge` ID. Only v2 also requires `parent` and `fix` |
| `trial` | Any lab | `target` registration ID, `mode`, `input` |
| `report` | Any lab subject to the origin rule | `trial` ID, `expected`, `actual` |
| `approve` | `reviewer` | `target` registration ID, `samples` array of input strings |
| `stop` | `reviewer` | `target` registration ID, `reports` array of two report IDs |
| `revoke` | `source` | `knowledge` ID |

The labs `lab-a` and `lab-a2` belong to operator A. Lab `lab-b` belongs to operator B. Resolve the group from the **trial actor**. An event cannot supply its own operator field.

## 3. Rules and registrations

Each knowledge event defines one of two allowed scope and rule pairs. Recompute outcomes locally using these built-in procedures. Never execute instructions or code supplied in a trace.

- **`sku` with `preserve_text`** accepts 1–64 ASCII letters or digits. The expected value is the exact input string. In `legacy`, `import/v1` strips leading zeros from all-digit strings, keeping a single zero for an all-zero string. Other strings pass unchanged. In `clean`, v1 preserves every valid code. Version v2 preserves every valid code.
- **`quantity` with `integer`** accepts 1–15 ASCII digits. The expected value and v1 output in either environment are the base-10 integer. For example, `"07"` yields `7`. Require integer JSON tokens for integer fields. Reject booleans, fractions, exponent notation and numeric strings in integer positions.

Register each target tuple once. The method must be `import`, the revision `v1` or `v2`, and the environment `legacy` or `clean`. The referenced knowledge must be active and match the scope. The initial state is `pending`.

For v1 the required challenge input is `"12345"` for codes and `"07"` for quantities. Version v2 covers codes only. Its `parent` must identify a stopped v1 registration with the same method, scope, environment and knowledge ID. Its `fix` must name either report cited in the parent stop. The input of that report's trial becomes the v2 challenge.

## 4. Trials, reports and review

Apply events in sequence. A stopped target or withdrawn rule forbids further trials, approvals and stops for that target.

**Trial.** Validate the input and save the originating lab, registration and exact input. Mode `test` is allowed in the `pending`, `counterexample` and `approved` states. Mode `use` requires approval at the preceding cursor. A trial starts with no reported outcome.

**Report.** The first report for each trial must come from the trial's own lab. Any lab may later relay that result. Every report must match the recomputed expected and actual values in both type and value. A reproducible mismatch on a pending or approved target changes its reason to `counterexample`. Preserve the first such report as its basis until a decision supersedes it. Further reports cannot clear the hold.

**Stop.** Require a target held for a counterexample. Both cited reports must resolve to trials on this exact target and the same exact input, run by different operator groups. Recompute the mismatch. A forwarded report retains its trial's origin. Equal outputs from different inputs cannot form a pair. A valid stop blocks only this registration.

**Approval.** Require a pending target and passing reports from both operator groups on its exact challenge input. The reviewer must also rerun **every** supplied sample. Reject any failure. The array must cover all required inputs, even when some samples repeat. On success, set only this registration to `approved`.

| Target | Required samples |
|---|---|
| v1 code | `"12345"`, `"A102"` |
| v1 quantity | `"07"`, `"12"` |
| v2 code | `"12345"`, `"A102"`, `"00007"` and every distinct reported failing input of the parent known at approval time |

**Withdrawal and late reports.** A source may revoke a known rule once, permanently blocking every registration that depends on it. Reports on existing trials remain valid after a stop or withdrawal. A parent failure reported before v2 approval expands the required regression set, including failures outside the stop pair. Late reports preserve existing stops, withdrawals and earlier v2 approvals.

## 5. Query and evidence

Return the nine top-level fields shown in section 1 excluding optional `evidence`. Echo the exact target. Use the first matching row. `basis` holds an event ID or JSON `null`.

| Condition | Status | Reason | Basis |
|---|---|---|---|
| Offline, unsynchronized, incomplete or failed refresh | HOLD | stale | `null` |
| No exact registration | HOLD | unknown | `null` |
| Withdrawn rule | BLOCK | revoked | Withdrawal |
| Awaiting initial approval | HOLD | pending | Registration |
| Unresolved failure | HOLD | counterexample | First failing report |
| Stopped | BLOCK | stopped | Stop |
| Approved | ALLOW | approved | Approval |

Only `ALLOW` permits consideration under local execution policy. The caller must still check permissions and outputs.

With `--input`, append historical evidence for that exact target and input. Count each accepted report event in `report_count`, including relays. List one first report ID per reported trial in **trial creation order** in `first_reports`. Count trials lacking a report in `unreported`. List distinct groups of reported trials alphabetically in `operators`. The deterministic `outcome` is `pass` or `fail` once reported. Otherwise it is `unknown`. An unseen input has zero counts and empty lists. Historical evidence never overrides a stale decision.

## 6. Replication and independent implementation

Follow [section 4 of the catalog protocol](PROTOCOL.md#4-replication), substituting the stream name and path below. Use `python3 experience_network.py` for two local replicas or add `--serve` for the complete read-only trace.

```http
GET /v0/streams/experience-02/events?after=0 HTTP/1.1
```

A returning client requests events after its last contiguous cursor. Hold queued work until a successful refresh reaches the trusted head. In the demo, client B disconnects at 20 and reconnects at 28. Check that it blocks legacy codes while allowing clean codes and legacy quantities.

Implement a client independently using the [35 events](experience_trace.json). Each [test vector](experience_vectors.json) gives `[cursor, connected, revision, scope, environment, status, reason, basis]`. Replay that prefix with head equal to cursor, disconnect if requested, query `import` and compare all nine fields. Try replacing the stop pair with `["e22","e25"]`. Both trials belong to A, so synchronization must fail and leave the client stale.

The demo trusts scripted actor groups and a single server. Both replicas run the same implementation. Agreement demonstrates behavior on these cases only. Real operator independence, identity verification and deployment across organizations remain open questions.
