"""Run untrusted, model-written SQL without letting it do any harm.

SQLite itself is the judge, not a regex or a separate parser: while it compiles a
query it reports every operation to `authorize`, and anything not listed there
is refused before a single row is read.
"""

import re
import sqlite3
import time
from pathlib import Path

from data_service.seed import DB_PATH

TABLES = {"customers", "categories", "products", "orders", "order_items", "reviews"}
MAX_ROWS = 100
TIMEOUT_SECONDS = 3
MAX_VALUE_BYTES = 1_000_000

ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


def authorize(action, table, _column, _database, _trigger):
    if action in ALLOWED_ACTIONS or (action == sqlite3.SQLITE_READ and table in TABLES):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def strip_fences(sql: str) -> str:
    """Models often wrap SQL in a markdown code block even when told not to."""
    match = re.search(r"```(?:\w+)?\s*\n(.*?)```", sql, re.DOTALL)
    return (match.group(1) if match else sql).strip()


def get_schema(path: Path = DB_PATH) -> str:
    db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    try:
        return "\n\n".join(row[0] for row in db.execute("SELECT sql FROM sqlite_master WHERE type = 'table'"))
    finally:
        db.close()


def explain(error: str, db: sqlite3.Connection) -> str:
    """Add what a person would look up next. The raw message alone rarely leads the model to a fix."""
    if match := re.match(r"no such column: (?:\w+\.)?(\w+)", error):
        column = match.group(1).lower()
        owners = [table for table in sorted(TABLES) if column in {d[0].lower() for d in db.execute(f"SELECT * FROM {table} LIMIT 0").description}]
        if owners:
            return f"{error}. The column {column} exists only in: {', '.join(owners)}. Join that table and use its alias."
        return f"{error}. No table has this column."
    if match := re.match(r"no such function: (\w+)", error):
        return f"{error}. SQLite has no {match.group(1)}, so calculate it another way. For parts of a date use strftime(format, column)."
    return error


def run_query(sql: str, path: Path = DB_PATH) -> dict:
    """Return rows, or an error message the model can learn from. Never raises for bad SQL."""
    sql = strip_fences(sql)
    db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_VALUE_BYTES)
    db.set_authorizer(authorize)
    deadline = time.monotonic() + TIMEOUT_SECONDS
    db.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
    try:
        cursor = db.execute(sql)
        if cursor.description is None:
            return {"ok": False, "sql": sql, "error": "No SELECT query was given."}
        rows = cursor.fetchmany(MAX_ROWS + 1)
        return {
            "ok": True,
            "sql": sql,
            "columns": [column[0] for column in cursor.description],
            "rows": rows[:MAX_ROWS],
            "truncated": len(rows) > MAX_ROWS,
        }
    except (sqlite3.Error, sqlite3.Warning) as error:
        message = str(error)
        if "not authorized" in message or "prohibited" in message:
            message = f"Refused: only one SELECT over {', '.join(sorted(TABLES))} is allowed."
        elif message == "interrupted":
            message = f"Query took longer than {TIMEOUT_SECONDS} seconds."
        else:
            message = explain(message, db)
        return {"ok": False, "sql": sql, "error": message}
    finally:
        db.close()
