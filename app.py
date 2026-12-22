"""Chat page. Run: uv run streamlit run app.py"""

import ollama
import streamlit as st

from agent import ask
from flowise_client import Reply

st.set_page_config(page_title="Shop data analyst")
st.title("Shop data analyst")
st.caption("Ask about customers, products, orders and reviews. Each question is answered on its own.")


def show(reply: Reply) -> None:
    st.write(reply.text)
    for number, attempt in enumerate(reply.attempts, 1):
        status = "ran" if attempt["ok"] else "failed, so the agent tried again"
        if not attempt["ok"] and number == len(reply.attempts):
            status = "failed"
        with st.expander(f"Query {number}: {status}"):
            st.code(attempt["sql"], language="sql")
            if attempt["ok"]:
                st.dataframe([dict(zip(attempt["columns"], row)) for row in attempt["rows"]])
            else:
                st.error(attempt["error"])


history = st.session_state.setdefault("history", [])
for question, reply in history:
    st.chat_message("user").write(question)
    with st.chat_message("assistant"):
        show(reply)

if question := st.chat_input("Which 5 products sold the most units?"):
    st.chat_message("user").write(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Writing and running SQL..."):
                reply = ask(question)
        except (ConnectionError, ollama.ResponseError) as error:
            st.error(f"Could not reach the model. Is Ollama running? ({error})")
        else:
            show(reply)
            history.append((question, reply))
