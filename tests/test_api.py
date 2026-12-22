import pytest
from fastapi.testclient import TestClient

from data_service import database, main
from data_service.seed import seed


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "shop.db"
    seed(path)
    monkeypatch.setattr(main, "run_query", lambda sql: database.run_query(sql, path))
    return TestClient(main.app)


def post(client, sql):
    return client.post("/query", content=sql, headers={"Content-Type": "text/plain"})


def test_multiline_sql_with_quotes(client):
    response = post(client, "SELECT COUNT(*)\nFROM orders\nWHERE status = 'completed' AND \"order_id\" > 0")
    assert response.status_code == 200 and response.json()["ok"]


@pytest.mark.parametrize("sql", ["", "DROP TABLE orders", "not sql"])
def test_bad_sql_is_reported_not_raised(client, sql):
    response = post(client, sql)
    assert response.status_code == 200 and response.json()["ok"] is False
