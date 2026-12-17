"""SINGLETON: AppConfig and Database exist exactly once and are shared by the whole app."""
import os
import sqlite3
from contextlib import contextmanager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class AppConfig:
    """Singleton with all settings of the laundry."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:                       # first call: create the object
            cls._instance = super().__new__(cls)
            self = cls._instance
            self.secret_key = os.environ.get("LAUNDRY_SECRET", "dev-secret-change-me")
            self.db_path = os.environ.get("LAUNDRY_DB", os.path.join(BASE_DIR, "laundry.db"))
            self.outbox_path = os.path.join(BASE_DIR, "outbox.log")   # simulated e-mail / SMS
            self.currency = "KZT"
            # base price of one garment (tenge)
            self.garments = {
                "shirt": 300,
                "trousers": 400,
                "dress": 700,
                "jacket": 800,
                "coat": 1200,
                "bedding": 1500,
                "suit": 1800,
                "shoes": 900,
                "leather": 3500,
                "silk": 1100,
            }
            # promo codes -> discount percent
            self.promo_codes = {"WELCOME10": 10, "STUDENT15": 15}
            # loyalty: minimal points -> discount percent
            self.loyalty_tiers = [(300, 10), (100, 5)]
            self.bulk_min_items = 10
            self.bulk_percent = 10
        return cls._instance                            # later calls: return the same object


class Database:
    """Singleton gateway to SQLite. One object, one place that knows the schema."""

    _instance = None

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'customer',
        points INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id),
        status TEXT NOT NULL,
        subtotal INTEGER NOT NULL,
        discount_name TEXT NOT NULL,
        discount_amount INTEGER NOT NULL,
        total INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL REFERENCES orders(id),
        garment TEXT NOT NULL,
        qty INTEGER NOT NULL,
        service TEXT NOT NULL,
        extras TEXT NOT NULL,
        description TEXT NOT NULL,
        unit_price INTEGER NOT NULL,
        line_total INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id),
        order_id INTEGER,
        channel TEXT NOT NULL,
        message TEXT NOT NULL,
        is_read INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    );
    """

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def connect(self):
        # the path is read every time, so tests can switch to a temporary database
        conn = sqlite3.connect(AppConfig().db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def session(self):
        """Open a connection, commit on success, roll back on error, always close."""
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self):
        with self.session() as conn:
            conn.executescript(self.SCHEMA)
