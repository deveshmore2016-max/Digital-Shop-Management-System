import sqlite3
import os
from werkzeug.security import generate_password_hash


DATABASE_NAME = "smartshop.db"


def get_db_connection():

    connection = sqlite3.connect(DATABASE_NAME)

    connection.row_factory = sqlite3.Row

    return connection


def initialize_database():

    connection = get_db_connection()
    cursor = connection.cursor()

    # =========================
    # USERS TABLE
    # =========================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    # =========================
    # PRODUCTS TABLE
    # =========================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT,
            purchase_price REAL NOT NULL,
            selling_price REAL NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0,
            minimum_stock INTEGER NOT NULL DEFAULT 5,
            expiry_date TEXT
        )
    """)

    # =========================
    # BILLS TABLE
    # =========================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT,
            total_amount REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # =========================
    # BILL ITEMS TABLE
    # =========================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bill_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            total REAL NOT NULL,

            FOREIGN KEY (bill_id) REFERENCES bills(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    """)

    # =========================
    # CUSTOMERS TABLE
    # =========================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT,
            email TEXT,
            address TEXT
        )
    """)

    # =========================
    # ADMIN USER
    # =========================

    admin_username = os.getenv("SMARTSHOP_ADMIN_USERNAME")
    admin_password = os.getenv("SMARTSHOP_ADMIN_PASSWORD")

    if admin_username and admin_password:

        hashed_password = generate_password_hash(admin_password)

        existing_user = cursor.execute(
            "SELECT id FROM users WHERE username = ?",
            (admin_username,)
        ).fetchone()

        if existing_user:

            cursor.execute("""
                UPDATE users
                SET password = ?,
                    role = ?,
                    name = ?
                WHERE username = ?
            """, (
                hashed_password,
                "admin",
                "Administrator",
                admin_username
            ))

        else:

            cursor.execute("""
                INSERT INTO users
                (name, username, password, role)
                VALUES (?, ?, ?, ?)
            """, (
                "Administrator",
                admin_username,
                hashed_password,
                "admin"
            ))

    # =========================
    # SAVE
    # =========================

    connection.commit()

    connection.close()