# rag_service.py
import json
import logging
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from datetime import datetime
import models
import re

logger = logging.getLogger(__name__)

class RAGService:
    def __init__(self, db: Session):
        self.db = db
        self.chunk_size = 500  # Размер чанка для разбиения документов
        self.chunk_overlap = 50  # Перекрытие между чанками
    
    def add_document(self, title: str, content: str, source: str = None, 
                    document_type: str = "markdown", access_level: str = "standard",
                    departments: List[str] = None, tags: List[str] = None) -> models.KnowledgeDocument:
        """Добавить новый документ в базу знаний"""
        try:
            # Создаем документ
            document = models.KnowledgeDocument(
                title=title,
                content=content,
                source=source,
                document_type=document_type,
                access_level=access_level,
                departments=json.dumps(departments) if departments else None,
                tags=json.dumps(tags) if tags else None
            )
            
            self.db.add(document)
            self.db.commit()
            self.db.refresh(document)
            
            # Разбиваем документ на чанки
            chunks = self._split_document(content)
            
            # Создаем чанки
            for i, chunk_text in enumerate(chunks):
                chunk = models.DocumentChunk(
                    document_id=document.id,
                    chunk_text=chunk_text,
                    chunk_index=i,
                    embedding_vector=None,  # Будет заполнено позже
                    extra_data=json.dumps({
                        "title": title,
                        "source": source,
                        "access_level": access_level,
                        "departments": departments or [],
                        "tags": tags or []
                    })
                )
                self.db.add(chunk)
            
            self.db.commit()
            
            # Генерируем эмбеддинги для чанков
            self._generate_embeddings_for_document(document.id)
            
            return document
        except Exception as e:
            logger.error(f"Ошибка добавления документа: {e}")
            self.db.rollback()
            raise
    
    def _split_document(self, content: str) -> List[str]:
        """Разбивает документ на чанки"""
        # Простое разбиение по предложениям
        sentences = re.split(r'[.!?]+', content)
        chunks = []
        current_chunk = ""
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
                
            if len(current_chunk) + len(sentence) > self.chunk_size:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence
            else:
                current_chunk += " " + sentence if current_chunk else sentence
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def _generate_embeddings_for_document(self, document_id: int):
        """Генерирует эмбеддинги для всех чанков документа"""
        try:
            chunks = self.db.query(models.DocumentChunk).filter(
                models.DocumentChunk.document_id == document_id
            ).all()
            
            for chunk in chunks:
                # Простая имитация эмбеддинга (в реальной системе используйте OpenAI или другую модель)
                embedding = self._simple_embedding(chunk.chunk_text)
                chunk.embedding_vector = json.dumps(embedding)
            
            self.db.commit()
        except Exception as e:
            logger.error(f"Ошибка генерации эмбеддингов: {e}")
    
    def _simple_embedding(self, text: str) -> List[float]:
        """Простая имитация эмбеддинга (заглушка)"""
        # В реальной системе здесь должен быть вызов модели эмбеддингов
        # Пока используем простую хеш-функцию для создания вектора
        import hashlib
        
        # Создаем вектор фиксированной длины
        vector = [0.0] * 384  # Размер вектора как у sentence-transformers
        
        # Используем хеш текста для заполнения вектора
        text_hash = hashlib.md5(text.encode()).hexdigest()
        
        for i, char in enumerate(text_hash):
            if i < len(vector):
                vector[i] = (ord(char) - 128) / 128.0
        
        return vector
    
    def search_documents(self, query: str, user_context: Dict[str, Any], 
                        limit: int = 5, similarity_threshold: float = 0.7) -> List[Dict[str, Any]]:
        """Поиск релевантных документов"""
        try:
            # Генерируем эмбеддинг для запроса
            query_embedding = self._simple_embedding(query)
            
            # Получаем все чанки с учетом доступа пользователя
            chunks_query = self.db.query(models.DocumentChunk).join(models.KnowledgeDocument)
            
            # Фильтруем по уровню доступа
            if user_context.get("access_level") == "admin":
                pass  # Админы видят все
            elif user_context.get("access_level") == "elevated":
                chunks_query = chunks_query.filter(
                    models.KnowledgeDocument.access_level.in_(["standard", "elevated"])
                )
            else:
                chunks_query = chunks_query.filter(
                    models.KnowledgeDocument.access_level == "standard"
                )
            
            # Фильтруем по отделам
            if not user_context.get("is_admin"):
                user_dept = user_context.get("department")
                if user_dept:
                    chunks_query = chunks_query.filter(
                        or_(
                            models.KnowledgeDocument.departments.is_(None),
                            models.KnowledgeDocument.departments.contains(f'"{user_dept}"')
                        )
                    )
            
            # Исключаем устаревшие документы
            chunks_query = chunks_query.filter(
                and_(
                    models.KnowledgeDocument.is_deprecated == False,
                    or_(
                        models.KnowledgeDocument.valid_until.is_(None),
                        models.KnowledgeDocument.valid_until > datetime.utcnow()
                    )
                )
            )
            
            chunks = chunks_query.all()
            
            # Вычисляем схожесть
            results = []
            for chunk in chunks:
                if chunk.embedding_vector:
                    chunk_embedding = json.loads(chunk.embedding_vector)
                    similarity = self._cosine_similarity(query_embedding, chunk_embedding)
                    
                    if similarity >= similarity_threshold:
                        results.append({
                            "chunk_id": chunk.id,
                            "document_id": chunk.document_id,
                            "chunk_text": chunk.chunk_text,
                            "similarity": similarity,
                            "extra_data": json.loads(chunk.extra_data) if chunk.extra_data else {},
                            "document": {
                                "title": chunk.document.title,
                                "source": chunk.document.source,
                                "access_level": chunk.document.access_level
                            }
                        })
            
            # Сортируем по схожести
            results.sort(key=lambda x: x["similarity"], reverse=True)
            
            # Обновляем время последнего доступа
            for result in results[:limit]:
                doc = self.db.query(models.KnowledgeDocument).filter(
                    models.KnowledgeDocument.id == result["document_id"]
                ).first()
                if doc:
                    doc.last_accessed = datetime.utcnow()
            
            self.db.commit()
            
            return results[:limit]
            
        except Exception as e:
            logger.error(f"Ошибка поиска документов: {e}")
            return []
    
    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Вычисляет косинусное сходство между векторами"""
        try:
            vec1 = np.array(vec1)
            vec2 = np.array(vec2)
            
            dot_product = np.dot(vec1, vec2)
            norm1 = np.linalg.norm(vec1)
            norm2 = np.linalg.norm(vec2)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            return dot_product / (norm1 * norm2)
        except Exception as e:
            logger.error(f"Ошибка вычисления схожести: {e}")
            return 0.0
    
    def get_document_by_id(self, document_id: int) -> Optional[models.KnowledgeDocument]:
        """Получить документ по ID"""
        try:
            return self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.id == document_id
            ).first()
        except Exception as e:
            logger.error(f"Ошибка получения документа: {e}")
            return None
    
    def update_document(self, document_id: int, **kwargs) -> bool:
        """Обновить документ"""
        try:
            document = self.get_document_by_id(document_id)
            if not document:
                return False
            
            for key, value in kwargs.items():
                if hasattr(document, key):
                    setattr(document, key, value)
            
            document.updated_at = datetime.utcnow()
            self.db.commit()
            
            return True
        except Exception as e:
            logger.error(f"Ошибка обновления документа: {e}")
            self.db.rollback()
            return False
    
    def mark_document_deprecated(self, document_id: int, reason: str = None) -> bool:
        """Пометить документ как устаревший"""
        try:
            document = self.get_document_by_id(document_id)
            if not document:
                return False
            
            document.is_deprecated = True
            document.updated_at = datetime.utcnow()
            
            # Добавляем причину в теги
            tags = json.loads(document.tags) if document.tags else []
            if reason:
                tags.append(f"deprecated: {reason}")
            document.tags = json.dumps(tags)
            
            self.db.commit()
            return True
        except Exception as e:
            logger.error(f"Ошибка пометки документа как устаревшего: {e}")
            self.db.rollback()
            return False
    
    def get_knowledge_statistics(self) -> Dict[str, Any]:
        """Получить статистику базы знаний"""
        try:
            total_docs = self.db.query(models.KnowledgeDocument).count()
            active_docs = self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.is_deprecated == False
            ).count()
            
            total_chunks = self.db.query(models.DocumentChunk).count()
            
            # Статистика по типам документов
            doc_types = self.db.query(
                models.KnowledgeDocument.document_type,
                func.count(models.KnowledgeDocument.id)
            ).group_by(models.KnowledgeDocument.document_type).all()
            
            # Статистика по уровням доступа
            access_levels = self.db.query(
                models.KnowledgeDocument.access_level,
                func.count(models.KnowledgeDocument.id)
            ).group_by(models.KnowledgeDocument.access_level).all()
            
            return {
                "total_documents": total_docs,
                "active_documents": active_docs,
                "deprecated_documents": total_docs - active_docs,
                "total_chunks": total_chunks,
                "by_document_type": dict(doc_types),
                "by_access_level": dict(access_levels)
            }
        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {}
    
    def create_sample_documents(self) -> List[models.KnowledgeDocument]:
        """Создать примеры документов для демонстрации"""
        try:
            sample_docs = [
                {
                    "title": "Руководство по сбросу пароля",
                    "content": "Для сброса пароля в системе выполните следующие шаги: 1. Перейдите на страницу входа 2. Нажмите 'Забыли пароль?' 3. Введите ваш email 4. Проверьте почту и следуйте инструкциям в письме. Если письмо не пришло в течение 10 минут, проверьте папку 'Спам'.",
                    "source": "kb_password_reset.md",
                    "access_level": "standard",
                    "departments": [],
                    "tags": ["пароль", "безопасность", "вход"]
                },
                {
                    "title": "Устранение проблем с принтером",
                    "content": "При возникновении проблем с принтером: 1. Проверьте подключение USB кабеля 2. Убедитесь что принтер включен 3. Проверьте наличие бумаги 4. Перезагрузите принтер 5. Переустановите драйверы. Если проблема не решается, обратитесь в службу поддержки.",
                    "source": "kb_printer_troubleshooting.md",
                    "access_level": "standard",
                    "departments": [],
                    "tags": ["принтер", "печать", "оборудование"]
                },
                {
                    "title": "Настройка SAP для бухгалтерии",
                    "content": "Для настройки SAP в отделе бухгалтерии: 1. Войдите в модуль FI 2. Создайте новую компанию 3. Настройте план счетов 4. Определите валюты 5. Настройте налоговые коды. Требуются права администратора SAP.",
                    "source": "kb_sap_setup.md",
                    "access_level": "elevated",
                    "departments": ["Бухгалтерия", "Финансы"],
                    "tags": ["sap", "бухгалтерия", "финансы"]
                },
                {
                    "title": "Административные функции системы",
                    "content": "Доступ к административным функциям системы: управление пользователями, настройка прав доступа, просмотр логов системы, резервное копирование данных. Доступ только для администраторов системы.",
                    "source": "kb_admin_functions.md",
                    "access_level": "admin",
                    "departments": [],
                    "tags": ["администратор", "система", "управление"]
                }
            ]
            
            created_docs = []
            for doc_data in sample_docs:
                existing_doc = self.db.query(models.KnowledgeDocument).filter(
                    models.KnowledgeDocument.title == doc_data["title"]
                ).first()
                
                if not existing_doc:
                    doc = self.add_document(**doc_data)
                    created_docs.append(doc)
            
            return created_docs
        except Exception as e:
            logger.error(f"Ошибка создания примеров документов: {e}")
            return []
