"""Small SQLite helper layer.

The CSV files stay the source of truth; SQLite mirrors them so the project is
"database ready" (for example, a future scraper or API sync can write into the
same tables). Table names are fixed constants, never user input.
"""
import sqlite3
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "price_pilot.db"

PRODUCTS_TABLE = "products"
OFFERS_TABLE = "offers"


def get_connection(db_path=DB_PATH):
    """Open (and create if needed) the SQLite database."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(str(db_path))


def _table_exists(conn, table):
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    return row is not None


def save_table(df, table, db_path=DB_PATH):
    """Replace a table with the contents of a DataFrame."""
    conn = get_connection(db_path)
    try:
        df.to_sql(table, conn, if_exists="replace", index=False)
    finally:
        conn.close()


def load_table(table, db_path=DB_PATH):
    """Read a table; returns an empty DataFrame if it does not exist."""
    conn = get_connection(db_path)
    try:
        if not _table_exists(conn, table):
            return pd.DataFrame()
        return pd.read_sql_query(f"SELECT * FROM {table}", conn)
    finally:
        conn.close()


def save_products(df, db_path=DB_PATH):
    save_table(df, PRODUCTS_TABLE, db_path)


def load_products(db_path=DB_PATH):
    return load_table(PRODUCTS_TABLE, db_path)


def save_offers(df, db_path=DB_PATH):
    save_table(df, OFFERS_TABLE, db_path)


def load_offers(db_path=DB_PATH):
    return load_table(OFFERS_TABLE, db_path)
