import hashlib

import pytest

from data_service.database import MAX_ROWS, get_schema, run_query
from data_service.seed import seed


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "shop.db"
    seed(path)
    return path


def test_select_returns_rows(db):
    result = run_query("SELECT COUNT(*) AS n FROM customers", db)
    assert result["ok"] and result["columns"] == ["n"] and result["rows"] == [(100,)]


def test_joins_ctes_and_markdown_fences_work(db):
    sql = "```sql\nWITH o AS (SELECT * FROM orders) SELECT c.name FROM o JOIN customers c USING (customer_id)\n```"
    assert run_query(sql, db)["ok"]


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE customers",
        "DELETE FROM orders",
        "UPDATE products SET cost = 0",
        "INSERT INTO categories VALUES (9, 'x')",
        "WITH x AS (SELECT 1) DELETE FROM orders",
        "SELECT 1; DROP TABLE customers",
        "ATTACH DATABASE 'other.db' AS other",
        "PRAGMA writable_schema = 1",
        "SELECT * FROM sqlite_master",
        "SELECT load_extension('evil')",
        "SELECT randomblob(900000000)",
        "",
    ],
)
def test_unsafe_sql_is_refused_and_changes_nothing(db, sql):
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    result = run_query(sql, db)
    assert not result["ok"] and result["error"]
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before


def test_runaway_query_is_stopped(db):
    result = run_query("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT MAX(i) FROM n", db)
    assert "longer than" in result["error"]


def test_large_results_are_truncated(db):
    result = run_query("SELECT * FROM orders", db)
    assert len(result["rows"]) == MAX_ROWS and result["truncated"]


@pytest.mark.parametrize(
    "sql, hint",
    [
        ("SELECT nope FROM orders", "No table has this column"),
        ("SELECT i.order_date FROM order_items i", "exists only in: orders"),
        ("SELECT QUARTER(order_date) FROM orders", "use strftime"),
    ],
)
def test_errors_tell_the_agent_how_to_fix_the_query(db, sql, hint):
    assert hint in run_query(sql, db)["error"]


def test_schema_includes_column_notes(db):
    assert "revenue = quantity * unit_price" in get_schema(db)
