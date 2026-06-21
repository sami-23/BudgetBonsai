import sqlite3
import os
from datetime import date, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'budgetbonsai.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS categories(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      budget REAL NOT NULL,
      icon TEXT DEFAULT '🌿',
      color TEXT DEFAULT '#4a7c59',
      created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS transactions(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      category_id INTEGER NOT NULL,
      amount REAL NOT NULL,
      description TEXT,
      date TEXT NOT NULL,
      FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS archived_months(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      month_label TEXT,
      archived_at TEXT,
      transaction_count INTEGER,
      total_spent REAL
    );
    """)
    conn.commit()
    conn.close()

def seed_data():
    conn = get_db()
    today = date.today()
    cats = [
        ("Groceries",      400.00, "🌿", "#4a7c59"),
        ("Dining Out",     200.00, "🍃", "#6b9b7b"),
        ("Transport",      150.00, "🌱", "#8fbc8f"),
        ("Entertainment",  120.00, "🌸", "#a8d5ba"),
        ("Utilities",      180.00, "🌲", "#5f8a6c"),
        ("Shopping",       250.00, "🍂", "#3e6b48"),
        ("Health",         100.00, "🌿", "#7aa37e"),
    ]
    for n,b,i,c in cats:
        conn.execute(
            "INSERT INTO categories(name,budget,icon,color,created_at) VALUES(?,?,?,?,?)",
            (n,b,i,c,today.replace(day=1).isoformat())
        )

    # 12 sample transactions across the past 7 days
    txs = [
        (1, 45.99, "Whole Foods run",     today - timedelta(days=6)),
        (1, 62.30, "Trader Joe's",        today - timedelta(days=3)),
        (1, 28.10, "Farmer's market",     today - timedelta(days=1)),
        (2, 32.50, "Sushi night",         today - timedelta(days=5)),
        (2, 18.75, "Coffee + bagel",      today - timedelta(days=2)),
        (3, 45.00, "Gas refill",          today - timedelta(days=4)),
        (3, 12.50, "Bus pass",            today - timedelta(days=1)),
        (4, 24.99, "Movie tickets",       today - timedelta(days=2)),
        (5, 95.00, "Electric bill",       today - timedelta(days=6)),
        (6, 89.99, "New running shoes",   today - timedelta(days=3)),
        (6, 145.00, "Winter jacket",      today - timedelta(days=0)),
        (7, 35.00, "Pharmacy",            today - timedelta(days=1)),
    ]
    for cid, amt, desc, d in txs:
        conn.execute(
            "INSERT INTO transactions(category_id,amount,description,date) VALUES(?,?,?,?)",
            (cid, amt, desc, d.isoformat())
        )
    conn.commit()
    conn.close()