"""The data analyst agent as a LangGraph graph.

    write_sql -> run_sql -> explain            when the query ran
        ^           |
        +-----------+                          when it failed, up to MAX_ATTEMPTS
                    +-> give_up                after that
"""

import json
import operator
from typing import Annotated, TypedDict

from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph

from data_service.database import get_schema, run_query
from flowise_client import Reply

MODEL = "qwen3.5:9b"
MAX_ATTEMPTS = 3

WRITE_SQL = """You write SQLite queries for an online shop's analysts.

Reply with one SELECT statement and nothing else: no explanation, no markdown.
Use only the tables and columns in this schema. Read the comments, they explain what values mean.
Return only the columns the question asks for.
When a question is about a value per order or per customer, first compute one row for each in a subquery, then average, count or compare those rows.

SCHEMA
"""

FIX_SQL = """Your previous query failed. Write a corrected one that follows the advice in the error. Do not send the same query again.
PREVIOUS QUERY
{sql}
DATABASE ERROR
{error}"""

EXPLAIN = """Answer the analyst's question from the query result below, in one or two plain sentences.
Use only numbers that appear in the result. If the result has no rows, say that nothing matched.
If "truncated" is true, say that only the first 100 rows are shown."""


class State(TypedDict):
    question: str
    sql: str
    attempts: Annotated[list[dict], operator.add]  # each run_sql appends its result
    answer: str


def build_graph(model):
    def write_sql(state: State) -> dict:
        prompt = f"QUESTION: {state['question']}"
        if state["attempts"]:
            last = state["attempts"][-1]
            prompt += "\n\n" + FIX_SQL.format(sql=last["sql"], error=last["error"])
        return {"sql": model.invoke([("system", WRITE_SQL + get_schema()), ("user", prompt)]).text}

    def run_sql(state: State) -> dict:
        return {"attempts": [run_query(state["sql"])]}

    def next_step(state: State) -> str:
        if state["attempts"][-1]["ok"]:
            return "explain"
        return "write_sql" if len(state["attempts"]) < MAX_ATTEMPTS else "give_up"

    def explain(state: State) -> dict:
        prompt = f"QUESTION: {state['question']}\n\nQUERY RESULT\n{json.dumps(state['attempts'][-1])}"
        return {"answer": model.invoke([("system", EXPLAIN), ("user", prompt)]).text}

    def give_up(state: State) -> dict:
        return {"answer": f"I could not write a working query for that question after {MAX_ATTEMPTS} attempts. Try rephrasing it."}

    graph = StateGraph(State)
    for node in (write_sql, run_sql, explain, give_up):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "write_sql")
    graph.add_edge("write_sql", "run_sql")
    graph.add_conditional_edges("run_sql", next_step, ["explain", "write_sql", "give_up"])
    graph.add_edge("explain", END)
    graph.add_edge("give_up", END)
    return graph.compile()


agent = build_graph(ChatOllama(model=MODEL, temperature=0, num_ctx=4096, reasoning=False))


def ask(question: str) -> Reply:
    state = agent.invoke({"question": question, "attempts": []})
    return Reply(state["answer"], state["attempts"])
