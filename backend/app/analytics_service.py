# analytics_service.py
import json
import logging
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc, extract
from datetime import datetime, timedelta
import models

logger = logging.getLogger(__name__)

class AnalyticsService:
    def __init__(self, db: Session):
        self.db = db
    
    def get_ticket_analytics(self, days: int = 30) -> Dict[str, Any]:
        """Получить аналитику по заявкам"""
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Общая статистика
            total_tickets = self.db.query(models.Ticket).filter(
                models.Ticket.created_at >= start_date
            ).count()
            
            closed_tickets = self.db.query(models.Ticket).filter(
                and_(
                    models.Ticket.created_at >= start_date,
                    models.Ticket.status == "closed"
                )
            ).count()
            
            # Статистика по статусам
            status_stats = {}
            statuses = ["new", "in_progress", "awaiting_feedback", "closed", "escalated"]
            
            for status in statuses:
                count = self.db.query(models.Ticket).filter(
                    and_(
                        models.Ticket.created_at >= start_date,
                        models.Ticket.status == status
                    )
                ).count()
                status_stats[status] = count
            
            # Статистика по категориям
            category_stats = {}
            categories = self.db.query(models.Ticket.category).filter(
                models.Ticket.created_at >= start_date
            ).distinct().all()
            
            for (category,) in categories:
                if category:
                    count = self.db.query(models.Ticket).filter(
                        and_(
                            models.Ticket.created_at >= start_date,
                            models.Ticket.category == category
                        )
                    ).count()
                    category_stats[category] = count
            
            # Статистика по приоритетам
            priority_stats = {}
            priorities = self.db.query(models.Ticket.priority).filter(
                models.Ticket.created_at >= start_date
            ).distinct().all()
            
            for (priority,) in priorities:
                if priority:
                    count = self.db.query(models.Ticket).filter(
                        and_(
                            models.Ticket.created_at >= start_date,
                            models.Ticket.priority == priority
                        )
                    ).count()
                    priority_stats[priority] = count
            
            # Среднее время решения
            avg_resolution_time = self._calculate_avg_resolution_time(start_date)
            
            # Топ отделов по количеству заявок
            department_stats = self._get_department_stats(start_date)
            
            return {
                "period_days": days,
                "total_tickets": total_tickets,
                "closed_tickets": closed_tickets,
                "resolution_rate": round(closed_tickets / total_tickets, 2) if total_tickets > 0 else 0,
                "by_status": status_stats,
                "by_category": category_stats,
                "by_priority": priority_stats,
                "avg_resolution_time_hours": avg_resolution_time,
                "by_department": department_stats,
                "trends": self._get_ticket_trends(days)
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения аналитики заявок: {e}")
            return {}
    
    def _calculate_avg_resolution_time(self, start_date: datetime) -> float:
        """Вычисляет среднее время решения заявок в часах"""
        try:
            closed_tickets = self.db.query(models.Ticket).filter(
                and_(
                    models.Ticket.created_at >= start_date,
                    models.Ticket.status == "closed"
                )
            ).all()
            
            if not closed_tickets:
                return 0.0
            
            total_hours = 0
            resolved_count = 0
            
            for ticket in closed_tickets:
                # Ищем время закрытия в истории
                close_history = self.db.query(models.TicketHistory).filter(
                    and_(
                        models.TicketHistory.ticket_id == ticket.id,
                        models.TicketHistory.action == "ticket_closed"
                    )
                ).first()
                
                if close_history:
                    resolution_time = close_history.timestamp - ticket.created_at
                    total_hours += resolution_time.total_seconds() / 3600
                    resolved_count += 1
            
            return round(total_hours / resolved_count, 2) if resolved_count > 0 else 0.0
            
        except Exception as e:
            logger.error(f"Ошибка вычисления времени решения: {e}")
            return 0.0
    
    def _get_department_stats(self, start_date: datetime) -> Dict[str, int]:
        """Получить статистику по отделам"""
        try:
            # Получаем заявки с пользователями
            tickets_with_users = self.db.query(models.Ticket, models.User).join(
                models.User, models.Ticket.user_id == models.User.id
            ).filter(models.Ticket.created_at >= start_date).all()
            
            department_counts = {}
            for ticket, user in tickets_with_users:
                dept = user.department
                department_counts[dept] = department_counts.get(dept, 0) + 1
            
            return department_counts
        except Exception as e:
            logger.error(f"Ошибка получения статистики отделов: {e}")
            return {}
    
    def _get_ticket_trends(self, days: int) -> List[Dict[str, Any]]:
        """Получить тренды заявок по дням"""
        try:
            trends = []
            for i in range(days):
                date = datetime.utcnow() - timedelta(days=i)
                start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
                end_of_day = start_of_day + timedelta(days=1)
                
                day_tickets = self.db.query(models.Ticket).filter(
                    and_(
                        models.Ticket.created_at >= start_of_day,
                        models.Ticket.created_at < end_of_day
                    )
                ).all()
                
                if day_tickets:
                    closed_count = sum(1 for t in day_tickets if t.status == "closed")
                    trends.append({
                        "date": start_of_day.strftime("%Y-%m-%d"),
                        "total": len(day_tickets),
                        "closed": closed_count,
                        "resolution_rate": round(closed_count / len(day_tickets), 2) if day_tickets else 0
                    })
            
            return trends
        except Exception as e:
            logger.error(f"Ошибка получения трендов: {e}")
            return []
    
    def get_agent_performance_analytics(self, days: int = 30) -> Dict[str, Any]:
        """Получить аналитику производительности операторов"""
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Получаем всех операторов
            agents = self.db.query(models.SupportAgent).all()
            
            agent_performance = {}
            
            for agent in agents:
                # Заявки оператора за период
                agent_tickets = self.db.query(models.Ticket).filter(
                    and_(
                        models.Ticket.assigned_agent_id == agent.id,
                        models.Ticket.created_at >= start_date
                    )
                ).all()
                
                if agent_tickets:
                    closed_tickets = [t for t in agent_tickets if t.status == "closed"]
                    
                    # Среднее время решения
                    avg_resolution_time = self._calculate_agent_avg_resolution_time(agent.id, start_date)
                    
                    # Статистика фидбэка
                    feedback_stats = self._get_agent_feedback_stats(agent.id, start_date)
                    
                    agent_performance[agent.name] = {
                        "total_tickets": len(agent_tickets),
                        "closed_tickets": len(closed_tickets),
                        "resolution_rate": round(len(closed_tickets) / len(agent_tickets), 2),
                        "avg_resolution_time_hours": avg_resolution_time,
                        "feedback_stats": feedback_stats,
                        "support_group": agent.support_group,
                        "is_online": agent.is_online,
                        "current_load": agent.current_tickets,
                        "max_capacity": agent.max_tickets
                    }
            
            return {
                "period_days": days,
                "agent_performance": agent_performance,
                "summary": self._get_agent_performance_summary(agent_performance)
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения аналитики операторов: {e}")
            return {}
    
    def _calculate_agent_avg_resolution_time(self, agent_id: int, start_date: datetime) -> float:
        """Вычисляет среднее время решения заявок оператора"""
        try:
            closed_tickets = self.db.query(models.Ticket).filter(
                and_(
                    models.Ticket.assigned_agent_id == agent_id,
                    models.Ticket.created_at >= start_date,
                    models.Ticket.status == "closed"
                )
            ).all()
            
            if not closed_tickets:
                return 0.0
            
            total_hours = 0
            resolved_count = 0
            
            for ticket in closed_tickets:
                close_history = self.db.query(models.TicketHistory).filter(
                    and_(
                        models.TicketHistory.ticket_id == ticket.id,
                        models.TicketHistory.action == "ticket_closed"
                    )
                ).first()
                
                if close_history:
                    resolution_time = close_history.timestamp - ticket.created_at
                    total_hours += resolution_time.total_seconds() / 3600
                    resolved_count += 1
            
            return round(total_hours / resolved_count, 2) if resolved_count > 0 else 0.0
            
        except Exception as e:
            logger.error(f"Ошибка вычисления времени решения оператора: {e}")
            return 0.0
    
    def _get_agent_feedback_stats(self, agent_id: int, start_date: datetime) -> Dict[str, Any]:
        """Получить статистику фидбэка по оператору"""
        try:
            # Получаем заявки оператора
            agent_tickets = self.db.query(models.Ticket).filter(
                and_(
                    models.Ticket.assigned_agent_id == agent_id,
                    models.Ticket.created_at >= start_date
                )
            ).all()
            
            if not agent_tickets:
                return {}
            
            ticket_ids = [t.id for t in agent_tickets]
            
            # Получаем фидбэк по заявкам
            feedbacks = self.db.query(models.UserFeedback).filter(
                and_(
                    models.UserFeedback.ticket_id.in_(ticket_ids),
                    models.UserFeedback.created_at >= start_date
                )
            ).all()
            
            if feedbacks:
                positive_count = sum(1 for f in feedbacks if f.rating == 1)
                avg_rating = sum(f.rating for f in feedbacks) / len(feedbacks)
                
                return {
                    "total_feedback": len(feedbacks),
                    "positive_feedback": positive_count,
                    "positive_rate": round(positive_count / len(feedbacks), 2),
                    "avg_rating": round(avg_rating, 2)
                }
            else:
                return {"total_feedback": 0, "positive_feedback": 0, "positive_rate": 0, "avg_rating": 0}
                
        except Exception as e:
            logger.error(f"Ошибка получения статистики фидбэка оператора: {e}")
            return {}
    
    def _get_agent_performance_summary(self, agent_performance: Dict[str, Any]) -> Dict[str, Any]:
        """Получить сводку по производительности операторов"""
        try:
            if not agent_performance:
                return {}
            
            total_tickets = sum(data["total_tickets"] for data in agent_performance.values())
            total_closed = sum(data["closed_tickets"] for data in agent_performance.values())
            
            # Топ оператор по количеству решенных заявок
            top_resolver = max(agent_performance.items(), key=lambda x: x[1]["closed_tickets"])
            
            # Топ оператор по скорости решения
            fastest_resolver = min(
                agent_performance.items(), 
                key=lambda x: x[1]["avg_resolution_time_hours"] if x[1]["avg_resolution_time_hours"] > 0 else float('inf')
            )
            
            # Топ оператор по рейтингу фидбэка
            best_rated = max(
                agent_performance.items(),
                key=lambda x: x[1]["feedback_stats"].get("avg_rating", 0)
            )
            
            return {
                "total_tickets_processed": total_tickets,
                "total_tickets_closed": total_closed,
                "overall_resolution_rate": round(total_closed / total_tickets, 2) if total_tickets > 0 else 0,
                "top_resolver": {
                    "name": top_resolver[0],
                    "closed_tickets": top_resolver[1]["closed_tickets"]
                },
                "fastest_resolver": {
                    "name": fastest_resolver[0],
                    "avg_time_hours": fastest_resolver[1]["avg_resolution_time_hours"]
                },
                "best_rated": {
                    "name": best_rated[0],
                    "avg_rating": best_rated[1]["feedback_stats"].get("avg_rating", 0)
                }
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения сводки операторов: {e}")
            return {}
    
    def generate_ml_insights_report(self, days: int = 30) -> Dict[str, Any]:
        """Генерирует отчет с рекомендациями для ML"""
        try:
            # Получаем аналитику
            ticket_analytics = self.get_ticket_analytics(days)
            agent_analytics = self.get_agent_performance_analytics(days)
            
            # Анализируем тренды
            insights = []
            recommendations = []
            
            # Анализ категорий заявок
            if ticket_analytics.get("by_category"):
                top_category = max(ticket_analytics["by_category"].items(), key=lambda x: x[1])
                insights.append(f"Наиболее частая категория заявок: {top_category[0]} ({top_category[1]} заявок)")
                
                if top_category[0] == "Password Reset":
                    recommendations.append("Рекомендуется улучшить процесс автоматического сброса паролей")
                elif top_category[0] == "Hardware Failure":
                    recommendations.append("Рассмотрите возможность профилактического обслуживания оборудования")
            
            # Анализ времени решения
            avg_resolution_time = ticket_analytics.get("avg_resolution_time_hours", 0)
            if avg_resolution_time > 24:
                insights.append(f"Среднее время решения заявок: {avg_resolution_time:.1f} часов")
                recommendations.append("Рекомендуется оптимизировать процессы обработки заявок")
            
            # Анализ производительности операторов
            if agent_analytics.get("summary"):
                summary = agent_analytics["summary"]
                insights.append(f"Общий процент решения заявок: {summary.get('overall_resolution_rate', 0) * 100:.1f}%")
                
                if summary.get("overall_resolution_rate", 0) < 0.8:
                    recommendations.append("Рекомендуется дополнительное обучение операторов")
            
            # Анализ нагрузки
            overloaded_agents = [
                name for name, data in agent_analytics.get("agent_performance", {}).items()
                if data.get("current_load", 0) >= data.get("max_capacity", 5)
            ]
            
            if overloaded_agents:
                insights.append(f"Перегруженные операторы: {', '.join(overloaded_agents)}")
                recommendations.append("Рекомендуется перераспределить нагрузку или увеличить штат")
            
            return {
                "period_days": days,
                "generated_at": datetime.utcnow().isoformat(),
                "insights": insights,
                "recommendations": recommendations,
                "ticket_analytics": ticket_analytics,
                "agent_analytics": agent_analytics
            }
            
        except Exception as e:
            logger.error(f"Ошибка генерации отчета: {e}")
            return {}
