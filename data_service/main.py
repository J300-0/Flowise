"""HTTP API that the Flowise agent calls.

Run: uv run uvicorn data_service.main:app --port 8000
"""

from fastapi import Body, FastAPI

from data_service.database import get_schema, run_query

app = FastAPI(title="Shop data service")


@app.get("/schema")
def schema() -> dict:
    return {"schema": get_schema()}


# Plain text, so that quotes and line breaks in the SQL need no JSON escaping in Flowise.
# Bad SQL is an expected outcome that the agent handles, so it is a 200 with ok=false.
@app.post("/query")
def query(sql: str = Body("", media_type="text/plain")) -> dict:
    return run_query(sql)
