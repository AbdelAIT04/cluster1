"""
Génère et insère les données OLTP : 2 000 000 clients, 150 000 produits, 250 magasins,
un calendrier 2020-2025, et 50 000 000 ventes + paiements associés.

Installation :
    pip install psycopg2-binary numpy

Usage :
    python generate_oltp_data.py
    python generate_oltp_data.py --only sales   (pour ne (re)générer que sales+payments)
"""

import argparse
import io
import time
import numpy as np
import psycopg2

DB = dict(host="localhost", port=5432, dbname="retail", user="postgres", password="postgres")

COUNTRIES = ["France", "Belgique", "Suisse", "Canada", "Maroc", "Tunisie", "Senegal"]
LOYALTY = ["Bronze", "Silver", "Gold", "Platinum"]
LOYALTY_WEIGHTS = [0.45, 0.30, 0.18, 0.07]
CATEGORIES = ["Alimentaire", "Electronique", "Vetements", "Maison", "Sport", "Beaute", "Jouets", "Livres"]
PAYMENT_METHODS = ["CB", "Especes", "Cheque", "Virement"]
PAYMENT_WEIGHTS = [0.6, 0.15, 0.05, 0.2]


def get_conn():
    conn = psycopg2.connect(**DB)
    conn.autocommit = False
    return conn


def copy_rows(cur, table, columns, row_iter_str):
    buf = io.StringIO(row_iter_str)
    cur.copy_expert(f"COPY {table} ({','.join(columns)}) FROM STDIN", buf)


def gen_customers(n=2_000_000, batch=200_000):
    rng = np.random.default_rng(1)
    conn = get_conn()
    cur = conn.cursor()
    t0 = time.time()
    start = 1
    day0 = np.datetime64("2015-01-01")
    day1 = np.datetime64("2025-12-31")
    span = (day1 - day0).astype(int)
    while start <= n:
        m = min(batch, n - start + 1)
        ids = np.arange(start, start + m)
        countries = rng.choice(COUNTRIES, size=m)
        loyalty = rng.choice(LOYALTY, size=m, p=LOYALTY_WEIGHTS)
        signup = day0 + rng.integers(0, span + 1, size=m).astype("timedelta64[D]")

        buf = io.StringIO()
        for i in range(m):
            cid = ids[i]
            buf.write(f"{cid}\tPrenom{cid}\tNom{cid}\tclient{cid}@mail.com\t{countries[i]}\t{loyalty[i]}\t{signup[i]}\n")
        buf.seek(0)
        cur.copy_expert("COPY customers (customer_id, first_name, last_name, email, country, loyalty_level, signup_date) FROM STDIN", buf)
        conn.commit()
        start += m
        print(f"[customers] {start-1}/{n} ({time.time()-t0:.1f}s)")
    cur.close(); conn.close()


def gen_products(n=150_000):
    rng = np.random.default_rng(2)
    conn = get_conn()
    cur = conn.cursor()
    ids = np.arange(1, n + 1)
    categories = rng.choice(CATEGORIES, size=n)
    prices = np.round(rng.uniform(1, 500, size=n), 2)

    buf = io.StringIO()
    for i in range(n):
        buf.write(f"{ids[i]}\tProduit{ids[i]}\t{categories[i]}\t{prices[i]}\n")
    buf.seek(0)
    cur.copy_expert("COPY products (product_id, product_name, category, unit_price) FROM STDIN", buf)
    conn.commit()
    cur.close(); conn.close()
    print(f"[products] {n} lignes insérées")


def gen_stores(n=250):
    rng = np.random.default_rng(3)
    conn = get_conn()
    cur = conn.cursor()
    ids = np.arange(1, n + 1)
    countries = rng.choice(COUNTRIES, size=n)

    buf = io.StringIO()
    for i in range(n):
        buf.write(f"{ids[i]}\tMagasin{ids[i]}\t{countries[i]}\tVille{ids[i]}\n")
    buf.seek(0)
    cur.copy_expert("COPY stores (store_id, store_name, country, city) FROM STDIN", buf)
    conn.commit()
    cur.close(); conn.close()
    print(f"[stores] {n} lignes insérées")


def gen_calendar(start="2020-01-01", end="2025-12-31"):
    conn = get_conn()
    cur = conn.cursor()
    days = np.arange(np.datetime64(start), np.datetime64(end) + np.timedelta64(1, "D"))
    buf = io.StringIO()
    for d in days:
        d_py = d.astype("datetime64[D]").astype(object)
        buf.write(f"{d_py}\t{d_py.day}\t{d_py.month}\t{(d_py.month-1)//3+1}\t{d_py.year}\t{d_py.strftime('%B')}\n")
    buf.seek(0)
    cur.copy_expert("COPY calendar (date_id, day, month, quarter, year, month_name) FROM STDIN", buf)
    conn.commit()
    cur.close(); conn.close()
    print(f"[calendar] {len(days)} lignes insérées")


def gen_sales_and_payments(n=50_000_000, batch=500_000, n_customers=2_000_000, n_products=150_000, n_stores=250):
    rng = np.random.default_rng(4)
    conn = get_conn()
    cur = conn.cursor()

    # charge les prix produits en mémoire pour calculer amount sans jointure
    cur.execute("SELECT product_id, unit_price FROM products ORDER BY product_id")
    rows = cur.fetchall()
    unit_prices = np.zeros(n_products + 1)
    for pid, price in rows:
        unit_prices[pid] = float(price)

    day0 = np.datetime64("2020-01-01")
    day1 = np.datetime64("2025-12-31")
    span = (day1 - day0).astype(int)

    t0 = time.time()
    start = 1
    while start <= n:
        m = min(batch, n - start + 1)
        sale_ids = np.arange(start, start + m, dtype=np.int64)
        sale_dates = day0 + rng.integers(0, span + 1, size=m).astype("timedelta64[D]")
        customer_ids = rng.integers(1, n_customers + 1, size=m, dtype=np.int64)
        store_ids = rng.integers(1, n_stores + 1, size=m, dtype=np.int64)
        product_ids = rng.integers(1, n_products + 1, size=m, dtype=np.int64)
        quantities = rng.integers(1, 11, size=m, dtype=np.int64)
        amounts = np.round(quantities * unit_prices[product_ids], 2)
        payment_methods = rng.choice(PAYMENT_METHODS, size=m, p=PAYMENT_WEIGHTS)

        buf_sales = io.StringIO()
        buf_payments = io.StringIO()
        for i in range(m):
            sid = sale_ids[i]
            buf_sales.write(f"{sid}\t{sale_dates[i]}\t{customer_ids[i]}\t{store_ids[i]}\t{product_ids[i]}\t{quantities[i]}\n")
            buf_payments.write(f"{sid}\t{sid}\t{amounts[i]}\t{payment_methods[i]}\n")
        buf_sales.seek(0); buf_payments.seek(0)

        cur.copy_expert("COPY sales (sale_id, sale_date, customer_id, store_id, product_id, quantity) FROM STDIN", buf_sales)
        cur.copy_expert("COPY payments (payment_id, sale_id, amount, payment_method) FROM STDIN", buf_payments)
        conn.commit()

        start += m
        print(f"[sales+payments] {start-1}/{n} ({time.time()-t0:.1f}s)")

    cur.close(); conn.close()
    print(f"[sales+payments] terminé en {time.time()-t0:.1f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=["customers", "products", "stores", "calendar", "sales"], default=None)
    args = parser.parse_args()

    if args.only in (None, "customers"):
        gen_customers()
    if args.only in (None, "products"):
        gen_products()
    if args.only in (None, "stores"):
        gen_stores()
    if args.only in (None, "calendar"):
        gen_calendar()
    if args.only in (None, "sales"):
        gen_sales_and_payments()
