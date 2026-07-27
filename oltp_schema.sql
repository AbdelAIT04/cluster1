-- Schéma OLTP normalisé — base "retail"
-- psql -h localhost -U postgres -d retail

DROP TABLE IF EXISTS payments, sales, products, customers, stores, calendar CASCADE;

CREATE TABLE customers (
    customer_id     BIGINT PRIMARY KEY,
    first_name      VARCHAR(50)  NOT NULL,
    last_name       VARCHAR(50)  NOT NULL,
    email           VARCHAR(120) NOT NULL,
    country         VARCHAR(50)  NOT NULL,
    loyalty_level   VARCHAR(20)  NOT NULL,   -- Bronze / Silver / Gold / Platinum
    signup_date     DATE         NOT NULL
);

CREATE TABLE products (
    product_id      BIGINT PRIMARY KEY,
    product_name    VARCHAR(100) NOT NULL,
    category        VARCHAR(50)  NOT NULL,
    unit_price      NUMERIC(10,2) NOT NULL
);

CREATE TABLE stores (
    store_id        INT PRIMARY KEY,
    store_name      VARCHAR(100) NOT NULL,
    country         VARCHAR(50)  NOT NULL,
    city            VARCHAR(80)  NOT NULL
);

-- Table de référence calendaire (utilisée en OLTP pour la requête 6)
CREATE TABLE calendar (
    date_id     DATE PRIMARY KEY,
    day         INT NOT NULL,
    month       INT NOT NULL,
    quarter     INT NOT NULL,
    year        INT NOT NULL,
    month_name  VARCHAR(20) NOT NULL
);

-- Une ligne = un produit vendu dans une transaction
CREATE TABLE sales (
    sale_id      BIGINT PRIMARY KEY,
    sale_date    DATE   NOT NULL REFERENCES calendar(date_id),
    customer_id  BIGINT NOT NULL REFERENCES customers(customer_id),
    store_id     INT    NOT NULL REFERENCES stores(store_id),
    product_id   BIGINT NOT NULL REFERENCES products(product_id),
    quantity     INT    NOT NULL
);

-- 1 paiement par vente (montant + moyen de paiement séparés de la transaction)
CREATE TABLE payments (
    payment_id      BIGINT PRIMARY KEY,
    sale_id         BIGINT NOT NULL UNIQUE REFERENCES sales(sale_id),
    amount          NUMERIC(12,2) NOT NULL,
    payment_method  VARCHAR(20) NOT NULL   -- CB / Espèces / Chèque / Virement
);

-- Index sur les clés étrangères pour les jointures
CREATE INDEX idx_sales_customer ON sales(customer_id);
CREATE INDEX idx_sales_store    ON sales(store_id);
CREATE INDEX idx_sales_product  ON sales(product_id);
CREATE INDEX idx_sales_date     ON sales(sale_date);
CREATE INDEX idx_payments_sale  ON payments(sale_id);
