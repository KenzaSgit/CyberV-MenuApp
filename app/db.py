import os
from contextlib import contextmanager
import psycopg2
from psycopg2.extras import RealDictCursor


def dsn() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set. "
            "Add it to your .env file, e.g.: "
            "DATABASE_URL=postgresql://user:password@db:5432/dbname"
        )
    return url


@contextmanager
def cursor():
    """Une transaction : commit si tout va bien, rollback si une exception survient."""
    conn = psycopg2.connect(dsn(), cursor_factory=RealDictCursor)
    try:
        with conn:
            with conn.cursor() as cur:
                yield cur
    finally:
        conn.close()
