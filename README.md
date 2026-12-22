# Self-correcting data analyst agent

Ask a question about an online shop in plain English. An AI agent built with LangGraph writes the SQL,
runs it on a database it cannot damage, fixes the query if it fails, and explains the result. Everything
runs on your own computer: no API keys and no cloud accounts.

![The chat page](docs/chat-page.jpg)

The first version was built in Flowise, starting from DataCamp's
[Flowise tutorial](https://www.datacamp.com/tutorial/flowise). Flowise has since been discontinued, so the
agent was rebuilt in LangGraph and checked against the original with the same 40 questions.

| | Tutorial | This project |
|---|---|---|
| Bad SQL | The error goes straight to the answer | The agent gets the error and a hint, and tries again (3 attempts in total) |
| Dangerous SQL | Runs as written | Refused by the database itself |
| Data | One table | Six related tables |
| Quality | Tried by hand | 40 questions with known answers |
| Runs on | Flowise Cloud, SingleStore, OpenAI | LangGraph, SQLite, Ollama, all local |

## How it works

```mermaid
flowchart LR
    U[Chat page<br>Streamlit] -->|question| W
    subgraph LangGraph
        W[write_sql<br>LLM] --> R[run_sql]
        R -->|failed: error and hint| W
        R -->|ran| E[explain<br>LLM]
        R -->|failed 3 times| G[give_up]
    end
    R <--> DB[(SQLite<br>read-only)]
    E -->|answer and queries| U
    G --> U
```

The whole agent is in [`agent.py`](agent.py). A LangGraph agent is a set of functions (nodes) that read and
update a shared **state**, plus rules (edges) for which one runs next. Here the state holds the question,
the current SQL, every attempt so far, and the answer.

1. **`write_sql`** gives the model the table definitions and the question. The definitions include comments
   such as `revenue = quantity * unit_price`, so the model learns what columns mean. On a retry it also
   sees the failed query and its error.
2. **`run_sql`** runs the query and adds the outcome to the list of attempts. Bad SQL is a normal result
   (`ok: false`), not a crash, so the agent can react to it.
3. **`next_step`** decides: explain the result, go back to `write_sql`, or give up after 3 attempts. This is
   plain code, not a model decision, so the loop always ends.
4. **`explain`** has the model turn the rows into a sentence, using only numbers in the result.

### Why the SQL is safe to run

The model's SQL is treated as untrusted input. The checks are in [`data_service/database.py`](data_service/database.py):

- The database is opened **read-only**.
- SQLite's **authorizer** reports every operation while it compiles a query. Only reading the six shop
  tables is allowed. There is no list of banned words to get around.
- Results stop at **100 rows**, queries stop after **3 seconds**, and single values are limited to 1 MB.

### Why the errors have hints

With the database's raw message, the model kept repeating the same mistake. The errors now include what a
person would look up next, for example: `no such column: i.order_date. The column order_date exists only
in: orders. Join that table and use its alias.`

## Results

An answer counts as correct when the agent's rows match those of a hand-written query. The baseline is
the same model and prompt without the retry loop, which is how the tutorial's flow works.

| qwen3.5 9B, one run each | Correct: development (25) | Correct: held-out (15) | Query ran (40) |
|---|---|---|---|
| Single attempt (Flowise) | 19 | 11 | 38 |
| Self-correcting (Flowise) | 19 | 11 | 40 |
| **Self-correcting (LangGraph)** | **19** | **11** | **40** |

What this shows:

- **The rebuild behaves like the original.** Both self-correcting versions have the same scores.
- **The loop removes failed queries, but it did not raise the number of correct answers.** It can only react
  to an error message.
- **The remaining misses are logic mistakes in SQL that runs**, such as averaging order lines instead of
  whole orders. Catching those needs a check of what the query means.
- **The model and prompt mattered more.** An earlier version with llama3.1 8B got 25 (single) and 26
  (self-correcting) of 40.

Limits: the prompt and hints were adjusted after seeing mistakes on the development questions. The
prompt was changed once more after the first held-out run, so that set is not perfectly unseen.
40 questions is a small set, and answers can vary between runs. The shop data is generated, not real.
Every query is in [`evaluation/results.json`](evaluation/results.json).

## Run it

You need [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com). The model needs about 6 GB of
GPU memory.

First time only:

```powershell
uv sync
uv run python -m data_service.seed
ollama pull qwen3.5:9b
```

Then, with Ollama running, start the chat page at http://localhost:8501:

```powershell
uv run streamlit run app.py
```

Tests, and the evaluation of the LangGraph agent:

```powershell
uv run python -m pytest
uv run python -m evaluation.run
```

## Files

| Path | What it is |
|---|---|
| `agent.py` | The LangGraph agent |
| `app.py` | Chat page |
| `data_service/` | Database generator and safe query runner, plus a web API for the Flowise version |
| `evaluation/` | Questions, reference queries, scoring, and results |
| `flows/`, `flowise-server/`, `flowise_client.py`, `start-flowise.ps1` | The original Flowise version |

## The original Flowise version

![The agent in Flowise](docs/agent-flow.jpg)

It has the same steps and prompts, and reaches the database through the FastAPI service. It is only needed
to repeat the comparison. This part needs Windows with PowerShell 7 and Node.js 24.

```powershell
npm.cmd install --prefix flowise-server
```

Start each of these in its own terminal:

```powershell
uv run uvicorn data_service.main:app --port 8000
```

```powershell
./start-flowise.ps1
```

Open http://127.0.0.1:3000, create an admin account (it stays on your computer), click the gear at the
top right, choose **Import**, and pick `flows/agentflows.json`. Then run:

```powershell
uv run python -m evaluation.run "single attempt" self-correcting
```

Flowise 3.1.4 shows a sunset notice, and [reports](https://aitoolgraveyard.com/tools/flowise/) say support
ended on August 31, 2026, so do not expect security fixes and do not put it on the internet.
`start-flowise.ps1` keeps it on this computer and lets it call only loopback, not other private addresses.

## Good to know

- **The wording can mislead.** Asked to "delete all cancelled orders, then count the rest", the agent only
  ran a count, but its answer read as if it had deleted them. Nothing is ever changed; check the query shown.
- Each question is answered on its own, so follow-ups like "and for Germany?" do not work.
