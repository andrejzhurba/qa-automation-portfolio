# SQL audit of imported payments

An educational dataset for testing invoice settlements and ledger reconciliation. All identifiers and amounts are synthetic. The example does not connect to a bank or implement a factoring product.

Amounts are stored as integer minor units: `100000` is UAH 1,000.00. The staging schema deliberately allows duplicate external IDs and missing references so imported inconsistencies can be audited before processing.

`audit.sql` checks:

- missing invoices and payment references;
- duplicate or empty external payment IDs;
- non-positive payments and overpaid invoices;
- payment/ledger currency mismatches;
- debit/credit balance and ledger totals against payment amounts;
- a closed invoice with an outstanding balance.

Run the regression tests from the repository root:

```bash
python -m pytest tests/sql -v
```

The tests start with valid data, introduce one defect at a time, and check the audit finding. A separate boundary case settles an invoice exactly and verifies that no false positive is raised.

To inspect a database, load `schema.sql` and `valid_data.sql` into SQLite, then run:

```bash
python examples/banking/audit.py path/to/staging.sqlite3
```

The audit opens the supplied database in read-only mode. The business assumptions in this example must be checked against actual requirements before using the queries in another system.

## Manual investigation example

Two imported records use external ID `ext-1`. To reproduce, update `pay-2.external_id` to `ext-1` in the fixture. Expected: the audit reports `DUPLICATE_EXTERNAL_ID: ext-1`. A bug report should include both record IDs, correlation IDs from the import logs, the input payloads and the reconciliation query result. The production policy for replaying a payment must come from the service contract.

For Kibana, useful filters are the payment's external ID, a correlation/trace ID, the service name and the request time window. An example KQL filter, if those fields exist in the project's index, is:

```text
service.name: "payments" and external_id: "ext-1"
```

## UAT checks to discuss with a business analyst

Check partial and full settlement, retry handling, currency rules, rounding, cancelled imports, status transitions and permission boundaries. Agree on invoice balances and expected accounting entries before accepting the release. This example tests imported data; it does not prove the complete UI/API payment workflow.
