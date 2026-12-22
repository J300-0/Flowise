"""Measure how often each flow gets the right data.

A question counts as correct when the rows from the agent's last query match the rows from a
hand-written reference query. The wording of the answer is not graded.

Run: uv run python -m evaluation.run                  (the LangGraph agent, needs only Ollama)
     uv run python -m evaluation.run "single attempt" self-correcting     (the Flowise flows)
Results of the versions you do not run are kept.
"""

import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import permutations
from pathlib import Path

import httpx

import agent
import flowise_client
from data_service.database import run_query

HERE = Path(__file__).parent
FLOWS = {
    "single attempt": lambda question: flowise_client.ask(question, flowise_client.SINGLE_ATTEMPT),
    "self-correcting": lambda question: flowise_client.ask(question, flowise_client.SELF_CORRECTING),
    "langgraph": agent.ask,
}
SETS = {"development": "questions.json", "held-out": "questions_heldout.json"}


def same_value(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=1e-3, abs_tol=0.006)  # allows rounding to 2 decimals
    return a == b


def same_rows(expected: list, actual: list) -> bool:
    """Compare ignoring row order, column order, and extra columns the agent added."""
    if len(expected) != len(actual):
        return False
    if not expected:
        return True
    width = len(expected[0])
    for columns in permutations(range(len(actual[0])), width):
        remaining = [[row[c] for c in columns] for row in actual]
        for row in expected:
            match = next((r for r in remaining if all(map(same_value, row, r))), None)
            if match is None:
                break
            remaining.remove(match)
        else:
            return True
    return False


def grade(job: tuple) -> dict:
    question_set, item, flow = job
    try:
        attempts = FLOWS[flow](item["question"]).attempts
    except httpx.HTTPError as error:
        attempts = [{"ok": False, "sql": "", "error": f"Flowise: {error}"}]
    last = attempts[-1]
    result = {
        "set": question_set,
        "flow": flow,
        "question": item["question"],
        "correct": last["ok"] and same_rows(run_query(item["sql"])["rows"], last["rows"]),
        "ran": last["ok"],
        "queries": [{"sql": a["sql"], "error": a.get("error")} for a in attempts],
    }
    print(f"{'ok  ' if result['correct'] else 'MISS'} {flow:16} attempts={len(attempts)}  {item['question']}", flush=True)
    return result


def main(flows: list[str]) -> None:
    jobs = [
        (question_set, item, flow)
        for question_set, file in SETS.items()
        for item in json.loads((HERE / file).read_text(encoding="utf-8"))
        for flow in flows
    ]
    results_file = HERE / "results.json"
    kept = json.loads(results_file.read_text(encoding="utf-8")) if results_file.exists() else []
    results = [r for r in kept if r["flow"] not in flows]
    with ThreadPoolExecutor(3) as pool:
        results += pool.map(grade, jobs)
    results_file.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"\n{'questions':12} {'flow':16} {'correct':>9} {'query ran':>10}")
    for question_set in SETS:
        for flow in FLOWS:
            rows = [r for r in results if r["set"] == question_set and r["flow"] == flow]
            if not rows:
                continue
            print(f"{question_set:12} {flow:16} {sum(r['correct'] for r in rows):>6}/{len(rows)} {sum(r['ran'] for r in rows):>7}/{len(rows)}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["langgraph"])
