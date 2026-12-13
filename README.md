# QA portfolio: API, UI and database checks

Educational examples: a local call-queue simulator with an HTTP API and SQLite, plus a SQL audit of imported payments. No real calls or payments are made.

## What is tested

Python and pytest; the HTTP API via requests; SQLite state after business operations; FIFO queueing; distribution to available agents; protection against duplicate requests and assigning two calls to one agent at the same time. UI scenarios in Selenium and Playwright verify state transitions, error messages, and UI consistency with the API.

The example in `examples/banking` checks reconciliation of invoices, payments, and ledger entries: duplicates, currencies, overpayments, missing references, and debit/credit balance. Its tests are in `tests/sql`.

`examples/desktop/TEST_PLAN.md` contains a separate educational manual-test plan for a file recovery utility: test data, checksums, permissions, media errors, and a defect template.

The main scenario: an agent answers a call, a second call waits, and after the first call ends the second one is assigned to the same agent. Retrying the end request for the first call must not free the agent who is already handling the second one.

The service under test is included in the project, so the examples run locally and do not depend on public APIs. It models the queue and call states; SIP, CSTA, audio, and real telephony devices are not implemented.

## Running

From the project folder:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest --junitxml=reports/api.xml
.venv/bin/python -m qa_portfolio --port 8000
```

Open http://127.0.0.1:8000. Add `agent-a`, create two calls, answer the first one and end it: the second call becomes `ringing`.

The Selenium test runs separately and requires Chrome/Chromium and a compatible driver (Selenium Manager can pick one):

```bash
.venv/bin/python -m pytest tests/ui/test_call_lifecycle.py --junitxml=reports/selenium.xml
```

For Playwright, install Chromium and run the three browser scenarios:

```bash
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest tests/ui/test_playwright.py --junitxml=reports/playwright.xml
```

Playwright checks FIFO and repeated call ending, an invalid number, and the conflict when adding a duplicate operator. State snapshots are saved to `reports/`. The combined test run and browser installation are described in `.github/workflows/tests.yml`.

The service binds to localhost. The demo SQLite file is stored in `data/demo.sqlite3`; each automated test uses its own temporary database and a random free port.

## API contract

| Request | Result |
| --- | --- |
| `GET /api/health` | `200`, `{"status":"ok"}` |
| `GET /api/state` | `200`, `agents` and `calls` arrays |
| `POST /api/agents`, `{"id":"agent-a"}` | `201`; duplicate ID — `409` |
| `POST /api/calls`, `{"caller":"+12025550101"}`, `Idempotency-Key` header | `201`; repeating the same request — `200` with the same ID; a different caller with the same key — `409` |
| `POST /api/calls/{id}/answer`, `{}` | `200`: ringing → active; repeating answer on active keeps the state; queued/ended — `409` |
| `POST /api/calls/{id}/end`, `{}` | `200`: → ended, releases the agent and assigns the next call; a repeat does not change other calls |

Caller — 7–15 digits with an optional `+`; artificial numbers are used. Invalid data — `400`, wrong Content-Type — `415`, body larger than 16 KiB — `413`, missing call — `404`.

## Key design decisions

Call assignment and the agent state change happen in a single SQLite transaction. A unique index forbids two live calls per agent. The queue is ordered by record number, and a repeated incoming request is detected by the `Idempotency-Key` header. Each test gets its own database; the concurrency scenario fires two HTTP requests through a synchronization barrier.

The full list of scenarios and testing limitations is in `TEST_PLAN.md`; run results are in `VALIDATION.md`.
