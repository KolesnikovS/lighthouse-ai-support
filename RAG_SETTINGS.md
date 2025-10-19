# Настройки RAG системы

## 📊 Конфигурация RAG v2

Все настройки в `backend/app/rag_service_v2.py` **полностью соответствуют** `example_RAG`:

### 🔧 Основные параметры

| Параметр | Значение | Источник | Описание |
|----------|----------|----------|----------|
| **Модель эмбеддингов** | `BAAI/bge-m3` | example_RAG/ingest.py:58 | 1024-мерные векторы |
| **Размер чанка** | `1200` символов | example_RAG/ingest.py:44 | Максимальный размер фрагмента |
| **Перекрытие** | `200` символов | example_RAG/ingest.py:44 | Overlap между чанками |
| **Batch size** | `64` | example_RAG/ingest.py:84 | Размер батча для эмбеддингов |
| **TOP_K** | `3` | example_RAG/app.py:11 | Количество результатов поиска |
| **Temperature** | `0.2` | example_RAG/app.py:63 | Температура для LLM |
| **Метрика** | `cosine` | example_RAG/ingest.py:104 | Метрика для поиска |
| **Normalize** | `True` | example_RAG/ingest.py:84 | Нормализация эмбеддингов |

---

## 📁 Структура данных

### Источники данных (как в example_RAG):

```
backend/app/example_RAG/data/
├── docs/                    # Markdown документы
│   ├── business/
│   ├── cloud/
│   ├── databases/
│   ├── devops/
│   ├── it_apps/
│   ├── kubernetes/
│   ├── networking/
│   ├── observability/
│   └── security/
└── cases.jsonl             # База знаний про хакатон
```

### Формат чанков (как в example_RAG):

```python
{
    "source": "docs/cloud/aws-ec2-guide.md",  # Путь к источнику
    "title": "aws-ec2-guide",                  # Название документа
    "chunk_id": 0,                             # Номер чанка
    "text": "...",                             # Текст чанка (до 1200 символов)
    "vector": [0.1, 0.2, ...]                 # Эмбеддинг (1024-dim)
}
```

---

## 🔍 Процесс индексации (как в example_RAG)

### 1. Чтение документов
```python
# Markdown файлы
read_markdown_files(DOCS_DIR)

# JSONL кейсы
read_cases_jsonl(CASES_PATH)
```

### 2. Разбивка на чанки
```python
chunk_text(text, max_chars=1200, overlap=200)
```

**Алгоритм:**
- Нормализация пробелов: `" ".join(text.split())`
- Скользящее окно с перекрытием
- Шаг: `max_chars - overlap = 1000` символов

### 3. Вычисление эмбеддингов
```python
embedder.encode(
    texts,
    normalize_embeddings=True,
    batch_size=64,
    show_progress_bar=False
)
```

### 4. Создание индекса
```python
# Создание таблицы
table = db.create_table(TABLE_NAME, data=[first])
table.add(rest)

# Создание векторного индекса
table.create_index(metric="cosine", vector_column_name="vector")
```

---

## 🔎 Процесс поиска (как в example_RAG)

### 1. Генерация эмбеддинга запроса
```python
query_vec = embedder.encode([query], normalize_embeddings=True)[0]
```

### 2. Векторный поиск
```python
results = table.search(query_vec).metric("cosine").limit(TOP_K).to_list()
```

### 3. Формирование промпта
```python
context = "\n\n".join([
    f"[{i}] {passage['text']}\n(Источник: {passage['source']})"
    for i, passage in enumerate(passages, 1)
])

prompt = f"""Ты помощник по базе знаний. Отвечай кратко и по делу на русском.
Опирайся ТОЛЬКО на контекст ниже. Если информации недостаточно — скажи, чего не хватает.
В конце перечисли использованные источники в формате [1], [2], ...

Вопрос: {query}

Контекст:
{context}
"""
```

### 4. Генерация ответа
```python
ollama.generate(
    model="qwen2.5:7b-instruct-q4_K_M",
    prompt=prompt,
    options={"temperature": 0.2}
)
```

---

## 📈 Метрики качества

### Cosine Distance
- **Диапазон**: 0.0 (идентичные) до 2.0 (противоположные)
- **Хорошее значение**: < 0.5
- **Отличное значение**: < 0.3

### Similarity Score
- **Формула**: `1.0 - cosine_distance`
- **Диапазон**: 0.0 (нет сходства) до 1.0 (идентичные)
- **Хорошее значение**: > 0.5
- **Отличное значение**: > 0.7

### Confidence
- **Формула**: Средняя similarity по TOP_K результатам
- **Порог для автоответа**: > 0.5 (как в main.py)

---

## 🎯 Отличия от example_RAG

### Адаптации для production:

1. **Название таблицы**: `chunks` (как в example_RAG)
2. **Путь к данным**: `/app/example_RAG/data` (Docker путь)
3. **Путь к индексу**: `/app/rag_index` (персистентный volume)
4. **Логирование**: Добавлено для мониторинга
5. **Обработка ошибок**: Расширенная
6. **User context**: Добавлена информация о пользователе в промпт
7. **API интеграция**: Через requests вместо ollama.generate

### Сохраненные настройки (1 в 1):

✅ Размер чанка: 1200  
✅ Перекрытие: 200  
✅ Batch size: 64  
✅ TOP_K: 3  
✅ Temperature: 0.2  
✅ Модель: BAAI/bge-m3  
✅ Метрика: cosine  
✅ Normalize: True  
✅ Промпт: Идентичный структурой  

---

## 🧪 Тестирование настроек

### Проверка индексации:
```bash
docker compose exec backend python -c "
from app.rag_service_v2 import rag_service_v2
result = rag_service_v2.index_documents(force_reindex=True)
print(result)
"
```

### Проверка поиска:
```bash
docker compose exec backend python -c "
from app.rag_service_v2 import rag_service_v2
results = rag_service_v2.search_similar('Как зарегистрироваться на хакатон?', top_k=3)
for r in results:
    print(f'{r[\"title\"]}: {r[\"similarity\"]:.3f}')
"
```

### Проверка через API:
```bash
curl -X GET "http://localhost:8000/api/rag/search?query=хакатон&top_k=3"
```

---

## 📚 Ссылки на код

- **example_RAG/ingest.py**: Оригинальная индексация
- **example_RAG/app.py**: Оригинальный поиск и генерация
- **backend/app/rag_service_v2.py**: Адаптированная версия для production

---

## ✅ Чеклист соответствия

- [x] Модель эмбеддингов: BAAI/bge-m3
- [x] Размер чанка: 1200 символов
- [x] Перекрытие: 200 символов
- [x] Batch size: 64
- [x] TOP_K: 3
- [x] Temperature: 0.2
- [x] Метрика: cosine
- [x] Normalize embeddings: True
- [x] Промпт: Идентичная структура
- [x] Формат данных: Идентичный
- [x] Алгоритм чанкинга: Идентичный

**Все настройки соответствуют example_RAG! ✅**

