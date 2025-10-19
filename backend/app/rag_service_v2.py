"""
Улучшенный RAG сервис с использованием LanceDB и sentence-transformers

Настройки полностью соответствуют example_RAG/ingest.py и example_RAG/app.py:
- Модель эмбеддингов: BAAI/bge-m3 (1024-dim)
- Размер чанка: 1200 символов
- Перекрытие чанков: 200 символов
- Batch size для эмбеддингов: 64
- TOP_K результатов: 3
- Temperature для LLM: 0.2
- Метрика поиска: cosine
- Normalize embeddings: True
"""
import os
import json
import glob
from pathlib import Path
from typing import List, Dict, Any, Optional
import lancedb
from sentence_transformers import SentenceTransformer
import logging
from sqlalchemy.orm import Session
import models

logger = logging.getLogger(__name__)

# Конфигурация (настройки из example_RAG)
INDEX_DIR = Path("/app/rag_index")
DATA_DIR = Path("/app/example_RAG/data")
DOCS_DIR = DATA_DIR / "docs"
CASES_PATH = DATA_DIR / "cases.jsonl"
TABLE_NAME = "chunks"  # Как в example_RAG
EMBEDDING_MODEL = "BAAI/bge-m3"  # 1024-dim embeddings (из example_RAG)
TOP_K = 3  # Из example_RAG
CHUNK_SIZE = 1200  # Из example_RAG
CHUNK_OVERLAP = 200  # Из example_RAG
BATCH_SIZE = 64  # Из example_RAG
TEMPERATURE = 0.2  # Из example_RAG

class RAGServiceV2:
    """Улучшенный RAG сервис с векторным поиском"""
    
    def __init__(self):
        self.embedder = None
        self.db = None
        self.table = None
        self._initialized = False
    
    def _ensure_initialized(self):
        """Ленивая инициализация"""
        if self._initialized:
            return
        
        try:
            logger.info("Инициализация RAG сервиса...")
            
            # Создаем директорию для индекса
            INDEX_DIR.mkdir(parents=True, exist_ok=True)
            
            # Загружаем модель эмбеддингов
            logger.info(f"Загрузка модели эмбеддингов {EMBEDDING_MODEL}...")
            self.embedder = SentenceTransformer(EMBEDDING_MODEL)
            
            # Подключаемся к LanceDB
            self.db = lancedb.connect(str(INDEX_DIR))
            
            # Проверяем, существует ли таблица
            if TABLE_NAME in self.db.table_names():
                logger.info(f"Открытие существующей таблицы {TABLE_NAME}")
                self.table = self.db.open_table(TABLE_NAME)
            else:
                logger.info("Таблица не найдена, будет создана при первой индексации")
            
            self._initialized = True
            logger.info("✅ RAG сервис инициализирован")
            
        except Exception as e:
            logger.error(f"Ошибка инициализации RAG сервиса: {e}")
            raise
    
    def read_markdown_files(self, doc_dir: Path) -> List[Dict[str, str]]:
        """Чтение всех markdown файлов из директории"""
        results = []
        if not doc_dir.exists():
            logger.warning(f"Директория {doc_dir} не существует")
            return results
        
        files = list(Path(doc_dir).glob("**/*.md"))
        logger.info(f"Найдено {len(files)} markdown файлов")
        
        for p in files:
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
                results.append({
                    "source": str(p.relative_to(DATA_DIR)),
                    "title": p.stem,
                    "text": text
                })
            except Exception as e:
                logger.warning(f"Пропуск файла {p}: {e}")
        
        return results
    
    def read_cases_jsonl(self, cases_path: Path) -> List[Dict[str, str]]:
        """Чтение кейсов из JSONL файла"""
        results = []
        if not cases_path.exists():
            logger.warning(f"Файл {cases_path} не существует")
            return results
        
        with cases_path.open("r", encoding="utf-8", errors="ignore") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    j = json.loads(line)
                    body = "\n".join([
                        f"# {j.get('title', '')}",
                        f"Проблема: {j.get('problem', '')}",
                        f"Причина: {j.get('root_cause', '')}",
                        f"Шаги: {', '.join(j.get('steps', []))}",
                        f"Решение: {j.get('resolution', '')}",
                        f"Теги: {', '.join(j.get('tags', []))}"
                    ])
                    results.append({
                        "source": "cases.jsonl",
                        "title": j.get("id", f"case_{line_num}"),
                        "text": body
                    })
                except Exception as e:
                    logger.warning(f"Ошибка парсинга строки {line_num}: {e}")
        
        logger.info(f"Загружено {len(results)} кейсов")
        return results
    
    def chunk_text(self, text: str, max_chars: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
        """Разбивка текста на чанки с перекрытием
        
        Настройки из example_RAG:
        - max_chars: 1200 символов на чанк
        - overlap: 200 символов перекрытия
        """
        text = " ".join(text.split())
        chunks = []
        i = 0
        while i < len(text):
            chunk = text[i:i + max_chars]
            chunks.append(chunk)
            i += max(1, max_chars - overlap)
        return chunks
    
    def index_documents(self, force_reindex: bool = False) -> Dict[str, Any]:
        """Индексация всех документов и кейсов"""
        self._ensure_initialized()
        
        try:
            # Проверяем, нужна ли переиндексация
            if not force_reindex and self.table is not None:
                count = len(self.table.to_pandas())
                logger.info(f"Индекс уже существует ({count} чанков)")
                return {
                    "status": "exists",
                    "total_chunks": count,
                    "message": "Индекс уже создан. Используйте force_reindex=True для пересоздания."
                }
            
            logger.info("Начало индексации документов...")
            
            # Собираем все документы
            markdown_docs = self.read_markdown_files(DOCS_DIR)
            cases = self.read_cases_jsonl(CASES_PATH)
            raw_items = markdown_docs + cases
            
            if not raw_items:
                raise ValueError("Нет данных для индексации")
            
            logger.info(f"Всего документов для индексации: {len(raw_items)}")
            
            # Создаем чанки
            to_insert = []
            for item in raw_items:
                chunks = self.chunk_text(item["text"])
                for idx, chunk in enumerate(chunks):
                    to_insert.append({
                        "source": item["source"],
                        "title": item["title"],
                        "chunk_id": idx,
                        "text": chunk
                    })
            
            logger.info(f"Создано {len(to_insert)} чанков")
            
            # Вычисляем эмбеддинги
            logger.info("Вычисление эмбеддингов...")
            texts = [x["text"] for x in to_insert]
            # Настройки из example_RAG: batch_size=64, normalize_embeddings=True
            vectors = self.embedder.encode(
                texts, 
                normalize_embeddings=True,
                batch_size=BATCH_SIZE,
                show_progress_bar=False
            )
            
            for rec, vec in zip(to_insert, vectors):
                rec["vector"] = vec.tolist()
            
            # Пересоздаем таблицу
            if TABLE_NAME in self.db.table_names():
                logger.info(f"Удаление старой таблицы {TABLE_NAME}")
                self.db.drop_table(TABLE_NAME)
            
            # Создаем новую таблицу
            logger.info("Создание новой таблицы...")
            first = to_insert[0]
            rest = to_insert[1:]
            
            self.table = self.db.create_table(TABLE_NAME, data=[first])
            if rest:
                self.table.add(rest)
            
            # Создаем индекс для быстрого поиска
            self.table.create_index(metric="cosine", vector_column_name="vector")
            
            logger.info("✅ Индексация завершена успешно")
            
            return {
                "status": "success",
                "total_documents": len(raw_items),
                "total_chunks": len(to_insert),
                "markdown_docs": len(markdown_docs),
                "cases": len(cases)
            }
            
        except Exception as e:
            logger.error(f"Ошибка индексации: {e}")
            raise
    
    def search_similar(self, query: str, top_k: int = TOP_K) -> List[Dict[str, Any]]:
        """Поиск похожих чанков по запросу"""
        self._ensure_initialized()
        
        if self.table is None:
            logger.warning("Таблица не инициализирована, запуск индексации...")
            self.index_documents()
        
        try:
            # Вычисляем эмбеддинг запроса
            query_vec = self.embedder.encode(
                [query], 
                normalize_embeddings=True
            )[0].tolist()
            
            # Поиск в векторной БД
            results = (
                self.table.search(query_vec)
                .metric("cosine")
                .limit(top_k)
                .to_list()
            )
            
            # Форматируем результаты
            formatted_results = []
            for r in results:
                formatted_results.append({
                    "title": r.get("title", ""),
                    "source": r.get("source", ""),
                    "text": r.get("text", ""),
                    "chunk_id": r.get("chunk_id", 0),
                    "distance": r.get("_distance", 1.0),  # cosine distance (lower is better)
                    "similarity": 1.0 - r.get("_distance", 1.0)  # convert to similarity
                })
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Ошибка поиска: {e}")
            return []
    
    def get_answer_with_rag(self, query: str, user_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Получить ответ с использованием RAG"""
        self._ensure_initialized()
        
        # Поиск релевантных документов
        passages = self.search_similar(query, top_k=TOP_K)
        
        if not passages:
            return {
                "answer": "К сожалению, я не нашел релевантной информации в базе знаний. Пожалуйста, обратитесь к оператору.",
                "sources": [],
                "confidence": 0.0
            }
        
        # Формируем промпт
        ctx = []
        for i, p in enumerate(passages, 1):
            ctx.append(f"[{i}] {p['text']}\n(Источник: {p['source']})")
        context_block = "\n\n".join(ctx)
        
        # Добавляем информацию о пользователе если есть
        user_info = ""
        if user_context:
            user_info = f"\nПользователь: {user_context.get('name', 'Неизвестно')}, Отдел: {user_context.get('department', 'Неизвестно')}\n"
        
        # Промпт из example_RAG (адаптирован для Лайтхаус)
        prompt = f"""Ты помощник по базе знаний. Отвечай кратко и по делу на русском.
Опирайся ТОЛЬКО на контекст ниже. Если информации недостаточно — скажи, чего не хватает.
В конце перечисли использованные источники в формате [1], [2], ...
{user_info}
Вопрос: {query}

Контекст:
{context_block}
"""
        
        # Генерируем ответ через Ollama
        try:
            import requests
            # Используем HTTP API Ollama (совместим с контейнером)
            # Настройки из example_RAG: temperature=0.2
            response = requests.post(
                "http://ollama:11434/api/generate",
                json={
                    "model": "qwen2.5:7b-instruct-q4_K_M",
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": TEMPERATURE  # Из example_RAG
                    }
                },
                timeout=300
            )
            response.raise_for_status()
            answer = response.json().get("response", "(пусто)")
            
            # Вычисляем среднюю схожесть как confidence
            avg_similarity = sum(p["similarity"] for p in passages) / len(passages)
            
            return {
                "answer": answer,
                "sources": [
                    {
                        "title": p["title"],
                        "source": p["source"],
                        "similarity": round(p["similarity"], 3),
                        "text_preview": p["text"][:200] + "..."
                    }
                    for p in passages
                ],
                "confidence": round(avg_similarity, 3)
            }
            
        except Exception as e:
            logger.error(f"Ошибка генерации ответа: {e}")
            return {
                "answer": f"Ошибка при генерации ответа: {str(e)}",
                "sources": [{"title": p["title"], "source": p["source"]} for p in passages],
                "confidence": 0.0
            }
    
    def get_index_stats(self) -> Dict[str, Any]:
        """Получить статистику индекса"""
        self._ensure_initialized()
        
        if self.table is None:
            return {
                "indexed": False,
                "total_chunks": 0,
                "message": "Индекс не создан"
            }
        
        try:
            df = self.table.to_pandas()
            unique_sources = df["source"].nunique() if "source" in df.columns else 0
            
            return {
                "indexed": True,
                "total_chunks": len(df),
                "unique_sources": unique_sources,
                "model": EMBEDDING_MODEL
            }
        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {
                "indexed": False,
                "error": str(e)
            }

# Глобальный экземпляр сервиса
rag_service_v2 = RAGServiceV2()

