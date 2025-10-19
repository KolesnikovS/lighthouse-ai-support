# tracing_service.py
import json
import logging
import time
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from datetime import datetime, timedelta
from contextlib import contextmanager
import models

logger = logging.getLogger(__name__)

class TracingService:
    def __init__(self, db: Session):
        self.db = db
    
    def log_action(self, ticket_id: int, action: str, details: str = None, 
                   service_called: str = None, user_id: str = None, 
                   agent_id: int = None, execution_time_ms: int = None,
                   success: bool = True, error_message: str = None,
                   extra_data: Dict[str, Any] = None) -> models.TicketHistory:
        """Логирует действие в истории заявки"""
        try:
            history_entry = models.TicketHistory(
                ticket_id=ticket_id,
                action=action,
                details=details,
                service_called=service_called,
                user_id=user_id,
                agent_id=agent_id,
                execution_time_ms=execution_time_ms,
                success=success,
                error_message=error_message,
                extra_data=json.dumps(extra_data) if extra_data else None
            )
            
            self.db.add(history_entry)
            self.db.commit()
            self.db.refresh(history_entry)
            
            return history_entry
        except Exception as e:
            logger.error(f"Ошибка логирования действия: {e}")
            self.db.rollback()
            raise
    
    @contextmanager
    def trace_execution(self, ticket_id: int, action: str, service_called: str = None,
                       user_id: str = None, agent_id: int = None, extra_data: Dict[str, Any] = None):
        """Контекстный менеджер для трассировки выполнения операций"""
        start_time = time.time()
        success = True
        error_message = None
        
        try:
            yield
        except Exception as e:
            success = False
            error_message = str(e)
            raise
        finally:
            execution_time_ms = int((time.time() - start_time) * 1000)
            
            self.log_action(
                ticket_id=ticket_id,
                action=action,
                service_called=service_called,
                user_id=user_id,
                agent_id=agent_id,
                execution_time_ms=execution_time_ms,
                success=success,
                error_message=error_message,
                extra_data=extra_data
            )
    
    def get_ticket_trace(self, ticket_id: int) -> List[Dict[str, Any]]:
        """Получить полную трассировку заявки"""
        try:
            history_entries = self.db.query(models.TicketHistory).filter(
                models.TicketHistory.ticket_id == ticket_id
            ).order_by(models.TicketHistory.timestamp).all()
            
            trace = []
            for entry in history_entries:
                trace.append({
                    "id": entry.id,
                    "timestamp": entry.timestamp.isoformat(),
                    "action": entry.action,
                    "details": entry.details,
                    "service_called": entry.service_called,
                    "user_id": entry.user_id,
                    "agent_id": entry.agent_id,
                    "execution_time_ms": entry.execution_time_ms,
                    "success": entry.success,
                    "error_message": entry.error_message,
                    "extra_data": json.loads(entry.extra_data) if entry.extra_data else None
                })
            
            return trace
        except Exception as e:
            logger.error(f"Ошибка получения трассировки: {e}")
            return []
    
    def get_service_performance_stats(self, days: int = 30) -> Dict[str, Any]:
        """Получить статистику производительности сервисов"""
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Получаем все действия за период
            actions = self.db.query(models.TicketHistory).filter(
                models.TicketHistory.timestamp >= start_date
            ).all()
            
            service_stats = {}
            
            for action in actions:
                service = action.service_called or "Unknown"
                
                if service not in service_stats:
                    service_stats[service] = {
                        "total_calls": 0,
                        "successful_calls": 0,
                        "failed_calls": 0,
                        "total_execution_time_ms": 0,
                        "avg_execution_time_ms": 0,
                        "min_execution_time_ms": float('inf'),
                        "max_execution_time_ms": 0,
                        "actions": {}
                    }
                
                stats = service_stats[service]
                stats["total_calls"] += 1
                
                if action.success:
                    stats["successful_calls"] += 1
                else:
                    stats["failed_calls"] += 1
                
                if action.execution_time_ms:
                    stats["total_execution_time_ms"] += action.execution_time_ms
                    stats["min_execution_time_ms"] = min(stats["min_execution_time_ms"], action.execution_time_ms)
                    stats["max_execution_time_ms"] = max(stats["max_execution_time_ms"], action.execution_time_ms)
                
                # Статистика по действиям
                action_type = action.action
                if action_type not in stats["actions"]:
                    stats["actions"][action_type] = 0
                stats["actions"][action_type] += 1
            
            # Вычисляем средние значения
            for service, stats in service_stats.items():
                if stats["total_calls"] > 0:
                    stats["success_rate"] = round(stats["successful_calls"] / stats["total_calls"], 2)
                    stats["avg_execution_time_ms"] = round(stats["total_execution_time_ms"] / stats["total_calls"], 2)
                
                if stats["min_execution_time_ms"] == float('inf'):
                    stats["min_execution_time_ms"] = 0
            
            return {
                "period_days": days,
                "service_stats": service_stats,
                "summary": self._get_performance_summary(service_stats)
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения статистики сервисов: {e}")
            return {}
    
    def _get_performance_summary(self, service_stats: Dict[str, Any]) -> Dict[str, Any]:
        """Получить сводку по производительности сервисов"""
        try:
            if not service_stats:
                return {}
            
            # Самый быстрый сервис
            fastest_service = min(
                service_stats.items(),
                key=lambda x: x[1]["avg_execution_time_ms"] if x[1]["avg_execution_time_ms"] > 0 else float('inf')
            )
            
            # Самый надежный сервис
            most_reliable = max(
                service_stats.items(),
                key=lambda x: x[1]["success_rate"]
            )
            
            # Самый используемый сервис
            most_used = max(
                service_stats.items(),
                key=lambda x: x[1]["total_calls"]
            )
            
            # Общая статистика
            total_calls = sum(stats["total_calls"] for stats in service_stats.values())
            total_successful = sum(stats["successful_calls"] for stats in service_stats.values())
            overall_success_rate = round(total_successful / total_calls, 2) if total_calls > 0 else 0
            
            return {
                "total_service_calls": total_calls,
                "overall_success_rate": overall_success_rate,
                "fastest_service": {
                    "name": fastest_service[0],
                    "avg_time_ms": fastest_service[1]["avg_execution_time_ms"]
                },
                "most_reliable_service": {
                    "name": most_reliable[0],
                    "success_rate": most_reliable[1]["success_rate"]
                },
                "most_used_service": {
                    "name": most_used[0],
                    "total_calls": most_used[1]["total_calls"]
                }
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения сводки: {e}")
            return {}
    
    def get_error_analysis(self, days: int = 30) -> Dict[str, Any]:
        """Анализ ошибок в системе"""
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Получаем все неуспешные действия
            failed_actions = self.db.query(models.TicketHistory).filter(
                and_(
                    models.TicketHistory.timestamp >= start_date,
                    models.TicketHistory.success == False
                )
            ).all()
            
            error_stats = {}
            
            for action in failed_actions:
                service = action.service_called or "Unknown"
                error_msg = action.error_message or "Unknown error"
                
                if service not in error_stats:
                    error_stats[service] = {}
                
                if error_msg not in error_stats[service]:
                    error_stats[service][error_msg] = {
                        "count": 0,
                        "first_occurrence": action.timestamp,
                        "last_occurrence": action.timestamp,
                        "affected_tickets": set()
                    }
                
                error_info = error_stats[service][error_msg]
                error_info["count"] += 1
                error_info["last_occurrence"] = action.timestamp
                error_info["affected_tickets"].add(action.ticket_id)
            
            # Преобразуем set в list для JSON сериализации
            for service_errors in error_stats.values():
                for error_info in service_errors.values():
                    error_info["affected_tickets"] = list(error_info["affected_tickets"])
                    error_info["affected_tickets_count"] = len(error_info["affected_tickets"])
            
            # Топ ошибок
            all_errors = []
            for service, errors in error_stats.items():
                for error_msg, info in errors.items():
                    all_errors.append({
                        "service": service,
                        "error_message": error_msg,
                        "count": info["count"],
                        "affected_tickets_count": info["affected_tickets_count"],
                        "first_occurrence": info["first_occurrence"].isoformat(),
                        "last_occurrence": info["last_occurrence"].isoformat()
                    })
            
            # Сортируем по количеству ошибок
            all_errors.sort(key=lambda x: x["count"], reverse=True)
            
            return {
                "period_days": days,
                "total_errors": len(failed_actions),
                "error_stats": error_stats,
                "top_errors": all_errors[:10],  # Топ-10 ошибок
                "error_trends": self._get_error_trends(days)
            }
            
        except Exception as e:
            logger.error(f"Ошибка анализа ошибок: {e}")
            return {}
    
    def _get_error_trends(self, days: int) -> List[Dict[str, Any]]:
        """Получить тренды ошибок по дням"""
        try:
            trends = []
            for i in range(days):
                date = datetime.utcnow() - timedelta(days=i)
                start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
                end_of_day = start_of_day + timedelta(days=1)
                
                day_errors = self.db.query(models.TicketHistory).filter(
                    and_(
                        models.TicketHistory.timestamp >= start_of_day,
                        models.TicketHistory.timestamp < end_of_day,
                        models.TicketHistory.success == False
                    )
                ).count()
                
                trends.append({
                    "date": start_of_day.strftime("%Y-%m-%d"),
                    "error_count": day_errors
                })
            
            return trends
        except Exception as e:
            logger.error(f"Ошибка получения трендов ошибок: {e}")
            return []
    
    def get_agent_activity_trace(self, agent_id: int, days: int = 7) -> Dict[str, Any]:
        """Получить трассировку активности оператора"""
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Получаем все действия оператора
            agent_actions = self.db.query(models.TicketHistory).filter(
                and_(
                    models.TicketHistory.agent_id == agent_id,
                    models.TicketHistory.timestamp >= start_date
                )
            ).order_by(models.TicketHistory.timestamp).all()
            
            # Группируем по дням
            daily_activity = {}
            for action in agent_actions:
                date_str = action.timestamp.date().isoformat()
                if date_str not in daily_activity:
                    daily_activity[date_str] = []
                
                daily_activity[date_str].append({
                    "timestamp": action.timestamp.isoformat(),
                    "action": action.action,
                    "ticket_id": action.ticket_id,
                    "success": action.success,
                    "execution_time_ms": action.execution_time_ms
                })
            
            # Статистика активности
            total_actions = len(agent_actions)
            successful_actions = sum(1 for a in agent_actions if a.success)
            avg_execution_time = sum(a.execution_time_ms for a in agent_actions if a.execution_time_ms) / total_actions if total_actions > 0 else 0
            
            return {
                "agent_id": agent_id,
                "period_days": days,
                "total_actions": total_actions,
                "successful_actions": successful_actions,
                "success_rate": round(successful_actions / total_actions, 2) if total_actions > 0 else 0,
                "avg_execution_time_ms": round(avg_execution_time, 2),
                "daily_activity": daily_activity
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения трассировки оператора: {e}")
            return {}
