-- Version 2 stores signed deltas in a new table.
DROP VIEW stock_balance;
DROP VIEW ledger;

CREATE TABLE stock_moves (
    id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL,
    delta INTEGER NOT NULL
);

INSERT INTO stock_moves (id, sku, delta)
SELECT id, sku,
       CASE kind
           WHEN 'in' THEN qty
           WHEN 'out' THEN -qty
           WHEN 'return' THEN qty
       END
FROM movements
WHERE kind IN ('in', 'out', 'return');

DROP TABLE movements;

CREATE VIEW ledger AS SELECT sku, delta FROM stock_moves;
CREATE VIEW stock_balance AS
SELECT sku, SUM(delta) AS balance FROM ledger GROUP BY sku;
