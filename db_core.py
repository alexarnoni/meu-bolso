from contextlib import contextmanager
import sqlite3

DB_PATH = 'financas.db'

# TODO: Migrar para Postgres quando DATABASE_URL iniciar com "postgres",
# substituindo sqlite3 por uma implementação baseada em SQLAlchemy/psycopg.


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        # Enable essential PRAGMAs for local SQLite performance
        conn.execute('PRAGMA foreign_keys = ON')
        conn.execute('PRAGMA journal_mode = WAL')
        conn.execute('PRAGMA synchronous = NORMAL')
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
