# knowledge_aging_service.py
import json
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from datetime import datetime, timedelta
import models

logger = logging.getLogger(__name__)

class KnowledgeAgingService:
    def __init__(self, db: Session):
        self.db = db
    
    def mark_document_for_review(self, document_id: int, reason: str, reviewer_id: str = None) -> bool:
        """Пометить документ для пересмотра"""
        try:
            document = self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.id == document_id
            ).first()
            
            if not document:
                return False
            
            # Добавляем тег о необходимости пересмотра
            tags = json.loads(document.tags) if document.tags else []
            tags.append(f"needs_review: {reason}")
            
            if reviewer_id:
                tags.append(f"assigned_reviewer: {reviewer_id}")
            
            document.tags = json.dumps(tags)
            document.updated_at = datetime.utcnow()
            
            self.db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Ошибка пометки документа для пересмотра: {e}")
            self.db.rollback()
            return False
    
    def set_document_expiry(self, document_id: int, expiry_date: datetime, reason: str = None) -> bool:
        """Установить дату истечения документа"""
        try:
            document = self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.id == document_id
            ).first()
            
            if not document:
                return False
            
            document.valid_until = expiry_date
            document.updated_at = datetime.utcnow()
            
            # Добавляем тег с причиной истечения
            if reason:
                tags = json.loads(document.tags) if document.tags else []
                tags.append(f"expiry_reason: {reason}")
                document.tags = json.dumps(tags)
            
            self.db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Ошибка установки даты истечения: {e}")
            self.db.rollback()
            return False
    
    def deprecate_document(self, document_id: int, reason: str, replacement_doc_id: int = None) -> bool:
        """Пометить документ как устаревший"""
        try:
            document = self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.id == document_id
            ).first()
            
            if not document:
                return False
            
            document.is_deprecated = True
            document.updated_at = datetime.utcnow()
            
            # Добавляем теги с причиной устаревания
            tags = json.loads(document.tags) if document.tags else []
            tags.append(f"deprecated: {reason}")
            
            if replacement_doc_id:
                tags.append(f"replaced_by: {replacement_doc_id}")
            
            document.tags = json.dumps(tags)
            
            self.db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Ошибка пометки документа как устаревшего: {e}")
            self.db.rollback()
            return False
    
    def get_documents_needing_review(self) -> List[Dict[str, Any]]:
        """Получить документы, требующие пересмотра"""
        try:
            # Документы с тегом needs_review
            documents = self.db.query(models.KnowledgeDocument).filter(
                and_(
                    models.KnowledgeDocument.is_deprecated == False,
                    models.KnowledgeDocument.tags.contains('"needs_review"')
                )
            ).all()
            
            result = []
            for doc in documents:
                tags = json.loads(doc.tags) if doc.tags else []
                review_tags = [tag for tag in tags if tag.startswith("needs_review:")]
                
                result.append({
                    "id": doc.id,
                    "title": doc.title,
                    "source": doc.source,
                    "access_level": doc.access_level,
                    "last_accessed": doc.last_accessed.isoformat() if doc.last_accessed else None,
                    "review_reasons": [tag.split(": ", 1)[1] for tag in review_tags],
                    "tags": tags,
                    "created_at": doc.created_at.isoformat(),
                    "updated_at": doc.updated_at.isoformat()
                })
            
            return result
            
        except Exception as e:
            logger.error(f"Ошибка получения документов для пересмотра: {e}")
            return []
    
    def get_expiring_documents(self, days_ahead: int = 30) -> List[Dict[str, Any]]:
        """Получить документы, срок действия которых истекает"""
        try:
            expiry_threshold = datetime.utcnow() + timedelta(days=days_ahead)
            
            documents = self.db.query(models.KnowledgeDocument).filter(
                and_(
                    models.KnowledgeDocument.is_deprecated == False,
                    models.KnowledgeDocument.valid_until.isnot(None),
                    models.KnowledgeDocument.valid_until <= expiry_threshold
                )
            ).all()
            
            result = []
            for doc in documents:
                tags = json.loads(doc.tags) if doc.tags else []
                expiry_tags = [tag for tag in tags if tag.startswith("expiry_reason:")]
                
                result.append({
                    "id": doc.id,
                    "title": doc.title,
                    "source": doc.source,
                    "access_level": doc.access_level,
                    "valid_until": doc.valid_until.isoformat(),
                    "expiry_reasons": [tag.split(": ", 1)[1] for tag in expiry_tags],
                    "days_until_expiry": (doc.valid_until - datetime.utcnow()).days,
                    "tags": tags
                })
            
            return sorted(result, key=lambda x: x["days_until_expiry"])
            
        except Exception as e:
            logger.error(f"Ошибка получения истекающих документов: {e}")
            return []
    
    def get_deprecated_documents(self) -> List[Dict[str, Any]]:
        """Получить устаревшие документы"""
        try:
            documents = self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.is_deprecated == True
            ).all()
            
            result = []
            for doc in documents:
                tags = json.loads(doc.tags) if doc.tags else []
                deprecated_tags = [tag for tag in tags if tag.startswith("deprecated:")]
                replacement_tags = [tag for tag in tags if tag.startswith("replaced_by:")]
                
                result.append({
                    "id": doc.id,
                    "title": doc.title,
                    "source": doc.source,
                    "access_level": doc.access_level,
                    "deprecation_reasons": [tag.split(": ", 1)[1] for tag in deprecated_tags],
                    "replaced_by": [tag.split(": ", 1)[1] for tag in replacement_tags],
                    "deprecated_at": doc.updated_at.isoformat(),
                    "tags": tags
                })
            
            return result
            
        except Exception as e:
            logger.error(f"Ошибка получения устаревших документов: {e}")
            return []
    
    def analyze_document_usage(self, document_id: int, days: int = 90) -> Dict[str, Any]:
        """Анализировать использование документа"""
        try:
            document = self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.id == document_id
            ).first()
            
            if not document:
                return {}
            
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Получаем историю обращений к документу через RAG поиск
            # (в реальной системе это было бы через отдельную таблицу логов поиска)
            
            # Анализируем фидбэк по заявкам, которые могли использовать этот документ
            # Это упрощенная логика - в реальной системе была бы связь между документами и заявками
            
            analysis = {
                "document_id": document_id,
                "title": document.title,
                "analysis_period_days": days,
                "last_accessed": document.last_accessed.isoformat() if document.last_accessed else None,
                "access_level": document.access_level,
                "is_deprecated": document.is_deprecated,
                "valid_until": document.valid_until.isoformat() if document.valid_until else None,
                "recommendations": []
            }
            
            # Рекомендации на основе анализа
            if document.last_accessed:
                days_since_access = (datetime.utcnow() - document.last_accessed).days
                if days_since_access > 90:
                    analysis["recommendations"].append("Документ не использовался более 90 дней - рассмотрите возможность архивирования")
                elif days_since_access > 30:
                    analysis["recommendations"].append("Документ не использовался более 30 дней - проверьте актуальность")
            else:
                analysis["recommendations"].append("Документ никогда не использовался - проверьте необходимость")
            
            if document.valid_until and document.valid_until < datetime.utcnow() + timedelta(days=30):
                analysis["recommendations"].append("Срок действия документа истекает в ближайшее время")
            
            if document.is_deprecated:
                analysis["recommendations"].append("Документ помечен как устаревший - удалите или замените")
            
            return analysis
            
        except Exception as e:
            logger.error(f"Ошибка анализа использования документа: {e}")
            return {}
    
    def create_review_alert(self, document_id: int, alert_type: str, message: str, priority: str = "medium") -> bool:
        """Создать alert для пересмотра документа"""
        try:
            # В реальной системе это было бы отдельной таблицей alerts
            # Пока используем теги в документе
            document = self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.id == document_id
            ).first()
            
            if not document:
                return False
            
            tags = json.loads(document.tags) if document.tags else []
            alert_tag = f"alert_{alert_type}: {message} (priority: {priority})"
            tags.append(alert_tag)
            
            document.tags = json.dumps(tags)
            document.updated_at = datetime.utcnow()
            
            self.db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Ошибка создания alert: {e}")
            self.db.rollback()
            return False
    
    def get_knowledge_health_report(self) -> Dict[str, Any]:
        """Получить отчет о состоянии базы знаний"""
        try:
            total_docs = self.db.query(models.KnowledgeDocument).count()
            active_docs = self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.is_deprecated == False
            ).count()
            deprecated_docs = self.db.query(models.KnowledgeDocument).filter(
                models.KnowledgeDocument.is_deprecated == True
            ).count()
            
            # Документы, требующие внимания
            needs_review = len(self.get_documents_needing_review())
            expiring_soon = len(self.get_expiring_documents(30))
            
            # Документы без последнего доступа
            never_accessed = self.db.query(models.KnowledgeDocument).filter(
                and_(
                    models.KnowledgeDocument.is_deprecated == False,
                    models.KnowledgeDocument.last_accessed.is_(None)
                )
            ).count()
            
            # Документы с истекшим сроком
            expired_docs = self.db.query(models.KnowledgeDocument).filter(
                and_(
                    models.KnowledgeDocument.is_deprecated == False,
                    models.KnowledgeDocument.valid_until.isnot(None),
                    models.KnowledgeDocument.valid_until < datetime.utcnow()
                )
            ).count()
            
            health_score = self._calculate_health_score(
                total_docs, active_docs, deprecated_docs, needs_review, 
                expiring_soon, never_accessed, expired_docs
            )
            
            return {
                "total_documents": total_docs,
                "active_documents": active_docs,
                "deprecated_documents": deprecated_docs,
                "needs_review": needs_review,
                "expiring_soon": expiring_soon,
                "never_accessed": never_accessed,
                "expired_documents": expired_docs,
                "health_score": health_score,
                "recommendations": self._generate_health_recommendations(
                    needs_review, expiring_soon, never_accessed, expired_docs
                )
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения отчета о состоянии: {e}")
            return {}
    
    def _calculate_health_score(self, total: int, active: int, deprecated: int, 
                               needs_review: int, expiring: int, never_accessed: int, expired: int) -> float:
        """Вычислить оценку здоровья базы знаний"""
        if total == 0:
            return 100.0
        
        # Базовый балл
        base_score = (active / total) * 100
        
        # Штрафы за проблемы
        penalty = 0
        penalty += (needs_review / total) * 20  # 20% штраф за документы для пересмотра
        penalty += (expiring / total) * 15      # 15% штраф за истекающие документы
        penalty += (never_accessed / total) * 10  # 10% штраф за неиспользуемые документы
        penalty += (expired / total) * 25       # 25% штраф за истекшие документы
        
        final_score = max(0, base_score - penalty)
        return round(final_score, 1)
    
    def _generate_health_recommendations(self, needs_review: int, expiring: int, 
                                       never_accessed: int, expired: int) -> List[str]:
        """Сгенерировать рекомендации по улучшению базы знаний"""
        recommendations = []
        
        if needs_review > 0:
            recommendations.append(f"Пересмотрите {needs_review} документов, помеченных для обновления")
        
        if expiring > 0:
            recommendations.append(f"Обновите {expiring} документов с истекающим сроком действия")
        
        if never_accessed > 0:
            recommendations.append(f"Проверьте актуальность {never_accessed} документов, которые никогда не использовались")
        
        if expired > 0:
            recommendations.append(f"Удалите или обновите {expired} документов с истекшим сроком действия")
        
        if not recommendations:
            recommendations.append("База знаний в хорошем состоянии")
        
        return recommendations
    
    def cleanup_expired_documents(self) -> int:
        """Очистить истекшие документы"""
        try:
            expired_docs = self.db.query(models.KnowledgeDocument).filter(
                and_(
                    models.KnowledgeDocument.is_deprecated == False,
                    models.KnowledgeDocument.valid_until.isnot(None),
                    models.KnowledgeDocument.valid_until < datetime.utcnow()
                )
            ).all()
            
            cleaned_count = 0
            
            for doc in expired_docs:
                # Помечаем как устаревший вместо удаления
                doc.is_deprecated = True
                doc.updated_at = datetime.utcnow()
                
                # Добавляем тег о причине
                tags = json.loads(doc.tags) if doc.tags else []
                tags.append("deprecated: expired")
                doc.tags = json.dumps(tags)
                
                cleaned_count += 1
            
            self.db.commit()
            return cleaned_count
            
        except Exception as e:
            logger.error(f"Ошибка очистки истекших документов: {e}")
            self.db.rollback()
            return 0
