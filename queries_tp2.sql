-- ============================================================
-- Q1-Q3 : création des tables + génération des données
-- => voir oltp_schema.sql, generate_oltp_data.py, star_schema.sql, etl_populate_star_schema.sql
-- ============================================================

-- ============================================================
-- Q4. Pourquoi accepte-t-on la duplication de données en OLAP ?
-- ============================================================
-- Réponse (à mettre dans le rapport, pas une requête) :
-- En OLAP on privilégie la vitesse de lecture sur de gros volumes plutôt que l'espace disque
-- ou la cohérence à l'écriture. En dénormalisant (ex: full_name, category, unit_price
-- recopiés directement dans fact_sales), on supprime des jointures coûteuses au moment de
-- la requête : le moteur scanne une seule table au lieu d'en recombiner 3 ou 4. La donnée
-- est répétée (le nom du produit apparaît sur chaque ligne de vente) mais comme l'OLAP est
-- alimenté par batch (ETL) et non modifié ligne à ligne comme en OLTP, le risque
-- d'incohérence lié à la duplication est maîtrisé.

-- ============================================================
-- Q5. CA total par pays — OLTP (JOIN lourds : sales + customers + payments)
-- ============================================================
SELECT c.country,
       SUM(pay.amount) AS ca_total
FROM sales s
JOIN customers c  ON c.customer_id = s.customer_id
JOIN payments pay ON pay.sale_id   = s.sale_id
GROUP BY c.country
ORDER BY ca_total DESC;

-- Q5. OLAP — un seul JOIN (fact_sales + dim_customers)
SELECT dc.country,
       SUM(f.amount) AS ca_total
FROM fact_sales f
JOIN dim_customers dc ON dc.customer_id = f.customer_id
GROUP BY dc.country
ORDER BY ca_total DESC;


-- ============================================================
-- Q6. CA mensuel par catégorie — OLTP (sales + products + payments + calendar)
-- ============================================================
SELECT cal.year, cal.month, p.category,
       SUM(pay.amount) AS ca
FROM sales s
JOIN products p   ON p.product_id = s.product_id
JOIN payments pay ON pay.sale_id  = s.sale_id
JOIN calendar cal ON cal.date_id  = s.sale_date
GROUP BY cal.year, cal.month, p.category
ORDER BY cal.year, cal.month;

-- Q6. OLAP (fact_sales + dim_products + dim_date)
SELECT d.year, d.month, dp.category,
       SUM(f.amount) AS ca
FROM fact_sales f
JOIN dim_products dp ON dp.product_id = f.product_id
JOIN dim_date d      ON d.date_id     = f.date_id
GROUP BY d.year, d.month, dp.category
ORDER BY d.year, d.month;


-- ============================================================
-- Q7. Les 50 produits les plus rentables (CA total)
-- ============================================================
-- OLTP
SELECT p.product_id, p.product_name, SUM(pay.amount) AS ca_total
FROM sales s
JOIN products p   ON p.product_id = s.product_id
JOIN payments pay ON pay.sale_id  = s.sale_id
GROUP BY p.product_id, p.product_name
ORDER BY ca_total DESC
LIMIT 50;

-- OLAP
SELECT f.product_id, dp.product_name, SUM(f.amount) AS ca_total
FROM fact_sales f
JOIN dim_products dp ON dp.product_id = f.product_id
GROUP BY f.product_id, dp.product_name
ORDER BY ca_total DESC
LIMIT 50;


-- ============================================================
-- Q8. Panier moyen par niveau de fidélité
-- ============================================================
-- OLTP
SELECT c.loyalty_level, AVG(pay.amount) AS panier_moyen
FROM sales s
JOIN customers c  ON c.customer_id = s.customer_id
JOIN payments pay ON pay.sale_id   = s.sale_id
GROUP BY c.loyalty_level
ORDER BY panier_moyen DESC;

-- OLAP
SELECT dc.loyalty_level, AVG(f.amount) AS panier_moyen
FROM fact_sales f
JOIN dim_customers dc ON dc.customer_id = f.customer_id
GROUP BY dc.loyalty_level
ORDER BY panier_moyen DESC;


-- ============================================================
-- Q9. Reprendre Q5/Q6/Q7/Q8 en OLAP et comparer les temps
-- ============================================================
-- => déjà fait ci-dessus pour chaque requête. Chronométrer avec \timing sous psql.
-- Explication attendue dans le rapport : le schéma en étoile réduit le nombre de
-- jointures (1 au lieu de 2-3), les dimensions sont petites (customers/products/stores)
-- donc tiennent facilement en cache, et fact_sales ne contient que des colonnes utiles
-- aux agrégations -> moins d'I/O et un plan d'exécution plus simple (moins de hash joins
-- imbriqués), d'où un gain de performance visible sur les gros volumes.


-- ============================================================
-- Q10. CA mensuel (GROUP BY + DATE_TRUNC)
-- ============================================================
-- OLTP
SELECT date_trunc('month', s.sale_date) AS mois,
       SUM(pay.amount) AS ca
FROM sales s
JOIN payments pay ON pay.sale_id = s.sale_id
GROUP BY mois
ORDER BY mois;

-- OLAP
SELECT date_trunc('month', f.date_id) AS mois,
       SUM(f.amount) AS ca
FROM fact_sales f
GROUP BY mois
ORDER BY mois;


-- ============================================================
-- Q11. Moyenne mobile sur 30 jours (window function)
-- ============================================================
-- OLTP
WITH ca_jour AS (
    SELECT s.sale_date AS jour, SUM(pay.amount) AS ca
    FROM sales s
    JOIN payments pay ON pay.sale_id = s.sale_id
    GROUP BY s.sale_date
)
SELECT jour,
       ca,
       AVG(ca) OVER (ORDER BY jour ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS moyenne_mobile_30j
FROM ca_jour
ORDER BY jour;

-- OLAP
WITH ca_jour AS (
    SELECT date_id AS jour, SUM(amount) AS ca
    FROM fact_sales
    GROUP BY date_id
)
SELECT jour,
       ca,
       AVG(ca) OVER (ORDER BY jour ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS moyenne_mobile_30j
FROM ca_jour
ORDER BY jour;


-- ============================================================
-- Q12. Classer les magasins par CA (RANK)
-- ============================================================
-- OLTP
SELECT st.store_id, st.store_name,
       SUM(pay.amount) AS ca_total,
       RANK() OVER (ORDER BY SUM(pay.amount) DESC) AS rang
FROM sales s
JOIN stores st    ON st.store_id = s.store_id
JOIN payments pay ON pay.sale_id = s.sale_id
GROUP BY st.store_id, st.store_name
ORDER BY rang;

-- OLAP
SELECT ds.store_id, ds.store_name,
       SUM(f.amount) AS ca_total,
       RANK() OVER (ORDER BY SUM(f.amount) DESC) AS rang
FROM fact_sales f
JOIN dim_stores ds ON ds.store_id = f.store_id
GROUP BY ds.store_id, ds.store_name
ORDER BY rang;


-- ============================================================
-- Q13. Top 10 produits — plus forte croissance mensuelle (LAG)
-- ============================================================
-- OLTP
WITH ca_mensuel AS (
    SELECT s.product_id,
           date_trunc('month', s.sale_date) AS mois,
           SUM(pay.amount) AS ca
    FROM sales s
    JOIN payments pay ON pay.sale_id = s.sale_id
    GROUP BY s.product_id, mois
),
croissance AS (
    SELECT product_id, mois, ca,
           LAG(ca) OVER (PARTITION BY product_id ORDER BY mois) AS ca_mois_precedent
    FROM ca_mensuel
)
SELECT product_id, mois, ca, ca_mois_precedent,
       (ca - ca_mois_precedent) / NULLIF(ca_mois_precedent, 0) AS croissance_pct
FROM croissance
WHERE ca_mois_precedent IS NOT NULL
ORDER BY croissance_pct DESC
LIMIT 10;

-- OLAP
WITH ca_mensuel AS (
    SELECT product_id,
           date_trunc('month', date_id) AS mois,
           SUM(amount) AS ca
    FROM fact_sales
    GROUP BY product_id, mois
),
croissance AS (
    SELECT product_id, mois, ca,
           LAG(ca) OVER (PARTITION BY product_id ORDER BY mois) AS ca_mois_precedent
    FROM ca_mensuel
)
SELECT product_id, mois, ca, ca_mois_precedent,
       (ca - ca_mois_precedent) / NULLIF(ca_mois_precedent, 0) AS croissance_pct
FROM croissance
WHERE ca_mois_precedent IS NOT NULL
ORDER BY croissance_pct DESC
LIMIT 10;
