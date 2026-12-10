from contextlib import contextmanager
from flask import current_app, g
import mysql.connector
from mysql.connector.pooling import MySQLConnectionPool


def _pool():
    """Pool por processo. As conexões são devolvidas ao pool com close()."""
    if "mysql_pool" not in current_app.extensions:
        current_app.extensions["mysql_pool"] = MySQLConnectionPool(
            pool_name=f"pizzaria_{id(current_app._get_current_object())}",
            pool_size=5,
            pool_reset_session=True,
            host=current_app.config["MYSQL_HOST"],
            port=current_app.config["MYSQL_PORT"],
            user=current_app.config["MYSQL_USER"],
            password=current_app.config["MYSQL_PASSWORD"],
            database=current_app.config["MYSQL_DATABASE"],
            charset="utf8mb4",
            collation="utf8mb4_0900_ai_ci",
            autocommit=False,
        )
    return current_app.extensions["mysql_pool"]


def query_one(sql, params=()):
    conn = _pool().get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchone()
    finally:
        cursor.close()
        conn.close()


def query_all(sql, params=()):
    conn = _pool().get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()


@contextmanager
def transaction():
    """Transação explícita: commit no sucesso e rollback em qualquer exceção."""
    conn = _pool().get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_one(cursor, sql, params=()):
    cursor.execute(sql, params)
    return cursor.fetchone()
