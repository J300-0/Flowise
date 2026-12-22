"""The graph's decisions, checked with scripted model replies instead of a real model."""

import pytest
from langchain_core.messages import AIMessage

import agent
from data_service import database
from data_service.seed import seed

GOOD = "SELECT COUNT(*) FROM orders"
BAD = "SELECT nope FROM orders"


class ScriptedModel:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts = []

    def invoke(self, messages):
        self.prompts.append(messages[-1][1])
        return AIMessage(self.replies.pop(0))


@pytest.fixture(autouse=True)
def database_copy(tmp_path, monkeypatch):
    path = tmp_path / "shop.db"
    seed(path)
    monkeypatch.setattr(agent, "run_query", lambda sql: database.run_query(sql, path))
    monkeypatch.setattr(agent, "get_schema", lambda: database.get_schema(path))


def run(model):
    return agent.build_graph(model).invoke({"question": "How many orders?", "attempts": []})


def test_working_query_is_explained():
    state = run(ScriptedModel(GOOD, "There are 1200 orders."))
    assert state["answer"] == "There are 1200 orders."
    assert len(state["attempts"]) == 1


def test_failed_query_is_retried_with_its_error():
    model = ScriptedModel(BAD, GOOD, "There are 1200 orders.")
    state = run(model)
    assert [a["ok"] for a in state["attempts"]] == [False, True]
    assert BAD in model.prompts[1] and "no such column: nope" in model.prompts[1]


def test_gives_up_after_three_failures():
    state = run(ScriptedModel(BAD, BAD, BAD))
    assert len(state["attempts"]) == 3
    assert "could not write a working query" in state["answer"]
