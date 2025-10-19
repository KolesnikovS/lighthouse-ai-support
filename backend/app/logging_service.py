# logging_service.py
import json
import logging
import sys
from typing import Dict, Any, Optional
from datetime import datetime
import traceback

class JSONFormatter(logging.Formatter):
    """Кастомный форматтер для JSON логов"""
    
    def format(self, record):
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        
        # Добавляем дополнительные поля если есть
        if hasattr(record, 'event'):
            log_entry["event"] = record.event
        if hasattr(record, 'user_id'):
            log_entry["user_id"] = record.user_id
        if hasattr(record, 'ticket_id'):
            log_entry["ticket_id"] = record.ticket_id
        if hasattr(record, 'action'):
            log_entry["action"] = record.action
        if hasattr(record, 'status'):
            log_entry["status"] = record.status
        if hasattr(record, 'service'):
            log_entry["service"] = record.service
        if hasattr(record, 'execution_time_ms'):
            log_entry["execution_time_ms"] = record.execution_time_ms
        if hasattr(record, 'extra_data'):
            log_entry["extra_data"] = record.extra_data
        
        # Добавляем информацию об ошибке если есть
        if record.exc_info:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": traceback.format_exception(*record.exc_info)
            }
        
        return json.dumps(log_entry, ensure_ascii=False)

class SupportLogger:
    """Централизованный логгер для системы поддержки"""
    
    def __init__(self, name: str = "support_system"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        
        # Удаляем существующие обработчики
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)
        
        # Создаем новый обработчик с JSON форматтером
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JSONFormatter())
        self.logger.addHandler(handler)
        
        # Предотвращаем дублирование логов
        self.logger.propagate = False
    
    def log_event(self, event: str, level: str = "INFO", **kwargs):
        """Логировать событие с дополнительными полями"""
        extra = {
            "event": event,
            **kwargs
        }
        
        if level.upper() == "DEBUG":
            self.logger.debug("", extra=extra)
        elif level.upper() == "INFO":
            self.logger.info("", extra=extra)
        elif level.upper() == "WARNING":
            self.logger.warning("", extra=extra)
        elif level.upper() == "ERROR":
            self.logger.error("", extra=extra)
        elif level.upper() == "CRITICAL":
            self.logger.critical("", extra=extra)
    
    def log_ticket_event(self, event: str, ticket_id: int, user_id: str = None, 
                        action: str = None, status: str = None, **kwargs):
        """Логировать событие связанное с заявкой"""
        self.log_event(
            event=event,
            ticket_id=ticket_id,
            user_id=user_id,
            action=action,
            status=status,
            **kwargs
        )
    
    def log_service_call(self, service: str, action: str, user_id: str = None,
                        ticket_id: int = None, execution_time_ms: int = None,
                        status: str = "success", **kwargs):
        """Логировать вызов сервиса"""
        self.log_event(
            event="service_call",
            service=service,
            action=action,
            user_id=user_id,
            ticket_id=ticket_id,
            execution_time_ms=execution_time_ms,
            status=status,
            **kwargs
        )
    
    def log_user_action(self, user_id: str, action: str, ticket_id: int = None,
                       extra_data: Dict[str, Any] = None):
        """Логировать действие пользователя"""
        self.log_event(
            event="user_action",
            user_id=user_id,
            action=action,
            ticket_id=ticket_id,
            extra_data=extra_data
        )
    
    def log_agent_action(self, agent_id: int, action: str, ticket_id: int = None,
                        extra_data: Dict[str, Any] = None):
        """Логировать действие оператора"""
        self.log_event(
            event="agent_action",
            agent_id=agent_id,
            action=action,
            ticket_id=ticket_id,
            extra_data=extra_data
        )
    
    def log_ml_event(self, event: str, ticket_id: int = None, user_id: str = None,
                    model: str = None, confidence: float = None, **kwargs):
        """Логировать событие ML"""
        self.log_event(
            event=f"ml_{event}",
            ticket_id=ticket_id,
            user_id=user_id,
            model=model,
            confidence=confidence,
            **kwargs
        )
    
    def log_error(self, error: Exception, ticket_id: int = None, user_id: str = None,
                 service: str = None, action: str = None):
        """Логировать ошибку"""
        self.logger.error(
            f"Error: {str(error)}",
            extra={
                "event": "error",
                "ticket_id": ticket_id,
                "user_id": user_id,
                "service": service,
                "action": action,
                "error_type": type(error).__name__,
                "error_message": str(error)
            },
            exc_info=True
        )
    
    def log_performance(self, service: str, action: str, execution_time_ms: int,
                       ticket_id: int = None, user_id: str = None):
        """Логировать производительность"""
        self.log_event(
            event="performance",
            service=service,
            action=action,
            execution_time_ms=execution_time_ms,
            ticket_id=ticket_id,
            user_id=user_id
        )
    
    def log_security_event(self, event: str, user_id: str = None, ip_address: str = None,
                          action: str = None, severity: str = "medium"):
        """Логировать событие безопасности"""
        self.log_event(
            event=f"security_{event}",
            user_id=user_id,
            ip_address=ip_address,
            action=action,
            severity=severity,
            level="WARNING"
        )
    
    def log_system_event(self, event: str, component: str = None, status: str = None,
                        extra_data: Dict[str, Any] = None):
        """Логировать системное событие"""
        self.log_event(
            event=f"system_{event}",
            component=component,
            status=status,
            extra_data=extra_data
        )

# Глобальный экземпляр логгера
support_logger = SupportLogger()

# Функции для удобного использования
def log_ticket_created(ticket_id: int, user_id: str, category: str, priority: str):
    """Логировать создание заявки"""
    support_logger.log_ticket_event(
        event="ticket_created",
        ticket_id=ticket_id,
        user_id=user_id,
        action="create",
        status="success",
        category=category,
        priority=priority
    )

def log_ticket_classified(ticket_id: int, category: str, priority: str, confidence: float = None):
    """Логировать классификацию заявки"""
    support_logger.log_ml_event(
        event="classification",
        ticket_id=ticket_id,
        category=category,
        priority=priority,
        confidence=confidence
    )

def log_answer_generated(ticket_id: int, user_id: str, confidence: str, answer_length: int):
    """Логировать генерацию ответа"""
    support_logger.log_ml_event(
        event="answer_generated",
        ticket_id=ticket_id,
        user_id=user_id,
        confidence=confidence,
        answer_length=answer_length
    )

def log_ticket_escalated(ticket_id: int, reason: str, target_group: str):
    """Логировать эскалацию заявки"""
    support_logger.log_ticket_event(
        event="ticket_escalated",
        ticket_id=ticket_id,
        action="escalate",
        status="success",
        reason=reason,
        target_group=target_group
    )

def log_feedback_received(ticket_id: int, user_id: str, rating: int, feedback_type: str):
    """Логировать получение фидбэка"""
    support_logger.log_ticket_event(
        event="feedback_received",
        ticket_id=ticket_id,
        user_id=user_id,
        action="feedback",
        status="success",
        rating=rating,
        feedback_type=feedback_type
    )

def log_agent_assigned(ticket_id: int, agent_id: int, support_group: str):
    """Логировать назначение оператора"""
    support_logger.log_agent_action(
        agent_id=agent_id,
        action="assigned",
        ticket_id=ticket_id,
        extra_data={"support_group": support_group}
    )

def log_notification_sent(notification_id: int, notification_type: str, recipient_id: str):
    """Логировать отправку уведомления"""
    support_logger.log_event(
        event="notification_sent",
        notification_id=notification_id,
        notification_type=notification_type,
        recipient_id=recipient_id,
        status="success"
    )
