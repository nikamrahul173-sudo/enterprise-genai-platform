import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


def postgres_enabled():
    return (
        os.getenv("ENTERPRISE_MODE", "0") == "1"
        and os.getenv("CLOUD_DB_BACKEND", "sqlite") == "postgres"
    )


class PostgresAdapter:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, params=None):
        sql = sql.replace("?", "%s")
        return self.connection.execute(sql, params)

    def executemany(self, sql, params):
        sql = sql.replace("?", "%s")
        with self.connection.cursor() as cursor:
            cursor.executemany(sql, params)


@contextmanager
def postgres_connection():
    url = os.getenv("DATABASE_URL", "").strip()

    if not url:
        raise RuntimeError("DATABASE_URL is not configured.")

    with psycopg.connect(
        url,
        row_factory=dict_row,
        connect_timeout=15,
    ) as db:
        yield PostgresAdapter(db)
