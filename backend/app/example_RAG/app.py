# app.py
import streamlit as st
import lancedb
import numpy as np
from sentence_transformers import SentenceTransformer
import ollama

DB_PATH = "index"
TABLE_NAME = "chunks"
MODEL_NAME = "qwen2.5:7b-instruct-q4_K_M"
TOP_K = 3

@st.cache_resource
def get_db():
    db = lancedb.connect(DB_PATH)
    return db.open_table(TABLE_NAME)

@st.cache_resource
def get_embedder():
    return SentenceTransformer("BAAI/bge-m3")

def search(table, query_vec, k=TOP_K):
    rows = table.search(query_vec).metric("cosine").limit(k).to_list()
    return rows

def build_prompt(question, passages):
    ctx = []
    for i, p in enumerate(passages, 1):
        ctx.append(f"[{i}] {p['text']}\n(Источник: {p['source']})")
    context_block = "\n\n".join(ctx)
    return f"""Ты помощник по базе знаний. Отвечай кратко и по делу на русском.
Опирайся ТОЛЬКО на контекст ниже. Если информации недостаточно — скажи, чего не хватает.
В конце перечисли использованные источники в формате [1], [2], ...

Вопрос: {question}

Контекст:
{context_block}
"""

st.set_page_config(page_title="RAG Demo", page_icon="📚")
st.title("📚 Локальный помощник (RAG)")

table = None
try:
    table = get_db()
except Exception:
    st.error("Индекс не найден. Сначала запусти:  `python ingest.py`")
    st.stop()

embedder = get_embedder()
q = st.text_input("Задай вопрос по своим документам:")
if st.button("Спросить") or (q and "auto_submit" not in st.session_state):
    if not q:
        st.warning("Введите вопрос.")
    else:
        with st.spinner("Ищу по базе..."):
            q_vec = embedder.encode([q], normalize_embeddings=True)[0].tolist()
            hits = search(table, q_vec, k=TOP_K)

        prompt = build_prompt(q, hits)
        with st.spinner("Думаю..."):
            out = ollama.generate(model=MODEL_NAME, prompt=prompt, options={"temperature":0.2})
            answer = out.get("response","(пусто)")

        st.markdown("### Ответ")
        st.write(answer)

        with st.expander("Показать найденные фрагменты"):
            for i, h in enumerate(hits, 1):
                st.markdown(f"**[{i}] {h['title']}** — `{h['source']}`")
                st.write(h["text"])
