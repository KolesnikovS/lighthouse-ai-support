# ingest.py (исправленная версия для sentence-transformers)
import os, json, glob
from pathlib import Path
import lancedb
from sentence_transformers import SentenceTransformer

DATA_DIR = Path("data")
DOCS_DIR = DATA_DIR / "docs"
CASES_PATH = DATA_DIR / "otkroimosprom_hackathon_rag_clear.json"
INDEX_DIR = Path("index")
TABLE_NAME = "chunks"

def read_markdown_files(doc_dir: Path):
    files = [Path(p) for p in glob.glob(str(doc_dir / "**" / "*.md"), recursive=True)]
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
            yield {"source": str(p), "title": p.stem, "text": text}
        except Exception as e:
            print(f"skip {p}: {e}")

def read_cases_jsonl(cases_path: Path):
    if not cases_path.exists():
        return
    with cases_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                j = json.loads(line)
                body = "\n".join([
                    f"# {j.get('title','')}",
                    f"Проблема: {j.get('problem','')}",
                    f"Причина: {j.get('root_cause','')}",
                    f"Шаги: {', '.join(j.get('steps',[]))}",
                    f"Решение: {j.get('resolution','')}",
                    f"Теги: {', '.join(j.get('tags',[]))}"
                ])
                yield {"source": "cases.jsonl", "title": j.get("id","case"), "text": body}
            except Exception as e:
                print(f"bad jsonl line: {e}")

def chunk_text(text, max_chars=1200, overlap=200):
    text = " ".join(text.split())
    chunks = []
    i = 0
    while i < len(text):
        chunk = text[i:i+max_chars]
        chunks.append(chunk)
        i += max(1, max_chars - overlap)
    return chunks

def main():
    INDEX_DIR.mkdir(exist_ok=True)

    print("Loading embedding model (bge-m3)...")
    emb = SentenceTransformer("BAAI/bge-m3")  # 1024-d

    # 1) Собираем все записи (без векторов)
    raw_items = list(read_markdown_files(DOCS_DIR)) + list(read_cases_jsonl(CASES_PATH) or [])
    if not raw_items:
        print("Нет данных для индексации. Положите файлы в data/docs или cases.jsonl и повторите.")
        return

    to_insert = []
    total_chunks = 0
    for item in raw_items:
        chunks = chunk_text(item["text"])
        for idx, ch in enumerate(chunks):
            to_insert.append({
                "source": item["source"],
                "title": item["title"],
                "chunk_id": idx,
                "text": ch
            })
        total_chunks += len(chunks)

    print(f"Подготовлено {total_chunks} чанков из {len(raw_items)} документов/кейсов.")

    # 2) Считаем эмбеддинги
    print(f"Computing embeddings for {len(to_insert)} chunks...")
    texts = [x["text"] for x in to_insert]
    vectors = emb.encode(texts, normalize_embeddings=True, batch_size=64, show_progress_bar=True)
    for rec, vec in zip(to_insert, vectors):
        rec["vector"] = vec.tolist()

    # 3) Создаём/пересоздаём таблицу ТОЛЬКО теперь (не из пустого списка)
    db = lancedb.connect(INDEX_DIR.as_posix())

    # Если таблица существует — удалим, чтобы гарантироанно перезаписать
    if TABLE_NAME in db.table_names():
        db.drop_table(TABLE_NAME)

    # Создаём по первой записи (даёт схему), затем добавляем остальные
    first = to_insert[0]
    rest = to_insert[1:]

    print("Writing to LanceDB...")
    table = db.create_table(TABLE_NAME, data=[first])  # <- не пусто!
    if rest:
        table.add(rest)

    table.create_index(metric="cosine", vector_column_name="vector")
    print("Done. Index stored in ./index")

if __name__ == "__main__":
    main()
