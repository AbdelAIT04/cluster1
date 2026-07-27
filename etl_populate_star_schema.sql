-- À exécuter APRES avoir créé et rempli les tables OLTP, et créé les tables star_schema.sql

INSERT INTO dim_customers (customer_id, full_name, country, loyalty_level)
SELECT customer_id, first_name || ' ' || last_name, country, loyalty_level
FROM customers;

INSERT INTO dim_products (product_id, product_name, category)
SELECT product_id, product_name, category
FROM products;

INSERT INTO dim_stores (store_id, store_name, country, city)
SELECT store_id, store_name, country, city
FROM stores;

INSERT INTO dim_date (date_id, day, month, quarter, year, month_name)
SELECT date_id, day, month, quarter, year, month_name
FROM calendar;

-- Le plus gros volume : jointure unique pour dénormaliser sales + products + payments
INSERT INTO fact_sales (sale_id, date_id, customer_id, store_id, product_id, quantity, unit_price, amount, payment_method)
SELECT
    s.sale_id,
    s.sale_date,
    s.customer_id,
    s.store_id,
    s.product_id,
    s.quantity,
    p.unit_price,
    pay.amount,
    pay.payment_method
FROM sales s
JOIN products p  ON p.product_id = s.product_id
JOIN payments pay ON pay.sale_id = s.sale_id;

ANALYZE dim_customers;
ANALYZE dim_products;
ANALYZE dim_stores;
ANALYZE dim_date;
ANALYZE fact_sales;
