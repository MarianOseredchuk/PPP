"""Виводить SQL-схему та вміст таблиць БД (для звіту)."""

import sqlite3
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "data/finance.db"
with sqlite3.connect(path) as connection:
    for (sql,) in connection.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL"):
        print(sql + ";\n")
    print("categories:")
    for row in connection.execute("SELECT * FROM categories"):
        print("  ", row)
    print("financial_operations:")
    for row in connection.execute("SELECT * FROM financial_operations"):
        print("  ", row)
