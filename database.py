import sqlite3
from pathlib import Path


DB = Path(__file__).with_name("expenses.db")


def get_connection():

    con = sqlite3.connect(DB)

    con.row_factory = sqlite3.Row

    return con


def create_database():

    con = get_connection()


    con.execute("""
        CREATE TABLE IF NOT EXISTS users(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            name TEXT NOT NULL,

            email TEXT NOT NULL UNIQUE,

            password TEXT NOT NULL,

            monthly_limit REAL NOT NULL DEFAULT 10000,

            warning_percent INTEGER NOT NULL DEFAULT 80,

            created_at TIMESTAMP
                DEFAULT CURRENT_TIMESTAMP
        )
    """)


    # Check existing columns

    columns = {

        row["name"]

        for row in con.execute(
            "PRAGMA table_info(users)"
        ).fetchall()

    }


    # Add monthly limit to old database

    if "monthly_limit" not in columns:

        con.execute("""
            ALTER TABLE users
            ADD COLUMN monthly_limit
            REAL NOT NULL DEFAULT 10000
        """)


    # Add warning percentage to old database

    if "warning_percent" not in columns:

        con.execute("""
            ALTER TABLE users
            ADD COLUMN warning_percent
            INTEGER NOT NULL DEFAULT 80
        """)


    con.execute("""
        CREATE TABLE IF NOT EXISTS expenses(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER NOT NULL,

            title TEXT NOT NULL,

            amount REAL NOT NULL,

            category TEXT NOT NULL,

            expense_date TEXT NOT NULL,

            note TEXT,

            created_at TIMESTAMP
                DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(user_id)
                REFERENCES users(id)
        )
    """)


    con.commit()

    con.close()