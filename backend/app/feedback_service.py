# feedback_service.py
import json
import logging
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_, func, desc
from datetime import datetime, timedelta
import models

logger = logging.getLogger(__name__)

class FeedbackService:
    def __init__(self, db: Session):
        self.db = db
    
    def create_feedback(self, feedback_data: Dict[str, Any]) -> models.UserFeedback:
        """Создать новый отзыв"""
        try:
            feedback = models.UserFeedback(
                ticket_id=feedback_data["ticket_id"],
                message_id=feedback_data.get("message_id"),
                rating=feedback_data["rating"],
                comment=feedback_data.get("comment"),
                feedback_type=feedback_data.get("feedback_type", "helpfulness"),
                user_satisfaction=feedback_data.get("user_satisfaction"),
                would_recommend=feedback_data.get("would_recommend")
            )
            
            self.db.add(feedback)
            self.db.commit()
            self.db.refresh(feedback)
            
            # Обновляем статистику заявки
            self._update_ticket_feedback_stats(feedback.ticket_id)
            
            return feedback
        except Exception as e:
            logger.error(f"Ошибка создания отзыва: {e}")
            self.db.rollback()
            raise
    
    def _update_ticket_feedback_stats(self, ticket_id: int):
        """Обновляет статистику фидбэка для заявки"""
        try:
            ticket = self.db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first()
            if not ticket:
                return
            
            # Получаем все отзывы по заявке
            feedbacks = self.db.query(models.UserFeedback).filter(
                models.UserFeedback.ticket_id == ticket_id
            ).all()
            
            if feedbacks:
                # Вычисляем средние показатели
                avg_rating = sum(f.rating for f in feedbacks) / len(feedbacks)
                avg_satisfaction = sum(f.user_satisfaction for f in feedbacks if f.user_satisfaction) / len([f for f in feedbacks if f.user_satisfaction])
                recommendation_rate = sum(1 for f in feedbacks if f.would_recommend) / len(feedbacks)
                
                # Сохраняем в историю заявки
                stats_history = models.TicketHistory(
                    ticket_id=ticket_id,
                    action="feedback_stats_updated",
                    details=f"Средний рейтинг: {avg_rating:.2f}, Удовлетворенность: {avg_satisfaction:.2f}, Рекомендации: {recommendation_rate:.2f}",
                    service_called="Feedback Service"
                )
                self.db.add(stats_history)
                self.db.commit()
                
        except Exception as e:
            logger.error(f"Ошибка обновления статистики: {e}")
    
    def get_feedback_statistics(self, days: int = 30) -> Dict[str, Any]:
        """Получить статистику фидбэка за период"""
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Общая статистика
            total_feedback = self.db.query(models.UserFeedback).filter(
                models.UserFeedback.created_at >= start_date
            ).count()
            
            positive_feedback = self.db.query(models.UserFeedback).filter(
                and_(
                    models.UserFeedback.created_at >= start_date,
                    models.UserFeedback.rating == 1
                )
            ).count()
            
            # Статистика по типам
            type_stats = {}
            feedback_types = ["helpfulness", "accuracy", "speed"]
            
            for ftype in feedback_types:
                type_feedback = self.db.query(models.UserFeedback).filter(
                    and_(
                        models.UserFeedback.created_at >= start_date,
                        models.UserFeedback.feedback_type == ftype
                    )
                ).all()
                
                if type_feedback:
                    avg_rating = sum(f.rating for f in type_feedback) / len(type_feedback)
                    type_stats[ftype] = {
                        "count": len(type_feedback),
                        "avg_rating": round(avg_rating, 2),
                        "positive_rate": round(sum(1 for f in type_feedback if f.rating == 1) / len(type_feedback), 2)
                    }
            
            # Статистика по категориям заявок
            category_stats = {}
            tickets_with_feedback = self.db.query(models.Ticket).join(models.UserFeedback).filter(
                models.UserFeedback.created_at >= start_date
            ).all()
            
            for ticket in tickets_with_feedback:
                category = ticket.category or "Unknown"
                if category not in category_stats:
                    category_stats[category] = {"total": 0, "positive": 0}
                
                category_stats[category]["total"] += 1
                ticket_feedback = self.db.query(models.UserFeedback).filter(
                    models.UserFeedback.ticket_id == ticket.id
                ).all()
                
                if ticket_feedback:
                    avg_rating = sum(f.rating for f in ticket_feedback) / len(ticket_feedback)
                    if avg_rating > 0.5:
                        category_stats[category]["positive"] += 1
            
            # Вычисляем проценты
            for category in category_stats:
                total = category_stats[category]["total"]
                positive = category_stats[category]["positive"]
                category_stats[category]["positive_rate"] = round(positive / total, 2) if total > 0 else 0
            
            return {
                "period_days": days,
                "total_feedback": total_feedback,
                "positive_feedback": positive_feedback,
                "overall_positive_rate": round(positive_feedback / total_feedback, 2) if total_feedback > 0 else 0,
                "by_type": type_stats,
                "by_category": category_stats,
                "trends": self._get_feedback_trends(days)
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {}
    
    def _get_feedback_trends(self, days: int) -> List[Dict[str, Any]]:
        """Получить тренды фидбэка по дням"""
        try:
            trends = []
            for i in range(days):
                date = datetime.utcnow() - timedelta(days=i)
                start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
                end_of_day = start_of_day + timedelta(days=1)
                
                day_feedback = self.db.query(models.UserFeedback).filter(
                    and_(
                        models.UserFeedback.created_at >= start_of_day,
                        models.UserFeedback.created_at < end_of_day
                    )
                ).all()
                
                if day_feedback:
                    positive_count = sum(1 for f in day_feedback if f.rating == 1)
                    trends.append({
                        "date": start_of_day.strftime("%Y-%m-%d"),
                        "total": len(day_feedback),
                        "positive": positive_count,
                        "positive_rate": round(positive_count / len(day_feedback), 2)
                    })
            
            return trends
        except Exception as e:
            logger.error(f"Ошибка получения трендов: {e}")
            return []
    
    def get_ticket_feedback(self, ticket_id: int) -> List[models.UserFeedback]:
        """Получить все отзывы по заявке"""
        try:
            return self.db.query(models.UserFeedback).filter(
                models.UserFeedback.ticket_id == ticket_id
            ).order_by(desc(models.UserFeedback.created_at)).all()
        except Exception as e:
            logger.error(f"Ошибка получения отзывов заявки: {e}")
            return []
    
    def get_agent_feedback_stats(self, agent_id: int, days: int = 30) -> Dict[str, Any]:
        """Получить статистику фидбэка по оператору"""
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Получаем заявки оператора
            agent_tickets = self.db.query(models.Ticket).filter(
                and_(
                    models.Ticket.assigned_agent_id == agent_id,
                    models.Ticket.created_at >= start_date
                )
            ).all()
            
            if not agent_tickets:
                return {"agent_id": agent_id, "total_tickets": 0, "feedback_count": 0}
            
            # Получаем фидбэк по заявкам оператора
            ticket_ids = [t.id for t in agent_tickets]
            feedbacks = self.db.query(models.UserFeedback).filter(
                and_(
                    models.UserFeedback.ticket_id.in_(ticket_ids),
                    models.UserFeedback.created_at >= start_date
                )
            ).all()
            
            if feedbacks:
                avg_rating = sum(f.rating for f in feedbacks) / len(feedbacks)
                avg_satisfaction = sum(f.user_satisfaction for f in feedbacks if f.user_satisfaction) / len([f for f in feedbacks if f.user_satisfaction])
                recommendation_rate = sum(1 for f in feedbacks if f.would_recommend) / len(feedbacks)
                
                return {
                    "agent_id": agent_id,
                    "total_tickets": len(agent_tickets),
                    "feedback_count": len(feedbacks),
                    "avg_rating": round(avg_rating, 2),
                    "avg_satisfaction": round(avg_satisfaction, 2) if avg_satisfaction else None,
                    "recommendation_rate": round(recommendation_rate, 2),
                    "positive_rate": round(sum(1 for f in feedbacks if f.rating == 1) / len(feedbacks), 2)
                }
            else:
                return {
                    "agent_id": agent_id,
                    "total_tickets": len(agent_tickets),
                    "feedback_count": 0
                }
                
        except Exception as e:
            logger.error(f"Ошибка получения статистики оператора: {e}")
            return {}
    
    def get_problematic_content(self, days: int = 30) -> List[Dict[str, Any]]:
        """Найти контент с низким рейтингом для улучшения"""
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Находим сообщения с низким рейтингом
            problematic_messages = self.db.query(models.TicketMessage).join(models.UserFeedback).filter(
                and_(
                    models.UserFeedback.created_at >= start_date,
                    models.UserFeedback.rating == 0,
                    models.UserFeedback.message_id == models.TicketMessage.id
                )
            ).all()
            
            problematic_content = []
            for message in problematic_messages:
                feedbacks = self.db.query(models.UserFeedback).filter(
                    models.UserFeedback.message_id == message.id
                ).all()
                
                if feedbacks:
                    avg_rating = sum(f.rating for f in feedbacks) / len(feedbacks)
                    if avg_rating < 0.5:  # Низкий рейтинг
                        problematic_content.append({
                            "message_id": message.id,
                            "ticket_id": message.ticket_id,
                            "content": message.text[:200] + "..." if len(message.text) > 200 else message.text,
                            "feedback_count": len(feedbacks),
                            "avg_rating": round(avg_rating, 2),
                            "comments": [f.comment for f in feedbacks if f.comment]
                        })
            
            return sorted(problematic_content, key=lambda x: x["avg_rating"])
            
        except Exception as e:
            logger.error(f"Ошибка поиска проблемного контента: {e}")
            return []
