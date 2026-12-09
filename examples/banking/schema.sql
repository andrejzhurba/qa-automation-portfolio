-- Staging tables permit inconsistent imports so the audit can report them.
CREATE TABLE invoices (
    id TEXT PRIMARY KEY,
    currency TEXT NOT NULL,
    face_value_minor INTEGER NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE payments (
    id TEXT PRIMARY KEY,
    external_id TEXT NOT NULL,
    invoice_id TEXT NOT NULL,
    currency TEXT NOT NULL,
    amount_minor INTEGER NOT NULL
);

CREATE TABLE ledger_entries (
    id INTEGER PRIMARY KEY,
    payment_id TEXT NOT NULL,
    side TEXT NOT NULL,
    currency TEXT NOT NULL,
    amount_minor INTEGER NOT NULL
);
