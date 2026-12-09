WITH invoice_totals AS (
    SELECT i.id, i.face_value_minor, i.status,
           COALESCE(SUM(p.amount_minor), 0) AS paid_minor
    FROM invoices i
    LEFT JOIN payments p ON p.invoice_id = i.id
    GROUP BY i.id, i.face_value_minor, i.status
), ledger_totals AS (
    SELECT p.id, p.amount_minor, COUNT(l.id) AS entry_count,
           COALESCE(SUM(CASE WHEN l.side = 'debit' THEN l.amount_minor ELSE 0 END), 0) AS debit_minor,
           COALESCE(SUM(CASE WHEN l.side = 'credit' THEN l.amount_minor ELSE 0 END), 0) AS credit_minor
    FROM payments p
    LEFT JOIN ledger_entries l ON l.payment_id = p.id
    GROUP BY p.id, p.amount_minor
)
SELECT 'ORPHAN_PAYMENT' AS issue, p.id AS entity
FROM payments p
LEFT JOIN invoices i ON i.id = p.invoice_id
WHERE i.id IS NULL

UNION ALL
SELECT 'PAYMENT_CURRENCY_MISMATCH', p.id
FROM payments p
JOIN invoices i ON i.id = p.invoice_id
WHERE p.currency <> i.currency

UNION ALL
SELECT 'INVALID_AMOUNT', id FROM payments WHERE amount_minor <= 0

UNION ALL
SELECT 'EMPTY_EXTERNAL_ID', id FROM payments WHERE TRIM(external_id) = ''

UNION ALL
SELECT 'DUPLICATE_EXTERNAL_ID', external_id
FROM payments
GROUP BY external_id
HAVING COUNT(*) > 1

UNION ALL
SELECT 'OVERPAID_INVOICE', id
FROM invoice_totals
WHERE paid_minor > face_value_minor

UNION ALL
SELECT 'CLOSED_INVOICE_WITH_BALANCE', id
FROM invoice_totals
WHERE status = 'closed' AND paid_minor <> face_value_minor

UNION ALL
SELECT 'UNBALANCED_LEDGER', id
FROM ledger_totals
WHERE debit_minor <> credit_minor OR entry_count < 2

UNION ALL
SELECT 'LEDGER_AMOUNT_MISMATCH', id
FROM ledger_totals
WHERE debit_minor <> amount_minor OR credit_minor <> amount_minor

UNION ALL
SELECT 'ORPHAN_LEDGER', CAST(l.id AS TEXT)
FROM ledger_entries l
LEFT JOIN payments p ON p.id = l.payment_id
WHERE p.id IS NULL

UNION ALL
SELECT 'LEDGER_CURRENCY_MISMATCH', CAST(l.id AS TEXT)
FROM ledger_entries l
JOIN payments p ON p.id = l.payment_id
WHERE l.currency <> p.currency

ORDER BY issue, entity;
