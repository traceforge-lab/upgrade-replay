-- 10 units received, 3 shipped, 1 returned: the balance must stay at 8.
INSERT INTO movements (id, sku, kind, qty) VALUES
    (1, 'A-100', 'in', 6),
    (2, 'A-100', 'in', 4),
    (3, 'A-100', 'out', 2),
    (4, 'A-100', 'out', 1),
    (5, 'A-100', 'return', 1),
    (6, 'B-200', 'in', 5);
