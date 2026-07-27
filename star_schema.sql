-- Schéma en étoile — mêmes données, dénormalisées, dans la base "retail"
-- Les tables OLTP (customers, products, stores, sales, payments, calendar) doivent déjà exister.

DROP TABLE IF EXISTS fact_sales, dim_customers, dim_products, dim_stores, dim_date CASCADE;

CREATE TABLE dim_customers (
    customer_id     BIGINT PRIMARY KEY,
    full_name       VARCHAR(100) NOT NULL,
    country         VARCHAR(50)  NOT NULL,
    loyalty_level   VARCHAR(20)  NOT NULL
);

CREATE TABLE dim_products (
    product_id      BIGINT PRIMARY KEY,
    product_name    VARCHAR(100) NOT NULL,
    category        VARCHAR(50)  NOT NULL
);

CREATE TABLE dim_stores (
    store_id        INT PRIMARY KEY,
    store_name      VARCHAR(100) NOT NULL,
    country         VARCHAR(50)  NOT NULL,
    city            VARCHAR(80)  NOT NULL
);

CREATE TABLE dim_date (
    date_id     DATE PRIMARY KEY,
    day         INT NOT NULL,
    month       INT NOT NULL,
    quarter     INT NOT NULL,
    year        INT NOT NULL,
    month_name  VARCHAR(20) NOT NULL
);

-- Table de faits : tout ce qu'il faut pour les analyses, pré-joint, sans normalisation
CREATE TABLE fact_sales (
    sale_id         BIGINT PRIMARY KEY,
    date_id         DATE   NOT NULL REFERENCES dim_date(date_id),
    customer_id     BIGINT NOT NULL REFERENCES dim_customers(customer_id),
    store_id        INT    NOT NULL REFERENCES dim_stores(store_id),
    product_id      BIGINT NOT NULL REFERENCES dim_products(product_id),
    quantity        INT    NOT NULL,
    unit_price      NUMERIC(10,2) NOT NULL,
    amount          NUMERIC(12,2) NOT NULL,
    payment_method  VARCHAR(20) NOT NULL
);

CREATE INDEX idx_fact_date     ON fact_sales(date_id);
CREATE INDEX idx_fact_customer ON fact_sales(customer_id);
CREATE INDEX idx_fact_store    ON fact_sales(store_id);
CREATE INDEX idx_fact_product  ON fact_sales(product_id);
