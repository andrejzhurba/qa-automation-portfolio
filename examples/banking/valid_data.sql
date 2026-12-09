INSERT INTO invoices VALUES
    ('inv-1', 'UAH', 100000, 'open'),
    ('inv-2', 'UAH', 50000, 'closed');

INSERT INTO payments VALUES
    ('pay-1', 'ext-1', 'inv-1', 'UAH', 40000),
    ('pay-2', 'ext-2', 'inv-1', 'UAH', 10000),
    ('pay-3', 'ext-3', 'inv-2', 'UAH', 50000);

INSERT INTO ledger_entries VALUES
    (1, 'pay-1', 'debit', 'UAH', 40000),
    (2, 'pay-1', 'credit', 'UAH', 40000),
    (3, 'pay-2', 'debit', 'UAH', 10000),
    (4, 'pay-2', 'credit', 'UAH', 10000),
    (5, 'pay-3', 'debit', 'UAH', 50000),
    (6, 'pay-3', 'credit', 'UAH', 50000);
