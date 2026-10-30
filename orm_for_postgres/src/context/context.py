from functools import wraps

import psycopg2
from typing import Optional
from psycopg2.extensions import connection, cursor
from psycopg2.extras import RealDictCursor
import os
from pathlib import Path
from dotenv import load_dotenv
from contextlib import ContextDecorator

load_dotenv()

def initialize_database() -> None:
    script_path = Path(__file__).with_name("init.sql")
    script = script_path.read_text(encoding='utf-8-sig')
    with psycopg2.connect(
        host = os.getenv("HOST"),
        port = os.getenv("PORT", "5432"),
        dbname= os.getenv("DB_NAME"),
        user = os.getenv("USER"),
        password = os.getenv("PASSWORD")
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(script)

class Context(ContextDecorator):
    def __init__(self, database: Optional[str] = None) -> None:
        self.conn: Optional[connection] = None
        self.cursor: Optional[cursor] = None
        self.database = database
        
    def __enter__(self):
        self.conn = psycopg2.connect(
            host = os.getenv("HOST"),
            port = os.getenv("PORT", "5432"),
            dbname = self.database or os.getenv("DB_NAME", "farm_simulator"),
            user = os.getenv("USER"),
            password = os.getenv("PASSWORD")
        )
        
        self.cursor = self.conn.cursor(cursor_factory=RealDictCursor)
        
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if self.cursor is not None:
                self.cursor.close()

            if self.conn is not None:
                if exc_type is None:
                    self.conn.commit()
                else:
                    self.conn.rollback()

                self.conn.close()
        finally:
            self.cursor = None
            self.conn = None

