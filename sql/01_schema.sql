-- SQLite tables for the clean data (loaded from data/clean/*.csv by python/cross_check.py)
DROP TABLE IF EXISTS order_lines;
DROP TABLE IF EXISTS orders;

CREATE TABLE orders (
    order_id        INTEGER PRIMARY KEY,
    order_date      TEXT    NOT NULL,          -- 'YYYY-MM-DD'
    customer_id     INTEGER NOT NULL,
    territory       TEXT,
    country         TEXT,
    region_group    TEXT,
    revenue         REAL    NOT NULL CHECK (revenue > 0),   -- SubTotal: products only, no tax or shipping
    tax             REAL,
    freight         REAL,
    n_lines         INTEGER NOT NULL,
    has_bikes       INTEGER NOT NULL CHECK (has_bikes IN (0, 1)),
    has_accessories INTEGER NOT NULL CHECK (has_accessories IN (0, 1)),
    has_clothing    INTEGER NOT NULL CHECK (has_clothing IN (0, 1))
);

CREATE TABLE order_lines (
    order_id     INTEGER NOT NULL REFERENCES orders(order_id),
    line_id      INTEGER NOT NULL,
    product_id   INTEGER NOT NULL,
    product_name TEXT,
    category     TEXT    NOT NULL,
    subcategory  TEXT,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   REAL    NOT NULL,
    line_total   REAL    NOT NULL,
    PRIMARY KEY (order_id, line_id)
);

CREATE INDEX idx_orders_customer ON orders(customer_id, order_date, order_id);
