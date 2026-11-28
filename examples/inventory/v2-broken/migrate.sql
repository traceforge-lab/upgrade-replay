-- Version 2 (broken): returns are not carried over to the new table.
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
       END
FROM movements
WHERE kind IN ('in', 'out');

DROP TABLE movements;

CREATE VIEW ledger AS SELECT sku, delta FROM stock_moves;
CREATE VIEW stock_balance AS
SELECT sku, SUM(delta) AS balance FROM ledger GROUP BY sku;
