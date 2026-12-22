"""Ask the original Flowise version of the agent a question. Used by the evaluation."""

from dataclasses import dataclass

import httpx

FLOWISE_URL = "http://127.0.0.1:3000"
# Ids set in flows/agentflows.json, kept by Flowise when the file is imported.
SELF_CORRECTING = "5b0d6c3e-6f0a-4c35-9a55-0c6a5b1f7a01"
SINGLE_ATTEMPT = "5b0d6c3e-6f0a-4c35-9a55-0c6a5b1f7a02"
RUN_SQL_NODE = "Run SQL"


@dataclass
class Reply:
    text: str
    attempts: list[dict]  # what the data service returned for each query, in order


def ask(question: str, flow_id: str) -> Reply:
    response = httpx.post(f"{FLOWISE_URL}/api/v1/prediction/{flow_id}", json={"question": question}, timeout=600)
    response.raise_for_status()
    body = response.json()
    attempts = [
        step["data"]["output"]["http"]["data"]
        for step in body["agentFlowExecutedData"]
        if step["nodeLabel"] == RUN_SQL_NODE
    ]
    return Reply(body["text"], attempts)
