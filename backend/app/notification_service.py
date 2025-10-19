# notification_service.py
import json
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from datetime import datetime, timedelta
import models

logger = logging.getLogger(__name__)

class NotificationService:
    def __init__(self, db: Session):
        self.db = db
    
    def create_notification(self, notification_data: Dict[str, Any]) -> models.Notification:
        """Создать новое уведомление"""
        try:
            notification = models.Notification(
                ticket_id=notification_data.get("ticket_id"),
                user_id=notification_data.get("user_id"),
                agent_id=notification_data.get("agent_id"),
                notification_type=notification_data["notification_type"],
                title=notification_data["title"],
                message=notification_data["message"],
                scheduled_at=notification_data["scheduled_at"]
            )
            
            self.db.add(notification)
            self.db.commit()
            self.db.refresh(notification)
            
            return notification
        except Exception as e:
            logger.error(f"Ошибка создания уведомления: {e}")
            self.db.rollback()
            raise
    
    def schedule_feedback_reminder(self, ticket_id: int, user_id: str, hours: int = 24) -> models.Notification:
        """Запланировать напоминание о фидбэке"""
        try:
            scheduled_time = datetime.utcnow() + timedelta(hours=hours)
            
            notification_data = {
                "ticket_id": ticket_id,
                "user_id": user_id,
                "notification_type": "feedback_request",
                "title": "Оцените качество поддержки",
                "message": f"Пожалуйста, оцените качество решения вашей заявки #{ticket_id}",
                "scheduled_at": scheduled_time
            }
            
            return self.create_notification(notification_data)
        except Exception as e:
            logger.error(f"Ошибка планирования напоминания о фидбэке: {e}")
            raise
    
    def schedule_escalation_reminder(self, ticket_id: int, agent_id: int, hours: int = 2) -> models.Notification:
        """Запланировать напоминание об эскалации"""
        try:
            scheduled_time = datetime.utcnow() + timedelta(hours=hours)
            
            notification_data = {
                "ticket_id": ticket_id,
                "agent_id": agent_id,
                "notification_type": "escalation",
                "title": "Напоминание об эскалации",
                "message": f"Заявка #{ticket_id} требует внимания оператора",
                "scheduled_at": scheduled_time
            }
            
            return self.create_notification(notification_data)
        except Exception as e:
            logger.error(f"Ошибка планирования напоминания об эскалации: {e}")
            raise
    
    def schedule_timeout_notification(self, ticket_id: int, user_id: str, hours: int = 48) -> models.Notification:
        """Запланировать уведомление о таймауте"""
        try:
            scheduled_time = datetime.utcnow() + timedelta(hours=hours)
            
            notification_data = {
                "ticket_id": ticket_id,
                "user_id": user_id,
                "notification_type": "timeout",
                "title": "Заявка будет закрыта",
                "message": f"Заявка #{ticket_id} будет автоматически закрыта из-за отсутствия ответа",
                "scheduled_at": scheduled_time
            }
            
            return self.create_notification(notification_data)
        except Exception as e:
            logger.error(f"Ошибка планирования уведомления о таймауте: {e}")
            raise
    
    def get_pending_notifications(self) -> List[models.Notification]:
        """Получить все ожидающие отправки уведомления"""
        try:
            now = datetime.utcnow()
            
            notifications = self.db.query(models.Notification).filter(
                and_(
                    models.Notification.scheduled_at <= now,
                    models.Notification.is_sent == False
                )
            ).order_by(models.Notification.scheduled_at).all()
            
            return notifications
        except Exception as e:
            logger.error(f"Ошибка получения ожидающих уведомлений: {e}")
            return []
    
    def mark_notification_sent(self, notification_id: int) -> bool:
        """Пометить уведомление как отправленное"""
        try:
            notification = self.db.query(models.Notification).filter(
                models.Notification.id == notification_id
            ).first()
            
            if not notification:
                return False
            
            notification.is_sent = True
            notification.sent_at = datetime.utcnow()
            
            self.db.commit()
            return True
        except Exception as e:
            logger.error(f"Ошибка пометки уведомления как отправленного: {e}")
            self.db.rollback()
            return False
    
    def mark_notification_read(self, notification_id: int) -> bool:
        """Пометить уведомление как прочитанное"""
        try:
            notification = self.db.query(models.Notification).filter(
                models.Notification.id == notification_id
            ).first()
            
            if not notification:
                return False
            
            notification.is_read = True
            self.db.commit()
            return True
        except Exception as e:
            logger.error(f"Ошибка пометки уведомления как прочитанного: {e}")
            self.db.rollback()
            return False
    
    def get_user_notifications(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Получить уведомления пользователя"""
        try:
            notifications = self.db.query(models.Notification).filter(
                models.Notification.user_id == user_id
            ).order_by(desc(models.Notification.created_at)).limit(limit).all()
            
            result = []
            for notification in notifications:
                result.append({
                    "id": notification.id,
                    "ticket_id": notification.ticket_id,
                    "type": notification.notification_type,
                    "title": notification.title,
                    "message": notification.message,
                    "is_read": notification.is_read,
                    "is_sent": notification.is_sent,
                    "scheduled_at": notification.scheduled_at.isoformat(),
                    "sent_at": notification.sent_at.isoformat() if notification.sent_at else None,
                    "created_at": notification.created_at.isoformat()
                })
            
            return result
        except Exception as e:
            logger.error(f"Ошибка получения уведомлений пользователя: {e}")
            return []
    
    def get_agent_notifications(self, agent_id: int, limit: int = 10) -> List[Dict[str, Any]]:
        """Получить уведомления оператора"""
        try:
            notifications = self.db.query(models.Notification).filter(
                models.Notification.agent_id == agent_id
            ).order_by(desc(models.Notification.created_at)).limit(limit).all()
            
            result = []
            for notification in notifications:
                result.append({
                    "id": notification.id,
                    "ticket_id": notification.ticket_id,
                    "type": notification.notification_type,
                    "title": notification.title,
                    "message": notification.message,
                    "is_read": notification.is_read,
                    "is_sent": notification.is_sent,
                    "scheduled_at": notification.scheduled_at.isoformat(),
                    "sent_at": notification.sent_at.isoformat() if notification.sent_at else None,
                    "created_at": notification.created_at.isoformat()
                })
            
            return result
        except Exception as e:
            logger.error(f"Ошибка получения уведомлений оператора: {e}")
            return []
    
    def process_timeout_tickets(self) -> int:
        """Обработать заявки с истекшим временем ожидания"""
        try:
            # Находим заявки, которые ждут ответа пользователя более 48 часов
            timeout_threshold = datetime.utcnow() - timedelta(hours=48)
            
            timeout_tickets = self.db.query(models.Ticket).filter(
                and_(
                    models.Ticket.status == "awaiting_feedback",
                    models.Ticket.updated_at < timeout_threshold
                )
            ).all()
            
            closed_count = 0
            
            for ticket in timeout_tickets:
                # Закрываем заявку
                ticket.status = "closed"
                ticket.updated_at = datetime.utcnow()
                
                # Логируем закрытие
                history = models.TicketHistory(
                    ticket_id=ticket.id,
                    action="ticket_closed",
                    details="Заявка автоматически закрыта по таймауту (48 часов без ответа)",
                    service_called="Notification Service",
                    success=True
                )
                self.db.add(history)
                
                closed_count += 1
            
            self.db.commit()
            return closed_count
            
        except Exception as e:
            logger.error(f"Ошибка обработки таймаутов: {e}")
            self.db.rollback()
            return 0
    
    def send_notification(self, notification: models.Notification) -> bool:
        """Отправить уведомление (имитация отправки)"""
        try:
            # В реальной системе здесь был бы вызов email/SMS/push сервиса
            logger.info(f"Отправка уведомления: {notification.title} - {notification.message}")
            
            # Помечаем как отправленное
            notification.is_sent = True
            notification.sent_at = datetime.utcnow()
            
            self.db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Ошибка отправки уведомления: {e}")
            return False
    
    def process_scheduled_notifications(self) -> int:
        """Обработать все запланированные уведомления"""
        try:
            pending_notifications = self.get_pending_notifications()
            sent_count = 0
            
            for notification in pending_notifications:
                if self.send_notification(notification):
                    sent_count += 1
            
            return sent_count
            
        except Exception as e:
            logger.error(f"Ошибка обработки запланированных уведомлений: {e}")
            return 0
    
    def get_notification_statistics(self, days: int = 30) -> Dict[str, Any]:
        """Получить статистику уведомлений"""
        try:
            start_date = datetime.utcnow() - timedelta(days=days)
            
            # Общая статистика
            total_notifications = self.db.query(models.Notification).filter(
                models.Notification.created_at >= start_date
            ).count()
            
            sent_notifications = self.db.query(models.Notification).filter(
                and_(
                    models.Notification.created_at >= start_date,
                    models.Notification.is_sent == True
                )
            ).count()
            
            read_notifications = self.db.query(models.Notification).filter(
                and_(
                    models.Notification.created_at >= start_date,
                    models.Notification.is_read == True
                )
            ).count()
            
            # Статистика по типам
            type_stats = {}
            notification_types = ["reminder", "escalation", "feedback_request", "timeout"]
            
            for ntype in notification_types:
                count = self.db.query(models.Notification).filter(
                    and_(
                        models.Notification.created_at >= start_date,
                        models.Notification.notification_type == ntype
                    )
                ).count()
                type_stats[ntype] = count
            
            return {
                "period_days": days,
                "total_notifications": total_notifications,
                "sent_notifications": sent_notifications,
                "read_notifications": read_notifications,
                "delivery_rate": round(sent_notifications / total_notifications, 2) if total_notifications > 0 else 0,
                "read_rate": round(read_notifications / sent_notifications, 2) if sent_notifications > 0 else 0,
                "by_type": type_stats
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения статистики уведомлений: {e}")
            return {}
    
    def cleanup_old_notifications(self, days: int = 90) -> int:
        """Очистить старые уведомления"""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            
            old_notifications = self.db.query(models.Notification).filter(
                and_(
                    models.Notification.created_at < cutoff_date,
                    models.Notification.is_sent == True,
                    models.Notification.is_read == True
                )
            ).all()
            
            deleted_count = len(old_notifications)
            
            for notification in old_notifications:
                self.db.delete(notification)
            
            self.db.commit()
            return deleted_count
            
        except Exception as e:
            logger.error(f"Ошибка очистки старых уведомлений: {e}")
            self.db.rollback()
            return 0
