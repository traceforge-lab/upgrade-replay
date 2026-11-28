-- Version 1 stores each movement with a kind and a positive quantity.
CREATE TABLE movements (
    id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('in', 'out', 'return')),
    qty INTEGER NOT NULL CHECK (qty > 0)
);

CREATE VIEW ledger AS
SELECT sku,
       CASE kind WHEN 'out' THEN -qty ELSE qty END AS delta
FROM movements;

CREATE VIEW stock_balance AS
SELECT sku, SUM(delta) AS balance FROM ledger GROUP BY sku;
